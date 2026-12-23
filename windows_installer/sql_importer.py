"""
Hostinger phpMyAdmin / mysqldump (.sql) to local SQLite database importer.
Parses MySQL INSERT statements safely and loads all matching Django tables
into the local standalone SQLite database without requiring MySQL Server.
"""
import os
import re
import shutil
import sqlite3
from pathlib import Path


INSERT_RE = re.compile(
    r"^INSERT\s+(?:IGNORE\s+)?INTO\s+`?([A-Za-z0-9_]+)`?\s*"
    r"(?:\(([^)]+)\)\s*)?VALUES\s*(.+);$",
    re.IGNORECASE | re.DOTALL,
)


def _iter_sql_statements(sql_path):
    """Yield complete SQL statements from a phpMyAdmin/mysqldump .sql file."""
    buf = []
    in_single = False
    in_double = False
    in_backtick = False
    escaped = False
    in_block_comment = False

    with open(sql_path, 'r', encoding='utf-8', errors='replace') as f:
        for line in f:
            stripped = line.lstrip()
            if not buf and not in_single and not in_double and not in_block_comment:
                if not stripped or stripped.startswith('--') or stripped.startswith('#'):
                    continue
                if stripped.startswith('/*') and '*/' in stripped and stripped.rstrip().endswith(';'):
                    continue

            i = 0
            n = len(line)
            while i < n:
                ch = line[i]
                nxt = line[i + 1] if i + 1 < n else ''

                if in_block_comment:
                    if ch == '*' and nxt == '/':
                        in_block_comment = False
                        i += 2
                        continue
                    i += 1
                    continue

                if escaped:
                    buf.append(ch)
                    escaped = False
                    i += 1
                    continue

                if (in_single or in_double) and ch == '\\':
                    buf.append(ch)
                    escaped = True
                    i += 1
                    continue

                if not in_single and not in_double and not in_backtick:
                    if ch == '/' and nxt == '*':
                        in_block_comment = True
                        i += 2
                        continue
                    if ch == '-' and nxt == '-' and (i == 0 or line[i - 1].isspace()):
                        break

                if ch == "'" and not in_double and not in_backtick:
                    if in_single and nxt == "'":
                        buf.append("\\'")
                        i += 2
                        continue
                    in_single = not in_single
                elif ch == '"' and not in_single and not in_backtick:
                    in_double = not in_double
                elif ch == '`' and not in_single and not in_double:
                    in_backtick = not in_backtick

                buf.append(ch)

                if ch == ';' and not in_single and not in_double and not in_backtick:
                    stmt = ''.join(buf).strip()
                    buf = []
                    if stmt:
                        yield stmt

                i += 1

    tail = ''.join(buf).strip()
    if tail:
        yield tail


def _unescape_mysql_string(raw):
    out = []
    i = 0
    n = len(raw)
    escapes = {
        '0': '\0',
        'b': '\b',
        'n': '\n',
        'r': '\r',
        't': '\t',
        'Z': '\x1a',
        '\\': '\\',
        "'": "'",
        '"': '"',
    }
    while i < n:
        ch = raw[i]
        if ch == '\\' and i + 1 < n:
            nxt = raw[i + 1]
            out.append(escapes.get(nxt, nxt))
            i += 2
        else:
            out.append(ch)
            i += 1
    return ''.join(out)


def _parse_values_tuples(values_str):
    """Parse MySQL VALUES (...), (...) into a list of Python value tuples."""
    rows = []
    i = 0
    n = len(values_str)

    while i < n:
        while i < n and values_str[i] in ' \t\r\n,':
            i += 1
        if i >= n:
            break
        if values_str[i] != '(':
            raise ValueError(f"Expected '(' at position {i} in VALUES")
        i += 1

        row = []
        while i < n:
            while i < n and values_str[i] in ' \t\r\n':
                i += 1
            if i >= n:
                break
            if values_str[i] == ')':
                i += 1
                break

            ch = values_str[i]
            if ch == "'":
                i += 1
                start = i
                chars = []
                while i < n:
                    c = values_str[i]
                    if c == '\\' and i + 1 < n:
                        chars.append(values_str[i:i + 2])
                        i += 2
                    elif c == "'" and i + 1 < n and values_str[i + 1] == "'":
                        chars.append("\\'")
                        i += 2
                    elif c == "'":
                        i += 1
                        break
                    else:
                        chars.append(c)
                        i += 1
                row.append(_unescape_mysql_string(''.join(chars)))
            elif (ch == 'b' or ch == 'B') and i + 1 < n and values_str[i + 1] == "'":
                i += 2
                start = i
                while i < n and values_str[i] != "'":
                    i += 1
                bit_val = values_str[start:i]
                i += 1
                row.append(1 if bit_val == '1' else 0)
            else:
                start = i
                while i < n and values_str[i] not in ',)':
                    i += 1
                token = values_str[start:i].strip()
                upper = token.upper()
                if upper == 'NULL' or token == '':
                    row.append(None)
                elif re.fullmatch(r'-?\d+', token):
                    row.append(int(token))
                elif re.fullmatch(r'-?\d+\.\d+', token):
                    row.append(float(token))
                else:
                    row.append(token)

            while i < n and values_str[i] in ' \t\r\n':
                i += 1
            if i < n and values_str[i] == ',':
                i += 1

        rows.append(tuple(row))

    return rows


def import_mysql_dump_to_sqlite(sql_path, target_db_path, migrate_fn=None):
    """
    Import a Hostinger phpMyAdmin / mysqldump .sql file into target_db_path.
    Creates a temporary migrated SQLite database, clears table rows, loads
    all INSERT statements from the .sql file, and atomically replaces target_db_path.
    Returns (tables_loaded, rows_loaded).
    """
    sql_path = Path(sql_path)
    target_db_path = Path(target_db_path)
    if not sql_path.exists():
        raise FileNotFoundError(f"SQL file not found: {sql_path}")

    staging_db = target_db_path.with_suffix('.import_tmp.sqlite3')
    if staging_db.exists():
        staging_db.unlink()

    if migrate_fn is not None:
        migrate_fn(staging_db)
    elif target_db_path.exists():
        shutil.copy2(target_db_path, staging_db)
    else:
        raise RuntimeError("No target schema available for SQL import.")

    conn = sqlite3.connect(str(staging_db))
    conn.execute("PRAGMA foreign_keys = OFF;")
    conn.execute("PRAGMA synchronous = OFF;")
    conn.execute("PRAGMA journal_mode = MEMORY;")

    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
    valid_tables = {row[0] for row in cur.fetchall()}

    table_columns = {}
    table_notnull_defaults = {}
    for tbl in valid_tables:
        cur.execute(f'PRAGMA table_info("{tbl}");')
        cols_info = cur.fetchall()
        table_columns[tbl] = [r[1] for r in cols_info]
        nn = {}
        for r in cols_info:
            col_name, col_type, notnull, dflt_value = r[1], (r[2] or '').upper(), r[3], r[4]
            if notnull and dflt_value is None:
                if any(t in col_type for t in ('INT', 'REAL', 'NUM', 'DEC', 'BOOL')):
                    nn[col_name] = 0
                else:
                    nn[col_name] = ''
        table_notnull_defaults[tbl] = nn

    cleared_tables = set()
    tables_loaded = set()
    rows_loaded = 0

    try:
        conn.execute("BEGIN;")
        for stmt in _iter_sql_statements(sql_path):
            m = INSERT_RE.match(stmt)
            if not m:
                continue

            table_name = m.group(1)
            if table_name not in valid_tables:
                continue

            # Keep local django_migrations if SQL dump has them or replace safely
            if table_name not in cleared_tables:
                conn.execute(f'DELETE FROM "{table_name}";')
                cleared_tables.add(table_name)

            cols_raw = m.group(2)
            if cols_raw:
                cols = [c.strip().strip('`').strip('"') for c in cols_raw.split(',')]
            else:
                cols = table_columns[table_name]

            # Filter to columns that exist in SQLite schema
            valid_col_set = set(table_columns[table_name])
            col_indices = [idx for idx, c in enumerate(cols) if c in valid_col_set]
            target_cols = [cols[idx] for idx in col_indices]

            if not target_cols:
                continue

            missing_nn = [
                (col, val) for col, val in table_notnull_defaults[table_name].items()
                if col not in target_cols
            ]

            parsed_rows = _parse_values_tuples(m.group(3))
            if not parsed_rows:
                continue

            extra_vals = tuple(val for _, val in missing_nn)
            final_cols = target_cols + [col for col, _ in missing_nn]
            nn_map = table_notnull_defaults[table_name]

            filtered_rows = []
            for r in parsed_rows:
                vals = []
                for idx, col in zip(col_indices, target_cols):
                    v = r[idx] if idx < len(r) else None
                    if v is None and col in nn_map:
                        v = nn_map[col]
                    vals.append(v)
                filtered_rows.append(tuple(vals) + extra_vals)

            placeholders = ', '.join(['?'] * len(final_cols))
            col_sql = ', '.join(f'"{c}"' for c in final_cols)
            conn.executemany(
                f'INSERT OR REPLACE INTO "{table_name}" ({col_sql}) VALUES ({placeholders});',
                filtered_rows,
            )
            tables_loaded.add(table_name)
            rows_loaded += len(filtered_rows)

        conn.commit()
    except Exception:
        conn.rollback()
        conn.close()
        if staging_db.exists():
            staging_db.unlink()
        raise

    conn.execute("PRAGMA journal_mode = DELETE;")
    conn.close()

    if rows_loaded == 0:
        if staging_db.exists():
            staging_db.unlink()
        raise ValueError("No INSERT records matching Seed ERP / Mian Traders tables were found in that .sql file.")

    # Backup existing db before replacing
    if target_db_path.exists():
        backup_path = target_db_path.with_suffix('.sqlite3.bak')
        try:
            shutil.copy2(target_db_path, backup_path)
        except Exception:
            pass

    # Use SQLite online backup API to replace target_db_path safely without
    # triggering Windows file-lock errors ([WinError 32]) on -wal/-shm sidecars.
    src_conn = sqlite3.connect(str(staging_db))
    dst_conn = sqlite3.connect(str(target_db_path), timeout=30)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    if staging_db.exists():
        try:
            staging_db.unlink()
        except Exception:
            pass

    return len(tables_loaded), rows_loaded

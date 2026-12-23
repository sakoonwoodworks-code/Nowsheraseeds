"""
Standalone Offline Windows Desktop Launcher for Nowshera Seeds & Mian Traders ERP.
Runs Django + Waitress locally on 127.0.0.1 without requiring Python or internet.
Supports 1-click Hostinger phpMyAdmin (.sql) import and optional local MySQL mode.
"""
import os
import sys
import io
import json
import time
import socket
import threading
import subprocess
import webbrowser
from pathlib import Path


def get_bundle_dir():
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def get_data_dir():
    local_app_data = os.environ.get('LOCALAPPDATA') or str(Path.home() / 'AppData' / 'Local')
    data_dir = Path(local_app_data) / 'NowsheraSeedsERP' / 'data'
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / 'media').mkdir(parents=True, exist_ok=True)
    return data_dir


def load_db_config(data_dir):
    cfg_path = data_dir / 'db_config.json'
    if cfg_path.exists():
        try:
            with open(cfg_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {'mode': 'sqlite'}


def save_db_config(data_dir, cfg):
    cfg_path = data_dir / 'db_config.json'
    with open(cfg_path, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, indent=2)


def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex(('127.0.0.1', port)) == 0


def is_our_erp_running(port):
    if not is_port_in_use(port):
        return False
    try:
        import urllib.request
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/login/', timeout=1.5) as resp:
            body = resp.read(2048).decode('utf-8', errors='ignore')
            return 'Nowshera' in body or 'ERP' in body or resp.status == 200
    except Exception:
        return False


def find_free_port(start_port=8000):
    for p in range(start_port, start_port + 20):
        if not is_port_in_use(p):
            return p
    return start_port


def find_browser_app_exe():
    candidates = [
        Path(os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)')) / 'Microsoft' / 'Edge' / 'Application' / 'msedge.exe',
        Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Microsoft' / 'Edge' / 'Application' / 'msedge.exe',
        Path(os.environ.get('LOCALAPPDATA', '')) / 'Microsoft' / 'Edge' / 'Application' / 'msedge.exe',
        Path(os.environ.get('ProgramFiles', r'C:\Program Files')) / 'Google' / 'Chrome' / 'Application' / 'chrome.exe',
        Path(os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)')) / 'Google' / 'Chrome' / 'Application' / 'chrome.exe',
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    return None


def open_app_window(url):
    local_app_data = os.environ.get('LOCALAPPDATA') or str(Path.home() / 'AppData' / 'Local')
    profile_dir = Path(local_app_data) / 'NowsheraSeedsERP' / 'BrowserProfile'
    profile_dir.mkdir(parents=True, exist_ok=True)

    browser = find_browser_app_exe()
    if browser:
        subprocess.Popen([
            browser,
            f'--app={url}',
            f'--user-data-dir={profile_dir}',
            '--window-size=1366,820',
            '--no-first-run',
            '--no-default-browser-check',
        ])
    else:
        webbrowser.open(url)


def main():
    bundle_dir = get_bundle_dir()
    data_dir = get_data_dir()
    db_path = data_dir / 'db.sqlite3'
    media_dir = data_dir / 'media'
    log_path = data_dir / 'erp_server.log'

    if sys.stdout is None:
        sys.stdout = io.StringIO()
    if sys.stderr is None:
        sys.stderr = io.StringIO()

    # If already running on port 8000, just open the portal window and exit
    if is_our_erp_running(8000):
        open_app_window('http://127.0.0.1:8000/login/')
        return

    port = find_free_port(8000)

    if str(bundle_dir) not in sys.path:
        sys.path.insert(0, str(bundle_dir))
    win_dir = Path(__file__).resolve().parent
    if str(win_dir) not in sys.path:
        sys.path.insert(0, str(win_dir))

    db_cfg = load_db_config(data_dir)
    os.environ['DJANGO_SETTINGS_MODULE'] = 'seed_erp.settings'
    os.environ['DEBUG'] = 'True'
    os.environ['ALLOWED_HOSTS'] = '127.0.0.1,localhost,*'
    os.environ['DATABASE_URL'] = ''
    os.environ['SQLITE_DB_PATH'] = str(db_path)
    os.environ['MEDIA_ROOT'] = str(media_dir)

    if db_cfg.get('mode') == 'mysql' and db_cfg.get('name'):
        os.environ['DB_HOST'] = db_cfg.get('host', '127.0.0.1')
        os.environ['DB_PORT'] = str(db_cfg.get('port', '3306'))
        os.environ['DB_NAME'] = db_cfg.get('name', '')
        os.environ['DB_USER'] = db_cfg.get('user', '')
        os.environ['DB_PASSWORD'] = db_cfg.get('password', '')
    else:
        os.environ['DB_NAME'] = ''

    import tkinter as tk
    from tkinter import filedialog, messagebox

    root = tk.Tk()
    root.title('Nowshera Seeds & Mian Traders ERP')
    root.geometry('450x345')
    root.resizable(False, False)
    root.configure(bg='#0a2a20')

    ico_path = bundle_dir / 'static' / 'icon.ico'
    if ico_path.exists():
        try:
            root.iconbitmap(str(ico_path))
        except Exception:
            pass

    header = tk.Label(
        root,
        text='Nowshera Seeds & Mian Traders ERP',
        font=('Segoe UI', 13, 'bold'),
        fg='#ffffff',
        bg='#0a2a20',
        pady=10,
    )
    header.pack()

    status_var = tk.StringVar(value='Initializing local ERP database and server...')
    status_lbl = tk.Label(
        root,
        textvariable=status_var,
        font=('Segoe UI', 10),
        fg='#e9bd66',
        bg='#0a2a20',
        wraplength=410,
    )
    status_lbl.pack(pady=(0, 10))

    btn_frame = tk.Frame(root, bg='#0a2a20')
    btn_frame.pack(pady=4)

    portal_url = f'http://127.0.0.1:{port}/login/'
    website_url = f'http://127.0.0.1:{port}/'

    open_btn = tk.Button(
        btn_frame,
        text='Open ERP Portal (Login)',
        font=('Segoe UI', 10, 'bold'),
        bg='#177a58',
        fg='#ffffff',
        activebackground='#1f9d6f',
        activeforeground='#ffffff',
        relief='flat',
        width=30,
        pady=6,
        state='disabled',
        command=lambda: open_app_window(portal_url),
    )
    open_btn.pack(pady=4)

    web_btn = tk.Button(
        btn_frame,
        text='Open Public Website',
        font=('Segoe UI', 10),
        bg='#14503c',
        fg='#ffffff',
        activebackground='#177a58',
        activeforeground='#ffffff',
        relief='flat',
        width=30,
        pady=5,
        state='disabled',
        command=lambda: open_app_window(website_url),
    )
    web_btn.pack(pady=4)

    def on_import_sql():
        if db_cfg.get('mode') == 'mysql':
            messagebox.showinfo(
                'MySQL Mode Active',
                'You are currently connected to a Local MySQL Server.\n'
                'In MySQL mode, import your .sql file directly via phpMyAdmin/MySQL, '
                'or switch to Built-in Local SQL Database in Database Settings.',
            )
            return

        sql_file = filedialog.askopenfilename(
            title='Select Hostinger / phpMyAdmin .sql Backup File',
            filetypes=[('SQL Backup Files', '*.sql'), ('All Files', '*.*')],
        )
        if not sql_file:
            return

        confirm = messagebox.askyesno(
            'Replace Local Database?',
            f'This will import data from:\n{sql_file}\n\nand replace the current local database '
            '(a backup .sqlite3.bak will be saved automatically).\n\nContinue?',
        )
        if not confirm:
            return

        status_var.set('Importing Hostinger .sql database... Please wait.')
        root.update_idletasks()

        try:
            import gc
            from django.db import connections
            from django.core.management import call_command
            from sql_importer import import_mysql_dump_to_sqlite

            try:
                with connections['default'].cursor() as c:
                    c.execute('PRAGMA wal_checkpoint(TRUNCATE);')
            except Exception:
                pass
            connections.close_all()
            gc.collect()

            def migrate_staging(staging_db_path):
                import sqlite3
                old_name = connections.databases['default']['NAME']
                connections.close_all()
                connections.databases['default']['NAME'] = str(staging_db_path)
                try:
                    call_command('migrate', interactive=False, verbosity=0, stdout=io.StringIO(), stderr=io.StringIO())
                finally:
                    connections.close_all()
                    connections.databases['default']['NAME'] = old_name

            tables_count, rows_count = import_mysql_dump_to_sqlite(sql_file, db_path, migrate_fn=migrate_staging)
            connections.close_all()

            try:
                from apps.settings_app.models import CompanyProfile
                company = CompanyProfile.get_instance()
                company.erp_base_url = f'http://127.0.0.1:{port}'
                company.save(update_fields=['erp_base_url'])
            except Exception:
                pass

            status_var.set(f'Imported {rows_count} records across {tables_count} tables!\nRunning at http://127.0.0.1:{port}')
            messagebox.showinfo(
                'SQL Import Complete',
                f'Successfully imported {rows_count} records across {tables_count} tables from:\n{os.path.basename(sql_file)}\n\n'
                'Your Hostinger data is now live locally!',
            )
            open_app_window(portal_url)
        except Exception as exc:
            status_var.set(f'Running locally at http://127.0.0.1:{port}')
            messagebox.showerror('SQL Import Failed', f'Could not import .sql file:\n{exc}')

    import_btn = tk.Button(
        btn_frame,
        text='Import Hostinger .sql Database',
        font=('Segoe UI', 10, 'bold'),
        bg='#d8a03c',
        fg='#071e17',
        activebackground='#e9bd66',
        activeforeground='#071e17',
        relief='flat',
        width=30,
        pady=5,
        state='disabled',
        command=on_import_sql,
    )
    import_btn.pack(pady=4)

    def on_db_settings():
        dlg = tk.Toplevel(root)
        dlg.title('Database Settings (SQL / Local MySQL)')
        dlg.geometry('400x340')
        dlg.resizable(False, False)
        dlg.configure(bg='#fdfbf6')
        dlg.transient(root)
        dlg.grab_set()

        mode_var = tk.StringVar(value=db_cfg.get('mode', 'sqlite'))
        tk.Label(dlg, text='Database Engine:', font=('Segoe UI', 10, 'bold'), bg='#fdfbf6', fg='#0a2a20').pack(anchor='w', padx=20, pady=(14, 4))
        tk.Radiobutton(dlg, text='Built-in Local SQL Database (Zero Setup + .sql Import)', variable=mode_var, value='sqlite', bg='#fdfbf6').pack(anchor='w', padx=20)
        tk.Radiobutton(dlg, text='Local MySQL Server (XAMPP / MySQL on 127.0.0.1)', variable=mode_var, value='mysql', bg='#fdfbf6').pack(anchor='w', padx=20, pady=(0, 8))

        fields_frame = tk.Frame(dlg, bg='#fdfbf6')
        fields_frame.pack(fill='x', padx=20, pady=4)

        def add_row(label_text, default_val, show=None):
            row = tk.Frame(fields_frame, bg='#fdfbf6')
            row.pack(fill='x', pady=3)
            tk.Label(row, text=label_text, width=14, anchor='w', bg='#fdfbf6', font=('Segoe UI', 9)).pack(side='left')
            ent = tk.Entry(row, show=show)
            ent.insert(0, default_val)
            ent.pack(side='left', fill='x', expand=True)
            return ent

        host_e = add_row('MySQL Host:', db_cfg.get('host', '127.0.0.1'))
        port_e = add_row('MySQL Port:', str(db_cfg.get('port', '3306')))
        name_e = add_row('Database Name:', db_cfg.get('name', 'nowshera_db'))
        user_e = add_row('Username:', db_cfg.get('user', 'root'))
        pass_e = add_row('Password:', db_cfg.get('password', ''), show='*')

        def save_and_restart():
            new_cfg = {
                'mode': mode_var.get(),
                'host': host_e.get().strip() or '127.0.0.1',
                'port': port_e.get().strip() or '3306',
                'name': name_e.get().strip(),
                'user': user_e.get().strip(),
                'password': pass_e.get(),
            }
            if new_cfg['mode'] == 'mysql' and not new_cfg['name']:
                messagebox.showwarning('Missing Database Name', 'Please enter your local MySQL database name.', parent=dlg)
                return
            save_db_config(data_dir, new_cfg)
            messagebox.showinfo('Saved', 'Database settings saved. Please reopen Nowshera Seeds ERP to apply.', parent=dlg)
            on_exit()

        tk.Button(
            dlg,
            text='Save Settings & Exit Server',
            font=('Segoe UI', 10, 'bold'),
            bg='#177a58',
            fg='#ffffff',
            relief='flat',
            pady=6,
            command=save_and_restart,
        ).pack(fill='x', padx=20, pady=16)

    bottom_frame = tk.Frame(root, bg='#0a2a20')
    bottom_frame.pack(pady=10)

    tk.Button(
        bottom_frame,
        text='DB Settings',
        font=('Segoe UI', 9),
        bg='#0f3a2c',
        fg='#d3e1db',
        relief='flat',
        width=13,
        pady=4,
        command=on_db_settings,
    ).pack(side='left', padx=4)

    tk.Button(
        bottom_frame,
        text='Data Folder',
        font=('Segoe UI', 9),
        bg='#0f3a2c',
        fg='#d3e1db',
        relief='flat',
        width=13,
        pady=4,
        command=lambda: os.startfile(str(data_dir)),
    ).pack(side='left', padx=4)

    server_ref = {'server': None}

    def on_exit():
        if server_ref['server'] is not None:
            try:
                server_ref['server'].close()
            except Exception:
                pass
        root.destroy()
        os._exit(0)

    tk.Button(
        bottom_frame,
        text='Stop & Exit',
        font=('Segoe UI', 9),
        bg='#8a2f22',
        fg='#ffffff',
        relief='flat',
        width=13,
        pady=4,
        command=on_exit,
    ).pack(side='left', padx=4)

    root.protocol('WM_DELETE_WINDOW', on_exit)

    def start_backend():
        try:
            import django
            django.setup()

            from django.core.management import call_command
            is_first_run = (db_cfg.get('mode') != 'mysql') and (not db_path.exists() or db_path.stat().st_size == 0)

            call_command('migrate', interactive=False, verbosity=0, stdout=io.StringIO(), stderr=io.StringIO())
            if is_first_run:
                call_command('setup_production', verbosity=0, stdout=io.StringIO(), stderr=io.StringIO())

            try:
                from apps.settings_app.models import CompanyProfile
                company = CompanyProfile.get_instance()
                company.erp_base_url = f'http://127.0.0.1:{port}'
                company.save(update_fields=['erp_base_url'])
            except Exception:
                pass

            from seed_erp.wsgi import application
            from waitress import create_server

            srv = create_server(application, host='127.0.0.1', port=port, threads=8)
            server_ref['server'] = srv

            mode_label = f"MySQL ({db_cfg.get('name')})" if db_cfg.get('mode') == 'mysql' else 'Local SQL DB'

            def ready_ui():
                status_var.set(f'Running on http://127.0.0.1:{port}  [{mode_label}]\nDefault Admin: admin  |  Password: admin123')
                open_btn.config(state='normal')
                web_btn.config(state='normal')
                import_btn.config(state='normal')
                open_app_window(portal_url)
                root.iconify()

            root.after(200, ready_ui)
            srv.run()
        except Exception as exc:
            with open(log_path, 'a', encoding='utf-8') as f:
                import traceback
                f.write(traceback.format_exc() + '\n')

            def show_err():
                messagebox.showerror(
                    'Startup Error',
                    f'Could not start local ERP server:\n{exc}\n\nLog saved at:\n{log_path}',
                )
                on_exit()

            root.after(0, show_err)

    threading.Thread(target=start_backend, daemon=True).start()
    root.mainloop()


if __name__ == '__main__':
    main()

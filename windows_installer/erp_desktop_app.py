"""
Standalone Offline Windows Desktop Launcher for Nowshera Seeds & Mian Traders ERP.
Runs Django + Waitress locally on 127.0.0.1 without requiring Python or internet.
"""
import os
import sys
import io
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

    # Configure environment BEFORE importing Django
    if str(bundle_dir) not in sys.path:
        sys.path.insert(0, str(bundle_dir))

    os.environ['DJANGO_SETTINGS_MODULE'] = 'seed_erp.settings'
    os.environ['DEBUG'] = 'True'
    os.environ['ALLOWED_HOSTS'] = '127.0.0.1,localhost,*'
    os.environ['DATABASE_URL'] = ''
    os.environ['DB_NAME'] = ''
    os.environ['SQLITE_DB_PATH'] = str(db_path)
    os.environ['MEDIA_ROOT'] = str(media_dir)

    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.title('Nowshera Seeds & Mian Traders ERP')
    root.geometry('430x270')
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
        pady=12,
    )
    header.pack()

    status_var = tk.StringVar(value='Initializing local ERP database and server...')
    status_lbl = tk.Label(
        root,
        textvariable=status_var,
        font=('Segoe UI', 10),
        fg='#e9bd66',
        bg='#0a2a20',
        wraplength=390,
    )
    status_lbl.pack(pady=(0, 12))

    btn_frame = tk.Frame(root, bg='#0a2a20')
    btn_frame.pack(pady=6)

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
        width=26,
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
        width=26,
        pady=5,
        state='disabled',
        command=lambda: open_app_window(website_url),
    )
    web_btn.pack(pady=4)

    bottom_frame = tk.Frame(root, bg='#0a2a20')
    bottom_frame.pack(pady=10)

    tk.Button(
        bottom_frame,
        text='Open Data Folder',
        font=('Segoe UI', 9),
        bg='#0f3a2c',
        fg='#d3e1db',
        relief='flat',
        width=16,
        pady=4,
        command=lambda: os.startfile(str(data_dir)),
    ).pack(side='left', padx=6)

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
        text='Stop Server & Exit',
        font=('Segoe UI', 9),
        bg='#8a2f22',
        fg='#ffffff',
        relief='flat',
        width=16,
        pady=4,
        command=on_exit,
    ).pack(side='left', padx=6)

    root.protocol('WM_DELETE_WINDOW', on_exit)

    def start_backend():
        try:
            import django
            django.setup()

            from django.core.management import call_command
            is_first_run = not db_path.exists() or db_path.stat().st_size == 0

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

            def ready_ui():
                status_var.set(f'Running locally at http://127.0.0.1:{port}\nDefault Admin: admin  |  Password: admin123')
                open_btn.config(state='normal')
                web_btn.config(state='normal')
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

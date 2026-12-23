# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

project_root = os.path.abspath(os.path.join(SPECPATH, '..'))

datas = [
    (os.path.join(project_root, 'apps'), 'apps'),
    (os.path.join(project_root, 'seed_erp'), 'seed_erp'),
    (os.path.join(project_root, 'templates'), 'templates'),
    (os.path.join(project_root, 'static'), 'static'),
    (os.path.join(project_root, 'data_backup.json'), '.'),
]
datas += collect_data_files('django')
datas += collect_data_files('rest_framework')
datas += collect_data_files('reportlab')
datas += collect_data_files('tzdata')

hiddenimports = []
hiddenimports += collect_submodules('apps')
hiddenimports += collect_submodules('seed_erp')
hiddenimports += collect_submodules('django')
hiddenimports += collect_submodules('rest_framework')
hiddenimports += collect_submodules('whitenoise')
hiddenimports += collect_submodules('waitress')
hiddenimports += collect_submodules('reportlab')
hiddenimports += collect_submodules('openpyxl')
hiddenimports += collect_submodules('qrcode')
hiddenimports += collect_submodules('dj_database_url')
hiddenimports += ['pandas', 'PIL', 'PIL.Image', 'PIL.ImageDraw', 'PIL.ImageFont', 'sqlite3', '_sqlite3', 'pymysql', 'cryptography', 'sql_importer']

excludes = [
    'torch', 'torchvision', 'torchaudio', 'transformers', 'diffusers',
    'ultralytics', 'cv2', 'mediapipe', 'onnx', 'onnxruntime', 'onnxslim',
    'tensorflow', 'scipy', 'sklearn', 'scikit-learn', 'matplotlib', 'seaborn',
    'plotly', 'altair', 'pydeck', 'streamlit', 'playwright', 'selenium',
    'PyQt5', 'PyQt6', 'PySide2', 'PySide6', 'customtkinter',
    'IPython', 'ipykernel', 'jupyter', 'jupyter_client', 'jupyter_core',
    'ollama', 'huggingface_hub', 'pyarrow', 'polars', 'dlib', 'face_recognition',
]

a = Analysis(
    [os.path.join(SPECPATH, 'erp_desktop_app.py')],
    pathex=[project_root],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='NowsheraSeedsERP',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=os.path.join(project_root, 'static', 'icon.ico'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name='NowsheraSeedsERP',
)

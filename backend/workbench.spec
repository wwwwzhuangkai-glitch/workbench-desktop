# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for 试题工作台 backend."""
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

block_cipher = None
root = Path(SPECPATH)

# Collect ALL submodules from key packages to avoid missing imports
hidden = []
hidden += collect_submodules('app')
hidden += collect_submodules('uvicorn')
hidden += collect_submodules('fastapi')
hidden += collect_submodules('starlette')
hidden += collect_submodules('sqlalchemy')
hidden += collect_submodules('httpx')
hidden += collect_submodules('httpcore')
hidden += collect_submodules('anyio')
hidden += ['aiosqlite', 'sniffio', 'certifi', 'multipart', 'python_multipart',
           'google.genai', 'pydantic', 'pydantic_core']

a = Analysis(
    [str(root / 'run.py')],
    pathex=[str(root)],
    binaries=[],
    datas=[
        # App source (needed for dynamic imports)
        (str(root / 'app'), 'app'),
        # Static files
        (str(root / 'app' / 'static'), 'app/static'),
        # Frontend dist (if built)
        (str(root / 'frontend_dist'), 'frontend_dist')
            if (root / 'frontend_dist').exists() else (str(root / 'app' / 'static'), 'frontend_dist_placeholder'),
    ],
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='workbench-backend',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name='workbench-backend',
)

# -*- mode: python ; coding: utf-8 -*-
<<<<<<< HEAD
from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.hooks import collect_all

datas = [('styles.py', '.'), ('img', 'img')]
binaries = []
hiddenimports = ['migracion_actualizar_listas', 'PIL._tkinter_finder', 'dotenv']
hiddenimports += collect_submodules('fpdf')
tmp_ret = collect_all('ttkbootstrap')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
=======
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e


a = Analysis(
    ['main.py'],
    pathex=[],
<<<<<<< HEAD
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
=======
    binaries=[],
    datas=[('styles.py', '.'), ('img', 'img')],
    hiddenimports=['migracion_actualizar_listas'],
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='HerrajesContable',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
<<<<<<< HEAD
    icon=['img/avocado.ico'],
=======
    icon=['img\\avocado.ico'],
>>>>>>> 5624bafd76b7a2dbd826bb79ea62adb8f35b241e
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='HerrajesContable',
)

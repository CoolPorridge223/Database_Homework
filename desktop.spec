# -*- mode: python ; coding: utf-8 -*-
a = Analysis(
    ['src/desktop.py'],
    pathex=[],
    binaries=[],
    datas=[('assets','assets')],
    hiddenimports=['pymysql._auth','cryptography.hazmat.primitives.asymmetric.rsa'],
    hookspath=[],runtime_hooks=[],
    excludes=['tkinter','aiohttp','PySide6.QtWebEngineCore','PySide6.QtWebEngineWidgets','PySide6.QtQml','PySide6.QtQuick'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name='学业过程管理系统', icon='assets/school.ico',
    console=False, debug=False, strip=False, upx=False,
    disable_windowed_traceback=False
)

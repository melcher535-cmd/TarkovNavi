# -*- mode: python ; coding: utf-8 -*-
# Bauen (im Projektordner):  py -m PyInstaller --noconfirm TarkovNav.spec
import os
import re

a = Analysis(
    ['src/main.py'],
    pathex=['src'],
    datas=([('vendor/tesseract', 'tesseract')] if os.path.isdir('vendor/tesseract') else []) + [('assets', 'assets'), ('src/qml', 'qml'),
           ('streamdeck/de.deadcliff.tarkovnavi.streamDeckPlugin', 'streamdeck')],
    hiddenimports=['PySide6.QtSvg', 'PySide6.QtNetwork', 'PySide6.QtQuickControls2'],
    excludes=['tkinter', 'numpy', 'pandas', 'PySide6.QtWidgets', 'pytest'],
)
# Nicht benötigte Qt-Teile weglassen: kleinere Datei, schnellerer Start.
UNUSED = re.compile(
    r'PySide6[\\/](opengl32sw|translations|Qt6?(VirtualKeyboard|Pdf|Quick3D|Test|Designer|Sql|Help|Labs\w*|'
    r'QuickControls2(Fusion|Material|Universal|Imagine|FluentWinUI3|WindowsStyleImpl)\w*|QuickDialogs\w*|QuickTimeline\w*|QuickParticles)\b|'
    r'qml[\\/](Qt[\\/]labs|QtTest|QtQuick[\\/](Controls[\\/](Fusion|Material|Universal|Imagine|FluentWinUI3|Windows|designer)|'
    r'Dialogs|LocalStorage|Particles|Pdf|Scene2D|Scene3D|Timeline|VirtualKeyboard|tooling|VectorImage))|'
    r'plugins[\\/](platforminputcontexts|sqldrivers|qmltooling|designer|generic))', re.I)
a.binaries = [b for b in a.binaries if not UNUSED.search(b[0])]
a.datas = [d for d in a.datas if not UNUSED.search(d[0])]
pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name='TarkovNav',
    console=False,
    upx=False,
    icon=['assets/TarkovNav.ico'],
)

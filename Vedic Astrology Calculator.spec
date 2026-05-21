# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('/opt/homebrew/lib/python3.12/site-packages/customtkinter', 'customtkinter'), ('/Users/alex/PyProjects/RealProjects/Astrology/app/data/cities.db', 'data'), ('/Users/alex/PyProjects/RealProjects/Astrology/prompts/vedic_analysis_system_prompt.md', 'prompts')]
binaries = []
hiddenimports = ['swisseph', 'customtkinter', 'timezonefinder', 'zoneinfo', 'h3']
tmp_ret = collect_all('customtkinter')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('timezonefinder')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['/Users/alex/PyProjects/RealProjects/Astrology/app/gui.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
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
    name='Vedic Astrology Calculator',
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
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Vedic Astrology Calculator',
)
app = BUNDLE(
    coll,
    name='Vedic Astrology Calculator.app',
    icon=None,
    bundle_identifier=None,
)

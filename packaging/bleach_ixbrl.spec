# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller single-file build, including Arelle's offline XBRL schemas."""
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, copy_metadata

root = Path(SPECPATH).parent
icon = root / "packaging/bleach_ixbrl.ico"
data = [
    (str(root / folder), folder)
    for folder in ("templates", "webapp/static", "webapp/templates", "examples")
]
data.append((str(icon), "packaging"))
data.extend(collect_data_files("arelle", includes=[
    "config/**/*", "resources/cache/**/*", "locale/**/*", "images/**/*",
]))
data.extend(copy_metadata("arelle-release"))

analysis = Analysis(
    [str(root / "desktop.py")], pathex=[str(root)], datas=data,
    hiddenimports=["pystray._win32", "webview.platforms.edgechromium",
                   "webview.platforms.winforms", "arelle.api.Session"],
    excludes=["pytest", "playwright", "xlwt", "matplotlib", "scipy"],
)
exe = EXE(
    PYZ(analysis.pure), analysis.scripts, analysis.binaries, analysis.datas, [],
    name="BLEACHiXBRL", console=False, icon=str(icon), upx=False,
)

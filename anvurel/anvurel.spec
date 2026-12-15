# Build with: pyinstaller --clean anvurel.spec
import re
from pathlib import Path
from PyInstaller.utils.hooks import collect_all
from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable,
                                                 VarFileInfo, VarStruct, VSVersionInfo)

ROOT = Path(SPECPATH)
VERSION = re.search(r"VERSION = '([^']+)'", (ROOT / 'automation.py').read_text(encoding='utf-8')).group(1)
NUMBERS = tuple(int(x) for x in VERSION.split('.')) + (0,)
VERSION_INFO = VSVersionInfo(
    ffi=FixedFileInfo(filevers=NUMBERS, prodvers=NUMBERS),
    kids=[StringFileInfo([StringTable('040904B0', [
              StringStruct('FileDescription', 'ADELA'),
              StringStruct('ProductName', 'ADELA'),
              StringStruct('FileVersion', VERSION),
              StringStruct('ProductVersion', VERSION),
              StringStruct('OriginalFilename', 'ADELA.exe'),
              StringStruct('InternalName', 'ADELA')])]),
          VarFileInfo([VarStruct('Translation', [1033, 1200])])])
# The user guide is rendered from these files when the Help menu opens it.
datas = [
    (str(ROOT / 'assets' / 'anvurel.ico'), 'assets'),
    (str(ROOT / 'docs' / 'guide'), 'docs/guide'),
    (str(ROOT / 'docs' / 'images'), 'docs/images'),
    (str(ROOT / 'CHANGELOG.md'), '.'),
]
binaries, hiddenimports = [], []
for package in ('parselmouth', 'faster_whisper', 'ctranslate2', 'av'):
    package_datas, package_binaries, package_hidden = collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hidden

a = Analysis(
    [str(ROOT / 'app.py')],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pytest'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='ADELA',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    icon=str(ROOT / 'assets' / 'anvurel.ico'),
    version=VERSION_INFO,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    name='ADELA',
)

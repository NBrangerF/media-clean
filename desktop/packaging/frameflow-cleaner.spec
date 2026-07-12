# Build on Windows: pyinstaller --noconfirm desktop/packaging/frameflow-cleaner.spec
from pathlib import Path

root = Path(SPECPATH).parent.parent
resources = root / "resources"
datas = [(str(resources), "resources")]

a = Analysis([str(root / "frameflow_cleaner" / "main.py")], pathex=[str(root)], datas=datas, hiddenimports=["PySide6"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Frameflow Cleaner", console=False, debug=False, strip=False, upx=False)
coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas, name="Frameflow Cleaner")

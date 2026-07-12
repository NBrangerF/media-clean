# Build on Windows: pyinstaller --noconfirm desktop/packaging/frameflow-cleaner.spec
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files

# SPECPATH is the directory holding this spec: <repo>/desktop/packaging.
root = Path(SPECPATH).parent
resources = root / "resources"
datas = [(str(resources), "resources"), *collect_data_files("remove_ai_watermarks")]

a = Analysis([str(root / "frameflow_cleaner" / "main.py")], pathex=[str(root)], datas=datas, hiddenimports=["PySide6", "remove_ai_watermarks.gemini_engine"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Frameflow Cleaner", console=False, debug=False, strip=False, upx=False)
coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas, name="Frameflow Cleaner")

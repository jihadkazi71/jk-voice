# PyInstaller spec for JK Voice: one-dir, windowed. Build on Windows only.
# Output: dist/JKVoice/JKVoice.exe (+ _internal with all libraries)
from PyInstaller.utils.hooks import collect_all, collect_dynamic_libs

datas, binaries, hiddenimports = [], [], []
# pytinyasr loads tinyasr.dll + models.json as real files via ctypes.
d, b, h = collect_all("pytinyasr")
datas += d
binaries += b
hiddenimports += h
# sounddevice PortAudio DLL.
binaries += collect_dynamic_libs("_sounddevice_data")
hiddenimports += ["sounddevice", "_sounddevice_data", "cffi", "_cffi_backend",
                  "keyboard", "certifi"]
datas += [("assets", "assets")]

a = Analysis(
    ["run.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtQml",
              "PySide6.QtQuick", "PySide6.QtSql", "PySide6.QtTest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="JKVoice",
    console=False,
    icon="assets/jk-voice.ico",
    version="version_info.txt",
)
coll = COLLECT(exe, a.binaries, a.datas, name="JKVoice")

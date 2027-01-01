"""JK Voice entry point. Double-click launcher uses this file.

--version / --help / --selftest must not import Qt (app.main pulls in
PySide6), so the real app is imported lazily, only for a normal launch.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def _cli(argv: list) -> int | None:
    """Handle no-GUI flags. Returns an exit code, or None to launch."""
    if "--version" in argv or "-V" in argv:
        from app import APP_NAME, __version__

        print(f"{APP_NAME} {__version__}")
        return 0
    if "--help" in argv or "-h" in argv:
        from app import APP_NAME, __version__

        print(f"{APP_NAME} {__version__} - Bangla + English dictation, 100% local")
        print("Usage: JKVoice.exe [--version] [--selftest]")
        print("Dictation: Ctrl+Windows press kore bolo, abar press korle paste.")
        return 0
    if "--selftest" in argv:
        from app.selftest import run_selftest

        return run_selftest()
    return None


if __name__ == "__main__":
    code = _cli(sys.argv[1:])
    if code is not None:
        raise SystemExit(code)
    from app.main import main

    raise SystemExit(main(sys.argv[1:]))

"""JK Voice self-test: no GUI, no mic, no model download.

Used by CI on the Windows runner (JKVoice.exe --selftest) and locally.
Checks imports, config, code-switching, cleanup and hotkey parsing.
Returns 0 on pass, 1 on fail.
"""
from __future__ import annotations

import tempfile
import traceback
from pathlib import Path


def run_selftest() -> int:
    checks = []

    def check(name, fn):
        try:
            fn()
            checks.append((name, True, ""))
            print(f"PASS {name}")
        except Exception as exc:  # noqa: BLE001 - report every failure
            checks.append((name, False, str(exc)))
            print(f"FAIL {name}: {exc}")
            traceback.print_exc()

    def imports():
        import sys

        import keyboard  # noqa: F401
        import numpy  # noqa: F401
        import pytinyasr  # noqa: F401
        try:
            import sounddevice  # noqa: F401
        except OSError:
            # Linux dev machines may lack PortAudio; the Windows wheel
            # bundles it, so on Windows this must import cleanly.
            if sys.platform.startswith("win"):
                raise
            print("WARN sounddevice: PortAudio missing (Linux dev only)")
        from PySide6 import QtWidgets  # noqa: F401

        from app import APP_NAME, __version__
        assert APP_NAME == "JK Voice", APP_NAME
        assert __version__ == "1.0.3", __version__

    def assets():
        from app.assets import asset_path

        for name in ("jk-voice.ico", "jk-voice.png"):
            path = asset_path(name)
            assert path.is_file() and path.stat().st_size > 1000, path

    def config():
        from app.config import Settings, Store

        settings = Settings().validate()
        assert settings.hotkey == "ctrl+windows"
        assert "JK Voice" in settings.dictionary
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp))
            store.settings.language = "en"
            store.save_settings()
            store.add_history("test lekha", "bn")
            again = Store(Path(tmp))
            assert again.settings.language == "en"
            assert again.history and again.history[0]["text"] == "test lekha"

    def codeswitch():
        from app.codeswitch import apply_dictionary

        out = apply_dictionary("আমি আজকে মিটিংয়ে ক্লায়েন্টের সাথে প্রজেক্ট রিপোর্ট নিয়ে কথা বলব")
        assert "meeting-এ" in out, out
        assert "client-এর" in out, out
        assert "project" in out and "report" in out, out

    def cleanup():
        from app.cleanup import clean_text

        assert clean_text("hello world i am ready", "en") == \
            "Hello world I am ready."
        assert clean_text("আমি আজকে যাব", "bn") == "আমি আজকে যাব।"
        # Smart punctuation: question gets ?, not danda.
        assert clean_text("তুমি কি আজকে যাবা", "bn") == "তুমি কি আজকে যাবা?"
        assert clean_text("দাঁড়াইয়া use করা হয় নাই", "bn") == \
            "দাঁড়ি use করা হয় নাই।"

    def hotkeys():
        from app.hotkeys import TapHoldMachine, format_hotkey, parse_hotkey

        assert parse_hotkey("ctrl+windows")
        assert format_hotkey("ctrl+windows") == "Ctrl+Win"
        machine = TapHoldMachine("smart")
        assert machine.press(now=0.0) == "start"
        assert machine.release(now=0.2) is None
        assert machine.press(now=1.0) == "stop"

    def v103_logic():
        from datetime import date

        from app.capture_health import CaptureHealth
        from app.hotkeys import validate_hotkey, validate_hotkey_pair
        from app.update_check import is_newer, should_check

        assert is_newer("v1.0.4", "1.0.3") and not is_newer("1.0.3", "1.0.3")
        assert should_check("", date(2027, 1, 2))
        assert not should_check("2027-01-02", date(2027, 1, 2))
        health = CaptureHealth(0.0)
        health.frame(0.1, rms=0.05)
        assert health.state(2.0) == "ok"
        assert health.state(2.2) == "error"  # frame stall over 2s
        for bad in ("a", "ctrl", "windows", "ctrl+ctrl"):
            try:
                validate_hotkey(bad)
                raise AssertionError(bad)
            except ValueError:
                pass
        validate_hotkey_pair("ctrl+windows", "ctrl+shift+l")

    for name, fn in (("imports", imports), ("assets", assets),
                     ("config", config), ("codeswitch", codeswitch),
                     ("cleanup", cleanup), ("hotkeys", hotkeys),
                     ("v103_logic", v103_logic)):
        check(name, fn)

    failed = [name for name, ok, _ in checks if not ok]
    if failed:
        print(f"SELFTEST FAIL: {', '.join(failed)}")
        return 1
    print("SELFTEST OK: JK Voice 1.0.3")
    return 0

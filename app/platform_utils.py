"""Windows integration: paste at cursor, autostart, tray icon."""
from __future__ import annotations

import logging
import sys

log = logging.getLogger(__name__)
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "JKVoice"
_OLD_RUN_VALUE = "KataDictate"  # pre-rebrand, removed on set (internal)


def launch_command() -> str:
    """Command Windows should run at login / from the shortcut."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    pythonw = Path(sys.executable).with_name(
        "pythonw.exe" if sys.platform.startswith("win") else "pythonw")
    exe = pythonw if pythonw.exists() else Path(sys.executable)
    return f'"{exe}" "{root / "run.py"}"'


def set_autostart(enabled: bool) -> bool:
    if not sys.platform.startswith("win"):
        log.info("autostart only on Windows (enabled=%s)", enabled)
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                            winreg.KEY_SET_VALUE) as key:
            # Clean up the pre-rebrand autostart entry, if any.
            try:
                winreg.DeleteValue(key, _OLD_RUN_VALUE)
            except FileNotFoundError:
                pass
            if enabled:
                winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, launch_command())
            else:
                try:
                    winreg.DeleteValue(key, RUN_VALUE)
                except FileNotFoundError:
                    pass
        return True
    except Exception as exc:
        log.warning("autostart set fail: %s", exc)
        return False


def get_autostart() -> bool:
    return get_autostart_command() is not None


def get_autostart_command():
    """The stored Run command, or None if autostart is not registered."""
    if not sys.platform.startswith("win"):
        return None
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, RUN_VALUE)
            return str(value)
    except Exception:
        return None


def autostart_command_ok(command) -> bool:
    """True when the stored command points at a file that still exists
    (an old install folder would silently never launch)."""
    if not command:
        return False
    import re
    from pathlib import Path

    match = re.match(r'\s*"([^"]+)"', command) or re.match(r"\s*(\S+)", command)
    if not match:
        return False
    return Path(match.group(1)).is_file()


def repair_autostart(enabled: bool) -> bool:
    """Verify the Run entry against reality and fix it.

    enabled=True: entry must exist and point at the current exe;
    a stale path (moved/reinstalled app) is rewritten.
    enabled=False: any leftover entry is removed.
    Returns True when the registry now matches `enabled`.
    """
    if not sys.platform.startswith("win"):
        return False
    command = get_autostart_command()
    if enabled:
        if command == launch_command() and autostart_command_ok(command):
            return True
        if command:
            log.info("autostart path stale, repairing")
        return set_autostart(True)
    if command is None:
        return True
    return set_autostart(False)


class Paster:
    """Put text at the cursor of the active app. Main thread only."""

    MODIFIERS = ("ctrl", "windows", "shift", "alt")

    def __init__(self, clipboard, timer_factory):
        self.clipboard = clipboard
        self._timer_factory = timer_factory

    def _wait_modifiers_released(self, timeout: float = 1.5) -> None:
        """The stop tap may still hold Ctrl+Win; Ctrl+V then would open
        clipboard history (Ctrl+Win+V) instead of pasting. Wait for the
        user's fingers to lift, bounded so paste never hangs."""
        try:
            import time

            import keyboard

            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                if not any(keyboard.is_pressed(key)
                           for key in self.MODIFIERS):
                    return
                time.sleep(0.02)
            log.warning("paste: modifier key still held after %.1fs", timeout)
        except Exception as exc:
            log.warning("paste modifier wait skipped: %s", exc)

    def _snapshot_clipboard(self):
        """Copy the full clipboard (image/files too), not just text.
        Returns (mime_data_or_None, had_content)."""
        try:
            from PySide6.QtCore import QMimeData

            source = self.clipboard.mimeData()
            if source is None or not source.formats():
                return None, False
            snapshot = QMimeData()
            for fmt in source.formats():
                snapshot.setData(fmt, source.data(fmt))
            return snapshot, True
        except Exception as exc:
            log.warning("clipboard snapshot fail, image may not restore: %s",
                        exc)
            return None, True

    def deliver(self, text: str, mode: str) -> str:
        """Returns how it was delivered: paste / type / clipboard."""
        if mode == "clipboard":
            self.clipboard.setText(text)
            return "clipboard"
        self._wait_modifiers_released()
        if mode == "type":
            self._type(text)
            return "type"
        # paste: clipboard + Ctrl+V, then restore previous clipboard
        snapshot, had_content = self._snapshot_clipboard()
        previous_text = self.clipboard.text()
        try:
            self.clipboard.setText(text)
            import time

            import keyboard

            time.sleep(0.05)
            keyboard.send("ctrl+v")
        except Exception as exc:
            log.warning("paste fail (%s), typing instead", exc)
            self._type(text)
            return "type"
        if had_content and previous_text != text:
            def restore():
                try:
                    if snapshot is not None:
                        self.clipboard.setMimeData(snapshot)
                    elif previous_text:
                        self.clipboard.setText(previous_text)
                    else:
                        log.warning("clipboard image could not be preserved")
                except Exception:
                    log.exception("clipboard restore fail")

            timer = self._timer_factory()
            timer.setSingleShot(True)
            timer.timeout.connect(restore)
            timer.start(450)
        return "paste"

    @staticmethod
    def _type(text: str) -> None:
        import keyboard

        keyboard.write(text, delay=0.005)


def make_tray_icon(size: int = 64, recording: bool = False):
    """JK Voice logo icon from bundled assets, drawn fallback if missing."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap

    from .assets import asset_path

    icon = QIcon()
    for name in ("jk-voice-16.png", "jk-voice-24.png", "jk-voice-32.png",
                 "jk-voice-48.png", "jk-voice-64.png", "jk-voice-128.png",
                 "jk-voice-256.png"):
        path = asset_path(name)
        if path.is_file():
            icon.addFile(str(path))
    if not icon.isNull() and not recording:
        return icon
    if recording:
        # Backup capture indicator: red dot badge on the tray icon.
        base = icon.pixmap(size, size) if not icon.isNull() else None
        if base is not None and not base.isNull():
            painter = QPainter(base)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#EF4444"))
            r = max(10, size // 3)
            painter.drawEllipse(size - r - 2, 2, r, r)
            painter.setBrush(QColor("#FFFFFF"))
            painter.drawEllipse(size - r + 3, 7, r - 10, r - 10)
            painter.end()
            return QIcon(base)
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#161311"))
    painter.drawRoundedRect(2, 2, size - 4, size - 4, size // 4, size // 4)
    painter.setPen(QColor("#FFF7ED"))
    font = QFont("Segoe UI", int(size * 0.34))
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignCenter, "JK")
    painter.end()
    return QIcon(pixmap)


def play_beep(kind: str = "start") -> None:
    """Soft start/stop beep on Windows, no-op elsewhere. Never blocks."""
    import sys
    import threading

    if not sys.platform.startswith("win"):
        return
    freq, dur = (880, 90) if kind == "start" else (620, 90)

    def _beep():
        try:
            import winsound

            winsound.Beep(freq, dur)
        except Exception:
            pass

    threading.Thread(target=_beep, daemon=True).start()

"""Headless UI smoke test + JK Voice screenshots. QT_QPA_PLATFORM=offscreen."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("JK_VOICE_HOME", tempfile.mkdtemp(prefix="jk-voice-ui-"))

from PySide6.QtWidgets import QApplication

from app.config import Store
from app.overlay import Pill
from app.settings_window import PAGES, SettingsWindow
from app.welcome import WelcomeWindow


def main():
    app = QApplication(sys.argv)
    out = Path(__file__).resolve().parent.parent / "screenshots"
    out.mkdir(exist_ok=True)

    store = Store()
    store.add_history("আমি আজকে meeting-এ client-এর সাথে project report "
                      "নিয়ে কথা বলব।", "bn")
    store.add_history("Please upload the video today and share the "
                      "Facebook page link with the client.", "en")
    store.add_history("video-টা YouTube-এ upload করে Facebook page-এ "
                      "share করব।", "bn")

    window = SettingsWindow(store)
    window.resize(880, 700)
    window.show()
    for index, page in enumerate(PAGES):
        window.show_page(index)
        app.processEvents()
        name = f"jk-settings-{page.lower()}.png"
        window.grab().save(str(out / name))
        print(name, (out / name).stat().st_size)
    window.grab().save(str(out / "jk-settings.png"))

    welcome = WelcomeWindow(store.settings)
    welcome.set_status("Voice model ready. Hotkey press kore bolo.")
    welcome.show()
    app.processEvents()
    welcome.grab().save(str(out / "jk-welcome.png"))
    print("jk-welcome.png", (out / "jk-welcome.png").stat().st_size)

    pill = Pill()
    pill.show_recording("bn")
    import time as _time

    pill._record_started = _time.monotonic() - 7
    pill._tick()
    for level in (0.2, 0.5, 0.9, 0.4, 0.7, 0.3, 0.85, 0.5, 0.65, 0.35):
        pill.push_level(level)
    pill.set_partial("আমি আজকে meeting-এ client-এর সাথে")
    pill.setWindowOpacity(1.0)
    app.processEvents()
    pill.grab().save(str(out / "jk-pill-recording.png"))
    print("jk-pill-recording.png",
          (out / "jk-pill-recording.png").stat().st_size,
          pill.width(), "x", pill.height())

    pill.show_processing("bn")
    pill.setWindowOpacity(1.0)
    app.processEvents()
    pill.grab().save(str(out / "jk-pill-processing.png"))
    print("jk-pill-processing.png",
          (out / "jk-pill-processing.png").stat().st_size)

    pill.show_done("আমি আজকে meeting-এ client-এর সাথে project report "
                   "নিয়ে কথা বলব।", "bn")
    pill.setWindowOpacity(1.0)
    app.processEvents()
    pill.grab().save(str(out / "jk-pill-done.png"))
    print("jk-pill-done.png", (out / "jk-pill-done.png").stat().st_size)
    pill.show_warning("bn")
    pill.setWindowOpacity(1.0)
    app.processEvents()
    pill.grab().save(str(out / "jk-pill-warning.png"))
    print("jk-pill-warning.png", (out / "jk-pill-warning.png").stat().st_size)

    pill.show_capture_error("bn")
    pill.setWindowOpacity(1.0)
    app.processEvents()
    pill.grab().save(str(out / "jk-pill-error.png"))
    print("jk-pill-error.png", (out / "jk-pill-error.png").stat().st_size)
    print("UI SMOKE OK")


if __name__ == "__main__":
    main()

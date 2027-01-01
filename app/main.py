"""JK Voice controller: tray app, hotkey, recording, paste."""
from __future__ import annotations

import logging
import os
import sys
import threading
import time
from logging.handlers import RotatingFileHandler

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import APP_NAME, __version__
from .audio import MicError, MicRecorder, normalize_audio, trim_silence
from .capture_health import CaptureHealth
from .cleanup import clean_text
from .codeswitch import apply_dictionary, dual_model_replace, parse_user_pairs
from .config import Store, app_data_dir
from .engine import Engine, EngineError, events_to_text
from .hotkeys import GlobalHotkeys, TapHoldMachine, format_hotkey
from .overlay import Pill
from .corrections import DOMAIN_CONTEXT_TERMS
from .platform_utils import (Paster, get_autostart, make_tray_icon,
                             play_beep, set_autostart)
from .settings_window import SettingsWindow
from .welcome import WelcomeWindow

log = logging.getLogger(__name__)


def setup_logging() -> None:
    path = app_data_dir() / "jk-voice.log"
    handler = RotatingFileHandler(path, maxBytes=512_000, backupCount=2,
                                  encoding="utf-8")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[handler, logging.StreamHandler()],
    )


class Bridge(QObject):
    """Thread-safe signals into the Qt main thread."""

    hotkey_press = Signal()
    hotkey_release = Signal()
    language_press = Signal()
    partial = Signal(str)
    level = Signal(float)
    session_done = Signal(dict)
    session_error = Signal(str)
    model_ready = Signal(str, object)
    capture_state = Signal(str)


class Session(threading.Thread):
    """One dictation: mic chunks -> TinyASR stream -> final text."""

    def __init__(self, app: "JKVoiceApp", language: str):
        super().__init__(daemon=True, name="dictation-session")
        self.app = app
        self.language = language
        self.started_at = time.monotonic()
        self.health = CaptureHealth(self.started_at)
        self._health_state = "ok"
        self.recorder = MicRecorder(
            device_name=app.store.settings.mic_device,
            on_level=lambda lv: app.bridge.level.emit(lv),
            on_frame=self._on_frame,
        )

    def _on_frame(self, rms: float):
        now = time.monotonic()
        self.health.frame(now, rms)
        state = self.health.state(now)
        if state != self._health_state:
            self._health_state = state
            self.app.bridge.capture_state.emit(state)

    def stop(self) -> None:
        self.recorder.stop()

    def run(self) -> None:
        app = self.app
        settings = app.store.settings
        context = ", ".join(
            [w.split("=")[-1].strip() for w in settings.dictionary]
            + DOMAIN_CONTEXT_TERMS) or None
        try:
            self.recorder.start()
        except MicError as exc:
            self.health.stream_error()
            app.bridge.capture_state.emit("error")
            app.bridge.session_error.emit(str(exc))
            return
        audio_chunks = []
        committed: list = []
        display = ""
        try:
            stream = app.engine.open_stream(
                self.language, context=context, beam=settings.beam)
            while True:
                chunk = self.recorder.chunks.get()
                if chunk is None:
                    break
                audio_chunks.append(chunk)
                committed, display = events_to_text(committed, stream.push(chunk))
                if display:
                    app.bridge.partial.emit(display)
            committed, display = events_to_text(committed, stream.finish())
        except Exception as exc:
            log.exception("session fail")
            app.bridge.session_error.emit(f"Dictation fail: {exc}")
            return

        import numpy as np

        audio = (np.concatenate(audio_chunks) if audio_chunks
                 else np.zeros(0, dtype="float32"))
        # Final pass quality: trim silence, normalize quiet voice,
        # wider beam than streaming (latency measured in tests).
        audio = normalize_audio(trim_silence(audio))
        final_beam = max(settings.beam, 8)
        duration = len(audio) / 16000.0
        raw_text = display.strip()
        if not raw_text and duration > 0.4:
            try:
                raw_text = app.engine.transcribe_buffer(
                    audio, self.language, context=context, beam=final_beam)
            except Exception as exc:
                log.warning("fallback transcribe fail: %s", exc)

        text = raw_text
        dual_replacements = []
        dual_seconds = 0.0
        if (self.language == "bn" and settings.code_switch and text):
            pairs = parse_user_pairs(settings.dictionary)
            if settings.dual_model and committed and duration > 0.4:
                t0 = time.monotonic()
                try:
                    en_result = app.engine.transcribe_words(
                        audio, "en", context=context, beam=final_beam)
                    text, dual_replacements = dual_model_replace(
                        committed, list(en_result.words), pairs)
                except Exception as exc:
                    log.warning("dual model pass fail, dictionary only: %s", exc)
                dual_seconds = time.monotonic() - t0
            text = apply_dictionary(text, pairs)

        word_timings = [(getattr(w, "text", ""), getattr(w, "start", 0.0),
                         getattr(w, "end", 0.0)) for w in committed]
        text = clean_text(
            text,
            language=self.language,
            punctuation=settings.punctuation,
            remove_fillers=settings.remove_fillers,
            dictionary=settings.dictionary,
            words=word_timings or None,
        )
        app.bridge.session_done.emit({
            "text": text,
            "raw": raw_text,
            "language": self.language,
            "duration": duration,
            "dual_replacements": dual_replacements,
            "dual_seconds": dual_seconds,
            "total_seconds": time.monotonic() - self.started_at,
        })


class JKVoiceApp(QObject):
    def __init__(self, qt_app: QApplication):
        super().__init__()
        self.qt = qt_app
        self.store = Store()
        self.engine = Engine(threads=4)
        self.bridge = Bridge()
        self.pill = Pill()
        self.window = SettingsWindow(self.store)
        self.paster = Paster(qt_app.clipboard(), lambda: QTimer(self))
        self.machine = TapHoldMachine(self.store.settings.mode)
        self.session: Session | None = None
        self.processing = False
        self._capture_failed = False
        self._health_timer = QTimer(self)
        self._health_timer.setInterval(200)
        self._health_timer.timeout.connect(self._check_capture_health)

        self.bridge.hotkey_press.connect(self._on_hotkey_press)
        self.bridge.hotkey_release.connect(self._on_hotkey_release)
        self.bridge.language_press.connect(self.toggle_language)
        self.bridge.partial.connect(self.pill.set_partial)
        self.bridge.level.connect(self.pill.push_level)
        self.bridge.session_done.connect(self._on_session_done)
        self.bridge.session_error.connect(self._on_session_error)
        self.bridge.model_ready.connect(self._on_model_ready)
        self.bridge.capture_state.connect(self._on_capture_state)
        self.window.settings_saved.connect(self._apply_settings)
        self.window.copy_requested.connect(
            lambda text: qt_app.clipboard().setText(text))

        self.hotkeys = GlobalHotkeys(
            on_dictate_press=lambda: self.bridge.hotkey_press.emit(),
            on_dictate_release=lambda: self.bridge.hotkey_release.emit(),
            on_language=lambda: self.bridge.language_press.emit(),
        )
        self._build_tray()
        self._register_hotkeys(show_error=True)
        self._sync_autostart_from_os()
        self._preload(self.store.settings.language)
        # Second language preloads in background so switching is instant.
        other = "en" if self.store.settings.language == "bn" else "bn"
        QTimer.singleShot(4000, lambda: self._preload(other, quiet=True))
        self.welcome = None
        if not self.store.settings.welcomed:
            QTimer.singleShot(600, self._show_welcome)

    # -- first-run welcome ----------------------------------------------------
    def _show_welcome(self):
        self.welcome = WelcomeWindow(self.store.settings)
        self.welcome.finished.connect(self._welcome_done)
        if self.engine.is_loaded(self.store.settings.language):
            self.welcome.set_status("Voice model ready. Hotkey press kore bolo.")
        else:
            self.welcome.set_status(
                "Voice model load hocche (prothombar download hobe, "
                "pray 70 MB). Totokkhon hotkey diye bola shuru korte paro, "
                "audio joma hobe.")
        self.welcome.show()
        self.welcome.raise_()
        self.welcome.activateWindow()

    def _welcome_done(self):
        if not self.store.settings.welcomed:
            self.store.settings.welcomed = True
            self.store.save_settings()

    # -- tray ---------------------------------------------------------------
    def _build_tray(self):
        self.tray = QSystemTrayIcon(make_tray_icon(), self)
        self.tray.setToolTip(f"{APP_NAME} - {format_hotkey(self.store.settings.hotkey)}")
        menu = QMenu()

        self.toggle_action = QAction("Dictation start / stop", menu)
        self.toggle_action.triggered.connect(self.toggle_dictation)
        menu.addAction(self.toggle_action)
        menu.addSeparator()

        lang_group = QActionGroup(menu)
        self.bn_action = QAction("বাংলা", menu, checkable=True)
        self.en_action = QAction("English", menu, checkable=True)
        for action, lang in ((self.bn_action, "bn"), (self.en_action, "en")):
            lang_group.addAction(action)
            action.triggered.connect(lambda _=False, l=lang: self.set_language(l))
            menu.addAction(action)
        menu.addSeparator()

        settings_action = QAction("Settings / History", menu)
        settings_action.triggered.connect(self.show_window)
        menu.addAction(settings_action)

        self.autostart_action = QAction("Windows start-e auto chalu", menu,
                                        checkable=True)
        self.autostart_action.triggered.connect(self._toggle_autostart)
        menu.addAction(self.autostart_action)
        menu.addSeparator()

        quit_action = QAction("Quit", menu)
        quit_action.triggered.connect(self.quit)
        menu.addAction(quit_action)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: self.show_window()
            if reason == QSystemTrayIcon.DoubleClick else None)
        self.tray.show()
        self._sync_tray()

    def _sync_tray(self):
        lang = self.store.settings.language
        self.bn_action.setChecked(lang == "bn")
        self.en_action.setChecked(lang == "en")
        self.autostart_action.setChecked(self.store.settings.autostart)
        self.tray.setToolTip(
            f"{APP_NAME} ({'বাংলা' if lang == 'bn' else 'EN'}) - "
            f"{format_hotkey(self.store.settings.hotkey)}")

    def show_window(self):
        self.window.load_from_settings()
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    # -- settings -------------------------------------------------------------
    def _register_hotkeys(self, show_error=False) -> bool:
        s = self.store.settings
        try:
            self.hotkeys.configure(s.hotkey, s.language_hotkey)
            return True
        except Exception as exc:
            log.exception("hotkey register fail")
            if show_error:
                self.pill.show_error(f"Hotkey kaj korche na: {exc}")
            return False

    def _apply_settings(self):
        s = self.store.settings
        self.machine = TapHoldMachine(s.mode)
        if self.session is not None:
            self.machine.recording = True
            self.machine._latched = True
        ok = self._register_hotkeys(show_error=True)
        set_autostart(s.autostart)
        self._sync_tray()
        self._preload(s.language)
        if ok:
            self.pill.show_info(
                f"Settings save holo. Hotkey: {format_hotkey(s.hotkey)}",
                s.language)

    def _sync_autostart_from_os(self):
        if sys.platform.startswith("win"):
            actual = get_autostart()
            if actual != self.store.settings.autostart:
                self.store.settings.autostart = actual
                self.store.save_settings()
            self._sync_tray()

    def _toggle_autostart(self, checked: bool):
        self.store.settings.autostart = bool(checked)
        self.store.save_settings()
        set_autostart(bool(checked))
        self._sync_tray()

    # -- language -------------------------------------------------------------
    def _preload(self, language: str, quiet: bool = False):
        if self.engine.is_loaded(language):
            return
        if not quiet:
            self.pill.show_info(
                "Model load hocche (prothombar download hobe)..."
                if language == "bn" else "Loading model (first run downloads)...",
                language)
        self.engine.load_async(
            language,
            on_done=lambda lang, err: self.bridge.model_ready.emit(lang, err),
        )

    def _on_model_ready(self, language: str, error):
        if error:
            self.pill.show_error(f"Model load fail: {error}")
            return
        if self.welcome is not None and self.welcome.isVisible():
            self.welcome.set_status(
                "Voice model ready. Hotkey press kore bolo.")
        if self.session is not None and language == self.session.language:
            self.pill.back_to_recording(language)
        elif language == self.store.settings.language and self.session is None:
            self.pill.show_info(
                f"Ready. {format_hotkey(self.store.settings.hotkey)} "
                f"press kore bolo ({'বাংলা' if language == 'bn' else 'EN'})",
                language)

    def set_language(self, language: str):
        if language not in ("bn", "en"):
            return
        self.store.settings.language = language
        self.store.save_settings()
        self._sync_tray()
        self._preload(language)
        self.pill.show_info(
            "বাংলা mode" if language == "bn" else "English mode", language)

    def toggle_language(self):
        self.set_language("en" if self.store.settings.language == "bn" else "bn")

    # -- dictation ------------------------------------------------------------
    def _on_capture_state(self, state: str):
        if self.session is None:
            return
        language = self.session.language
        log.info("capture health %s", state)
        if state == "error":
            self._capture_failed = True
            self.pill.show_capture_error(language)
        elif state == "warning":
            self.pill.show_warning(language)
        elif state == "ok" and not self._capture_failed:
            self.pill.back_to_recording(language)

    def _check_capture_health(self):
        if self.session is None:
            self._health_timer.stop()
            return
        state = self.session.health.state(time.monotonic())
        if state != self.session._health_state:
            self.session._health_state = state
            self._on_capture_state(state)

    def _on_hotkey_press(self):
        action = self.machine.press()
        log.info("hotkey press action=%s", action)
        if action == "start":
            self.start_dictation()
        elif action == "stop":
            self.stop_dictation()

    def _on_hotkey_release(self):
        action = self.machine.release()
        log.info("hotkey release action=%s", action)
        if action == "stop":
            self.stop_dictation()

    def toggle_dictation(self):
        if self.session is not None:
            self.machine.force_stop()
            self.stop_dictation()
        elif not self.processing:
            self.machine.force_stop()
            self.machine.recording = True
            self.machine._latched = True
            self.start_dictation()

    def _set_tray_recording(self, recording: bool):
        self.tray.setIcon(make_tray_icon(recording=recording))
        if recording:
            self.tray.setToolTip("JK Voice recording - voice capture hocche")
        else:
            self._sync_tray()

    def start_dictation(self):
        if self.session is not None or self.processing:
            return
        language = self.store.settings.language
        self._capture_failed = False
        self.session = Session(self, language)
        if not self.engine.is_loaded(language):
            self.pill.show_loading(language)
            self._preload(language, quiet=True)
        else:
            self.pill.show_recording(language)
        self._health_timer.start()
        self._set_tray_recording(True)
        if self.store.settings.beep:
            play_beep("start")
        self.session.start()
        log.info("dictation start lang=%s", language)

    def stop_dictation(self):
        if self.session is None:
            return
        self._health_timer.stop()
        self.processing = True
        self._set_tray_recording(False)
        if self.store.settings.beep:
            play_beep("stop")
        if self._capture_failed or self.session.health.frames == 0:
            self._capture_failed = True
            self.pill.show_capture_error(self.session.language)
            self.pill.schedule_hide(3000, force=True)
        else:
            self.pill.show_processing(self.session.language)
        self.session.stop()
        log.info("dictation stop, processing")

    def _on_session_done(self, result: dict):
        self.session = None
        self.processing = False
        self._health_timer.stop()
        self.machine.force_stop()
        if self._capture_failed:
            self._capture_failed = False
            log.info("capture failed, no paste attempt")
            self.pill.schedule_hide(3000, force=True)
            return
        text = result["text"]
        log.info("done lang=%s dur=%.1fs total=%.1fs dual=%.2fs text=%r raw=%r",
                 result["language"], result["duration"],
                 result["total_seconds"], result["dual_seconds"],
                 text, result["raw"])
        if not text:
            self.pill.show_error("Kichu shona jay nai. Abar try koro.")
            return
        try:
            how = self.paster.deliver(text, self.store.settings.paste_mode)
        except Exception as exc:
            log.exception("deliver fail")
            self.pill.show_error(f"Paste fail: {exc}. Text history-te ache.")
            how = "failed"
        self.store.add_history(text, result["language"])
        self.window.refresh_history()
        if how == "clipboard":
            self.pill.show_done(f"Copy holo: {text}", result["language"])
        elif how != "failed":
            self.pill.show_done(text, result["language"])

    def _on_session_error(self, message: str):
        self._set_tray_recording(False)
        self.session = None
        self.processing = False
        self._health_timer.stop()
        self.machine.force_stop()
        log.error("session error: %s", message)
        self.pill.show_error(message)

    def quit(self):
        self.hotkeys.stop()
        if self.session is not None:
            self.session.stop()
        self.engine.close()
        self.tray.hide()
        self.qt.quit()


def main(argv: list | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--version" in argv or "-V" in argv:
        print(f"{APP_NAME} {__version__}")
        return 0
    if "--selftest" in argv:
        from .selftest import run_selftest

        return run_selftest()
    if "--help" in argv or "-h" in argv:
        print(f"{APP_NAME} {__version__} - Bangla + English dictation, 100% local")
        print("Usage: JKVoice.exe [--version] [--selftest]")
        print("Dictation: Ctrl+Windows press kore bolo, abar press korle paste.")
        return 0
    try:
        import certifi

        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    except Exception:
        pass
    setup_logging()
    log.info("%s %s start, python %s", APP_NAME, __version__, sys.version)

    qt_app = QApplication(sys.argv)
    qt_app.setApplicationName(APP_NAME)
    qt_app.setOrganizationName("JK Voice")
    qt_app.setWindowIcon(make_tray_icon())
    qt_app.setQuitOnLastWindowClosed(False)

    # Single instance: second launch just pings the first and exits.
    socket = QLocalSocket()
    socket.connectToServer("JKVoiceSingleInstance")
    if socket.waitForConnected(300):
        log.info("already running, exiting second instance")
        return 0
    server = QLocalServer()
    QLocalServer.removeServer("JKVoiceSingleInstance")
    server.listen("JKVoiceSingleInstance")

    app = JKVoiceApp(qt_app)
    server.newConnection.connect(app.show_window)
    if not app.store.settings.start_minimized:
        app.show_window()
    return qt_app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

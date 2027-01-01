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
                             play_beep, repair_autostart)
from .update_check import fetch_latest, is_newer, should_check
from .settings_window import SettingsWindow
from .welcome import WelcomeWindow

log = logging.getLogger(__name__)


def setup_logging() -> None:
    """File log when possible; a locked/unwritable log folder must
    never stop the app from starting."""
    handlers = [logging.StreamHandler()]
    try:
        path = app_data_dir() / "jk-voice.log"
        handlers.insert(0, RotatingFileHandler(
            path, maxBytes=512_000, backupCount=2, encoding="utf-8"))
    except Exception:
        pass
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=handlers,
    )


_TICK = object()  # queue timeout sentinel (chunks are ndarrays)
MAX_RECORD_SECONDS = 600        # 10 minute auto-stop
PROCESSING_WATCHDOG_MS = 300_000  # wedged session reset after 5 min


class Bridge(QObject):
    """Thread-safe signals into the Qt main thread."""

    hotkey_press = Signal()
    hotkey_release = Signal()
    language_press = Signal()
    partial = Signal(str)
    level = Signal(float)
    session_done = Signal(dict)
    session_error = Signal(dict)
    model_ready = Signal(str, object)
    capture_state = Signal(str)
    update_available = Signal(str, str)


class Session(threading.Thread):
    """One dictation: mic chunks -> TinyASR stream -> final text.

    The whole run is wrapped: the mic is always stopped (finally),
    and exactly one of session_done / session_error is always
    emitted, even if cleanup or the final pass throws after
    streaming. A wedged processing flag is impossible from here;
    the app watchdog covers a thread that never returns at all.
    """

    def __init__(self, app: "JKVoiceApp", language: str, session_id: int):
        super().__init__(daemon=True, name="dictation-session")
        self.app = app
        self.language = language
        self.session_id = session_id
        self.started_at = time.monotonic()
        self.health = CaptureHealth(self.started_at)
        self._health_state = "ok"
        self._emitted = False
        self.recorder = MicRecorder(
            device_name=app.store.settings.mic_device,
            on_level=lambda lv: app.bridge.level.emit(lv),
            on_frame=self._on_frame,
            on_error=self._on_callback_error,
        )

    def _on_frame(self, rms: float):
        now = time.monotonic()
        self.health.frame(now, rms)
        state = self.health.state(now)
        if state != self._health_state:
            self._health_state = state
            self.app.bridge.capture_state.emit(state)

    def _on_callback_error(self, exc: Exception):
        self.health.callback_error()
        self._health_state = "error"
        self.app.bridge.capture_state.emit("error")

    def stop(self) -> None:
        self.recorder.stop()

    def _emit_error(self, message: str) -> None:
        if not self._emitted:
            self._emitted = True
            self.app.bridge.session_error.emit(
                {"message": message, "id": self.session_id})

    def _emit_done(self, result: dict) -> None:
        if not self._emitted:
            self._emitted = True
            result["id"] = self.session_id
            self.app.bridge.session_done.emit(result)

    def run(self) -> None:
        try:
            self._run()
        except MicError as exc:
            self.health.stream_error()
            self.app.bridge.capture_state.emit("error")
            self._emit_error(str(exc))
        except Exception as exc:
            log.exception("session fail")
            self._emit_error(f"Dictation fail: {exc}")
        finally:
            # Mic closes on every path: success, engine error, crash.
            self.recorder.stop()
            if not self._emitted:
                self._emit_error("Dictation fail: unknown error")

    def _run(self) -> None:
        app = self.app
        settings = app.store.settings
        context = ", ".join(
            [w.split("=")[-1].strip() for w in settings.dictionary]
            + DOMAIN_CONTEXT_TERMS) or None
        self.recorder.start()  # MicError handled in run()
        audio_chunks = []
        committed: list = []
        display = ""
        stream = app.engine.open_stream(
            self.language, context=context, beam=settings.beam)
        while True:
            try:
                chunk = self.recorder.chunks.get(timeout=0.5)
            except Exception:
                chunk = _TICK
            if chunk is None:
                break
            if chunk is _TICK:
                if time.monotonic() - self.started_at >= MAX_RECORD_SECONDS:
                    log.info("max duration reached, auto stop")
                    self.recorder.stop()
                continue
            audio_chunks.append(chunk)
            committed, display = events_to_text(committed, stream.push(chunk))
            if display:
                app.bridge.partial.emit(display)
        committed, display = events_to_text(committed, stream.finish())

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
        self._emit_done({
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
        self._session_seq = 0
        self._watchdog = QTimer(self)
        self._watchdog.setSingleShot(True)
        self._watchdog.timeout.connect(self._on_watchdog)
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
        self.bridge.update_available.connect(self._on_update_available)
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
        QTimer.singleShot(8000, self._maybe_check_update)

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
        repair_autostart(s.autostart)
        self._sync_tray()
        self._preload(s.language)
        if ok:
            self.pill.show_info(
                f"Settings save holo. Hotkey: {format_hotkey(s.hotkey)}",
                s.language)

    def _sync_autostart_from_os(self):
        if not sys.platform.startswith("win"):
            return
        actual = get_autostart()
        wanted = self.store.settings.autostart
        if actual and not wanted:
            # Registered outside the app (installer task): adopt it.
            self.store.settings.autostart = True
            self.store.save_settings()
            wanted = True
        # Verify + repair: stale path rewritten, missing entry restored.
        repair_autostart(wanted)
        self._sync_tray()

    def _toggle_autostart(self, checked: bool):
        self.store.settings.autostart = bool(checked)
        self.store.save_settings()
        repair_autostart(bool(checked))
        self._sync_tray()

    # -- language -------------------------------------------------------------
    def _preload(self, language: str, quiet: bool = False):
        if self.engine.is_loaded(language):
            return
        if not quiet and self.session is None:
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
            # Only the loading state clears. A warning / capture error
            # pill stays until real voice or stop decides otherwise.
            if self.pill.state == "loading" and not self._capture_failed:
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
        self._preload(language, quiet=self.session is not None)
        # Mid-recording this only swaps the badge; the recording
        # indicator and partial text stay untouched.
        self.pill.show_language(language)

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
            if not self.processing:
                # Mic dead (no frames / stall / callback error): end
                # the session now instead of recording silence until
                # the user notices. Error pill stays up 3s.
                QTimer.singleShot(0, self._auto_stop_capture_error)
        elif state == "warning":
            self.pill.show_warning(language)
        elif state == "ok" and not self._capture_failed:
            self.pill.back_to_recording(language)

    def _auto_stop_capture_error(self):
        if self.session is not None and not self.processing:
            self.machine.force_stop()
            self.stop_dictation()

    def _check_capture_health(self):
        if self.session is None:
            self._health_timer.stop()
            return
        if (not self.processing
                and time.monotonic() - self.session.started_at
                >= MAX_RECORD_SECONDS):
            log.info("10 minute limit, auto stop dictation")
            self.machine.force_stop()
            self.stop_dictation()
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
        self._session_seq += 1
        self.session = Session(self, language, self._session_seq)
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
        self._watchdog.start(PROCESSING_WATCHDOG_MS)
        log.info("dictation stop, processing")

    def _on_session_done(self, result: dict):
        if result.get("id") != self._session_seq:
            log.info("stale session done ignored")
            return
        self._watchdog.stop()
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
        # Length only: dictated text never goes into the log file.
        log.info("done lang=%s dur=%.1fs total=%.1fs dual=%.2fs chars=%d",
                 result["language"], result["duration"],
                 result["total_seconds"], result["dual_seconds"], len(text))
        if not text:
            self.pill.show_error("Kichu shona jay nai. Abar try koro.",
                                 force=True)
            return
        try:
            how = self.paster.deliver(text, self.store.settings.paste_mode)
        except Exception as exc:
            log.exception("deliver fail")
            self.pill.show_error(f"Paste fail: {exc}. Text history-te ache.",
                                 force=True)
            how = "failed"
        self.store.add_history(text, result["language"])
        self.window.refresh_history()
        if how == "clipboard":
            self.pill.show_done(f"Copy holo: {text}", result["language"])
        elif how != "failed":
            self.pill.show_done(text, result["language"])

    def _on_session_error(self, payload: dict):
        if payload.get("id") != self._session_seq:
            log.info("stale session error ignored")
            return
        self._watchdog.stop()
        self._set_tray_recording(False)
        self.session = None
        self.processing = False
        self._health_timer.stop()
        self.machine.force_stop()
        message = payload.get("message", "Dictation fail")
        log.error("session error: %s", message)
        self.pill.show_error(message, force=True)

    def _on_watchdog(self):
        """Processing thread never returned: reset so the next hotkey
        press works. The stale thread result is ignored by id."""
        if not self.processing:
            return
        log.error("processing watchdog fired, resetting session state")
        self._session_seq += 1  # invalidate the wedged session
        if self.session is not None:
            self.session.stop()
        self.session = None
        self.processing = False
        self._health_timer.stop()
        self.machine.force_stop()
        self._set_tray_recording(False)
        self.pill.show_error(
            "Dictation atke geche, reset holo. Abar try koro.", force=True)

    # -- update check (opt-in setting, notify only) -------------------------
    def _maybe_check_update(self):
        settings = self.store.settings
        if not settings.update_check:
            return
        if not should_check(settings.last_update_check):
            return
        from datetime import date

        settings.last_update_check = date.today().isoformat()
        self.store.save_settings()

        def run():
            found = fetch_latest()  # silent on offline/failure
            if found and is_newer(found[0], __version__):
                self.bridge.update_available.emit(found[0], found[1])

        threading.Thread(target=run, daemon=True,
                         name="update-check").start()

    def _on_update_available(self, version: str, url: str):
        if self.store.settings.update_notified_version == version:
            return
        self.store.settings.update_notified_version = version
        self.store.save_settings()
        log.info("update available: %s", version)
        try:
            self.tray.showMessage(
                APP_NAME,
                f"JK Voice {version} esheche. GitHub Releases theke "
                "download koro.",
                QSystemTrayIcon.Information, 8000)
        except Exception:
            pass
        self.pill.show_info(f"Notun version {version} esheche (GitHub)",
                            self.store.settings.language)

    def quit(self):
        self.hotkeys.stop()
        self._watchdog.stop()
        self._health_timer.stop()
        if self.session is not None:
            session, self.session = self.session, None
            session.stop()
            session.join(timeout=3.0)
            if session.is_alive():
                log.warning("session thread did not finish on quit")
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
    socket.disconnectFromServer()
    server = QLocalServer()
    QLocalServer.removeServer("JKVoiceSingleInstance")
    if not server.listen("JKVoiceSingleInstance"):
        # Stale socket file or a race: clear and retry once. If it
        # still fails, run anyway (dictation matters more than the
        # single-instance guard) but say so in the log.
        log.warning("single-instance listen fail: %s",
                    server.errorString())
        QLocalServer.removeServer("JKVoiceSingleInstance")
        if not server.listen("JKVoiceSingleInstance"):
            log.warning("single-instance guard off: %s",
                        server.errorString())

    app = JKVoiceApp(qt_app)
    server.newConnection.connect(app.show_window)
    if not app.store.settings.start_minimized:
        app.show_window()
    return qt_app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

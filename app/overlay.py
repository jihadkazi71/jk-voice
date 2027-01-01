"""JK Voice floating recording pill. Never steals focus from the active app.

States: recording (orange pulse + waveform + live partial text),
processing (animated dots), done (green check flash), error, info.
Glassy deep-ink pill, JK mark, language badge, fade in/out.
"""
from __future__ import annotations

import logging
import time
from collections import deque

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import (QColor, QCursor, QGuiApplication,
                           QLinearGradient, QPainter, QPen)

log = logging.getLogger(__name__)
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from . import theme
from .assets import logo_pixmap

BAR_COUNT = 24


class Waveform(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.levels = deque([0.06] * BAR_COUNT, maxlen=BAR_COUNT)
        self.setFixedSize(BAR_COUNT * 6, 42)

    def push_level(self, level: float) -> None:
        self.levels.append(max(0.06, min(1.0, level)))
        self.update()

    def reset(self) -> None:
        self.levels = deque([0.06] * BAR_COUNT, maxlen=BAR_COUNT)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        height = self.height()
        for i, level in enumerate(self.levels):
            bar_h = max(4.0, (level ** 0.65) * (height - 4))
            x = i * 6 + 1
            y = (height - bar_h) / 2
            # Burnt orange at the edges, coral where the voice is loud.
            color = QColor(theme.ORANGE_LIGHT if level > 0.45
                           else theme.ORANGE if level > 0.15
                           else "#7C4A32")
            painter.setBrush(color)
            painter.drawRoundedRect(int(x), int(y), 4, int(bar_h), 2, 2)


class Pill(QWidget):
    """States: recording, processing, done, error, info."""

    def __init__(self):
        super().__init__(
            None,
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus,
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        # Click-through: the pill never eats a click meant for the app
        # underneath it.
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.NoFocus)
        self._state = "info"
        self._pulse_on = True
        self._dots = 0
        self._base_text = ""

        self.logo = QLabel()
        pixmap = logo_pixmap(40)
        if not pixmap.isNull():
            self.logo.setPixmap(pixmap)
        self.logo.setStyleSheet("background: transparent;")

        self.dot = QLabel("●")
        self.wave = Waveform()
        self.text = QLabel("")
        self.text.setStyleSheet(
            f"color: {theme.CREAM}; font-size: 15px; font-weight: 600;"
            "background: transparent;")
        self.text.setMaximumWidth(460)
        self.timer_label = QLabel("00:00")
        self.timer_label.setStyleSheet(
            f"color: {theme.ORANGE_LIGHT}; font-size: 14px;"
            "font-weight: 800; background: transparent;")
        self.timer_label.hide()
        self.badge = QLabel("বাংলা")
        self.badge.setObjectName("badge")
        self.badge.setStyleSheet(
            f"background: {theme.ORANGE}; color: white; border-radius: 9px;"
            "padding: 3px 10px; font-size: 11px; font-weight: 800;")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 13, 18, 13)
        layout.setSpacing(12)
        layout.addWidget(self.logo)
        layout.addWidget(self.dot)
        layout.addWidget(self.wave)
        layout.addWidget(self.text)
        layout.addWidget(self.timer_label)
        layout.addWidget(self.badge)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._fade_out)
        self._pulse = QTimer(self)
        self._pulse.setInterval(200)
        self._pulse.timeout.connect(self._tick)
        # Separate fade-in / fade-out animations. v1.0.1 reused one
        # animation and connected finished->hide on fade-out; the next
        # fade-in then fired hide() 160ms after appearing, so the
        # recording indicator vanished. Never share the animation.
        self._fade_in = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_in.setDuration(160)
        self._fade_in.setEasingCurve(QEasingCurve.OutCubic)
        self._fade_out_anim = QPropertyAnimation(
            self, b"windowOpacity", self)
        self._fade_out_anim.setDuration(160)
        self._fade_out_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._fade_out_anim.finished.connect(self._on_fade_out_finished)
        self._hiding = False
        self._record_started = None
        # Info/error notices that arrive mid-recording queue here and
        # show after the recording pill finishes, instead of killing
        # the recording indicator.
        self._pending: deque = deque(maxlen=3)
        self.hide()

    RECORDING_STATES = ("recording", "warning", "capture_error", "loading")

    @property
    def state(self) -> str:
        return self._state

    @property
    def is_recording_state(self) -> bool:
        return self._state in self.RECORDING_STATES

    # -- painting ---------------------------------------------------------
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(1, 2, -2, -2)
        # Soft shadow.
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, 90))
        painter.drawRoundedRect(rect.adjusted(0, 3, 0, 3), 26, 26)
        # Glassy ink body with a warm gradient border.
        body = QLinearGradient(0, 0, 0, self.height())
        body.setColorAt(0, QColor(44, 37, 32, 246))
        body.setColorAt(1, QColor(22, 19, 17, 246))
        painter.setBrush(body)
        border = QLinearGradient(0, 0, self.width(), 0)
        border.setColorAt(0, QColor(theme.ORANGE))
        border.setColorAt(0.5, QColor(theme.BORDER))
        border.setColorAt(1, QColor(theme.ORANGE_LIGHT))
        painter.setPen(QPen(border, 1.4))
        painter.drawRoundedRect(rect, 26, 26)

    def _place(self):
        self.adjustSize()
        screen = QGuiApplication.screenAt(QCursor.pos()) or \
            QGuiApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            x = geo.x() + (geo.width() - self.width()) // 2
            y = geo.y() + geo.height() - self.height() - 28
            self.move(x, y)

    def _show(self):
        self._hide_timer.stop()
        self._hiding = False
        self._fade_out_anim.stop()
        self._place()
        if not self.isVisible():
            self.setWindowOpacity(0.0)
            self.show()
            self._fade_in.stop()
            self._fade_in.setStartValue(0.0)
            self._fade_in.setEndValue(1.0)
            self._fade_in.start()
        else:
            self._fade_in.stop()
            self.setWindowOpacity(1.0)
        self.raise_()
        log.info("pill show state=%s", self._state)

    def _fade_out(self):
        if self._state in self.RECORDING_STATES:
            log.info("pill hide blocked while %s", self._state)
            return
        if self._pending:
            kind, message, language = self._pending.popleft()
            if kind == "error":
                self.show_error(message, force=True)
            else:
                self.show_info(message, language, force=True)
            return
        self._pulse.stop()
        self._hiding = True
        self._fade_in.stop()
        self._fade_out_anim.stop()
        self._fade_out_anim.setStartValue(self.windowOpacity())
        self._fade_out_anim.setEndValue(0.0)
        self._fade_out_anim.start()

    def _on_fade_out_finished(self):
        # Only hide for a fade-out we started, never after a fade-in.
        if self._hiding and self._state not in self.RECORDING_STATES:
            log.info("pill hide state=%s", self._state)
            self.hide()
        self._hiding = False

    def _tick(self):
        self._pulse_on = not self._pulse_on
        if self._record_started is not None and self._state in (
                "recording", "warning", "capture_error", "loading"):
            elapsed = int(time.monotonic() - self._record_started)
            self.timer_label.setText(
                f"{elapsed // 60:02d}:{elapsed % 60:02d}")
        if self._state == "recording":
            color = theme.ORANGE_LIGHT if self._pulse_on else theme.ORANGE_DEEP
            self.dot.setStyleSheet(
                f"color: {color}; font-size: 15px; background: transparent;")
        elif self._state in ("warning", "capture_error", "loading"):
            colors = {"warning": theme.AMBER, "capture_error": theme.RED,
                      "loading": theme.ORANGE_LIGHT}
            glyph = "!" if self._state != "loading" else "●"
            self._set_dot(glyph, colors[self._state] if self._pulse_on
                          else theme.ORANGE_DEEP, 16)
        elif self._state == "processing":
            self.wave.push_level(0.55 if self._pulse_on else 0.22)
            self._dots = (self._dots + 1) % 4
            self.text.setText(self._base_text + "." * self._dots)

    def _set_dot(self, glyph: str, color: str, size: int = 15):
        self.dot.setText(glyph)
        self.dot.setStyleSheet(
            f"color: {color}; font-size: {size}px; font-weight: 800;"
            "background: transparent;")

    # -- public states ------------------------------------------------------
    def set_language(self, language: str):
        self.badge.setText("বাংলা" if language == "bn" else "EN")

    def show_recording(self, language: str):
        self._state = "recording"
        self._record_started = time.monotonic()
        self.timer_label.setText("00:00")
        self.timer_label.show()
        self.set_language(language)
        self._set_dot("●", theme.ORANGE_LIGHT)
        self.wave.reset()
        self.wave.show()
        self._reset_text_style()
        self.text.setText("শুনছি... বলো" if language == "bn"
                          else "Listening... speak")
        self._pulse.start()
        self._show()

    def set_partial(self, text: str):
        if text:
            shown = text if len(text) <= 96 else "…" + text[-95:]
            if shown == self.text.text():
                return
            center_x = self.x() + self.width() // 2
            bottom = self.y() + self.height()
            self.text.setText(shown)
            # Resize around the same center/bottom. Full placement
            # (screen lookup) happens only when the pill is shown,
            # not on every partial transcript update.
            self.adjustSize()
            self.move(center_x - self.width() // 2,
                      bottom - self.height())

    def push_level(self, level: float):
        self.wave.push_level(level)

    def show_loading(self, language: str):
        """Model loading: pill stays visible, never silent/invisible.
        The elapsed timer runs from recording start, loading included."""
        self._state = "loading"
        if self._record_started is None:
            self._record_started = time.monotonic()
        self.timer_label.show()
        self.set_language(language)
        self._set_dot("●", theme.ORANGE_LIGHT, 16)
        self.wave.show()
        self._reset_text_style()
        self.text.setText("Model load hocche, ektu wait koro..."
                          if language == "bn" else "Model loading...")
        self._pulse.start()
        self._show()

    def show_warning(self, language: str):
        """Frames arriving but silence: amber, stays while recording."""
        if self._state == "warning" and self.isVisible():
            return
        self._state = "warning"
        self.timer_label.show()
        self.set_language(language)
        self._set_dot("!", theme.AMBER, 16)
        self.wave.show()
        self.text.setStyleSheet(
            f"color: {theme.AMBER}; font-size: 13px; font-weight: 700;"
            "background: transparent;")
        self.text.setText("Sound pacchi na, mic check koro")
        self._pulse.start()
        self._show()

    def show_capture_error(self, language: str):
        """No mic frames / stream error: red, stays visible while held."""
        if self._state == "capture_error" and self.isVisible():
            return
        self._state = "capture_error"
        self.timer_label.show()
        self.set_language(language)
        self._set_dot("!", theme.RED, 17)
        self.wave.show()
        self.text.setStyleSheet(
            f"color: {theme.RED}; font-size: 13px; font-weight: 700;"
            "background: transparent;")
        self.text.setText("Mic theke sound ashche na. Settings-e mic check koro")
        self._pulse.start()
        self._show()

    def back_to_recording(self, language: str):
        """Warning/error cleared by real voice: normal recording pill."""
        self._state = "recording"
        if self._record_started is None:
            self._record_started = time.monotonic()
        self.timer_label.show()
        self.set_language(language)
        self._set_dot("●", theme.ORANGE_LIGHT)
        self.wave.show()
        self._reset_text_style()
        self.text.setText("শুনছি... বলো" if language == "bn"
                          else "Listening... speak")
        self._pulse.start()
        self._show()

    def schedule_hide(self, delay_ms: int = 3000, force: bool = False):
        if not force and self._state in self.RECORDING_STATES:
            log.info("pill schedule_hide ignored while %s", self._state)
            return
        if force:
            # Recording has ended (capture error path): allow fade-out.
            self._state = "error"
        self._hide_timer.start(delay_ms)

    def show_processing(self, language: str):
        self._state = "processing"
        self.set_language(language)
        self._set_dot("●", theme.ORANGE_LIGHT)
        self.wave.show()
        current = self.text.text()
        if not current or current.startswith(("শুনছি", "Listening")):
            self._base_text = ("লেখা তৈরি হচ্ছে" if language == "bn"
                               else "Transcribing")
            self.text.setText(self._base_text + "...")
        else:
            self._base_text = current.rstrip(".")
        self._dots = 3
        self._pulse.start()
        self._show()

    def show_done(self, text: str, language: str):
        self._state = "done"
        self._record_started = None
        self.timer_label.hide()
        self._pulse.stop()
        self.set_language(language)
        self._set_dot("✓", theme.GREEN, 17)
        self.wave.hide()
        self._reset_text_style()
        shown = text if len(text) <= 96 else text[:95] + "…"
        self.text.setText(shown)
        self._show()
        self._hide_timer.start(1900)

    def show_error(self, message: str, force: bool = False):
        if self.is_recording_state and not force:
            # Never kill the recording indicator for a side notice.
            self._pending.append(("error", message, "bn"))
            log.info("pill error queued while %s", self._state)
            return
        self._state = "error"
        self._record_started = None
        self.timer_label.hide()
        self._pulse.stop()
        self._set_dot("!", theme.RED, 17)
        self.wave.hide()
        self.text.setStyleSheet(
            f"color: {theme.RED}; font-size: 13px; font-weight: 600;"
            "background: transparent;")
        self.text.setText(message[:115])
        self._show()
        self._hide_timer.start(4400)

    def show_language(self, language: str):
        """Language switch mid-recording updates the badge only."""
        self.set_language(language)
        if not self.is_recording_state:
            self.show_info(
                "বাংলা mode" if language == "bn" else "English mode",
                language, force=True)

    def show_info(self, message: str, language: str = "bn",
                  force: bool = False):
        if self.is_recording_state and not force:
            self._pending.append(("info", message, language))
            log.info("pill info queued while %s", self._state)
            return
        self._state = "info"
        self._record_started = None
        self.timer_label.hide()
        self._pulse.stop()
        self.set_language(language)
        self._set_dot("●", theme.ORANGE_LIGHT)
        self.wave.hide()
        self._reset_text_style()
        self.text.setText(message[:115])
        self._show()
        self._hide_timer.start(2400)

    def _reset_text_style(self):
        self.text.setStyleSheet(
            f"color: {theme.CREAM}; font-size: 15px; font-weight: 600;"
            "background: transparent;")

    def hide_pill(self):
        self._pending.clear()
        self._pulse.stop()
        self._hide_timer.stop()
        self._record_started = None
        self.timer_label.hide()
        self.hide()

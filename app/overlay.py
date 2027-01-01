"""JK Voice floating recording pill. Never steals focus from the active app.

States: recording (orange pulse + waveform + live partial text),
processing (animated dots), done (green check flash), error, info.
Glassy deep-ink pill, JK mark, language badge, fade in/out.
"""
from __future__ import annotations

from collections import deque

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from . import theme
from .assets import logo_pixmap

BAR_COUNT = 20


class Waveform(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.levels = deque([0.06] * BAR_COUNT, maxlen=BAR_COUNT)
        self.setFixedSize(BAR_COUNT * 6, 34)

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
        self.setFocusPolicy(Qt.NoFocus)
        self._state = "info"
        self._pulse_on = True
        self._dots = 0
        self._base_text = ""

        self.logo = QLabel()
        pixmap = logo_pixmap(34)
        if not pixmap.isNull():
            self.logo.setPixmap(pixmap)
        self.logo.setStyleSheet("background: transparent;")

        self.dot = QLabel("●")
        self.wave = Waveform()
        self.text = QLabel("")
        self.text.setStyleSheet(
            f"color: {theme.CREAM}; font-size: 14px; font-weight: 600;"
            "background: transparent;")
        self.text.setMaximumWidth(460)
        self.badge = QLabel("বাংলা")
        self.badge.setObjectName("badge")
        self.badge.setStyleSheet(
            f"background: {theme.ORANGE}; color: white; border-radius: 9px;"
            "padding: 3px 10px; font-size: 11px; font-weight: 800;")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 11, 16, 11)
        layout.setSpacing(11)
        layout.addWidget(self.logo)
        layout.addWidget(self.dot)
        layout.addWidget(self.wave)
        layout.addWidget(self.text)
        layout.addWidget(self.badge)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._fade_out)
        self._pulse = QTimer(self)
        self._pulse.setInterval(420)
        self._pulse.timeout.connect(self._tick)
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(160)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        self.hide()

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
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            x = geo.x() + (geo.width() - self.width()) // 2
            y = geo.y() + geo.height() - self.height() - 54
            self.move(x, y)

    def _show(self):
        self._hide_timer.stop()
        self._fade.stop()
        self._place()
        if not self.isVisible():
            self.setWindowOpacity(0.0)
            self.show()
            self._fade.setStartValue(0.0)
            self._fade.setEndValue(1.0)
            self._fade.start()
        else:
            self.setWindowOpacity(1.0)
        self.raise_()

    def _fade_out(self):
        self._pulse.stop()
        self._fade.stop()
        self._fade.setStartValue(self.windowOpacity())
        self._fade.setEndValue(0.0)
        try:
            self._fade.finished.disconnect()
        except Exception:
            pass
        self._fade.finished.connect(self.hide)
        self._fade.start()

    def _tick(self):
        self._pulse_on = not self._pulse_on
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
            self.text.setText(shown)
            self._place()

    def push_level(self, level: float):
        self.wave.push_level(level)

    def show_loading(self, language: str):
        """Model loading: pill stays visible, never silent/invisible."""
        self._state = "loading"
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
        if self._state == "warning":
            return
        self._state = "warning"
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
        if self._state == "capture_error":
            return
        self._state = "capture_error"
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
        self.set_language(language)
        self._set_dot("●", theme.ORANGE_LIGHT)
        self.wave.show()
        self._reset_text_style()
        self.text.setText("শুনছি... বলো" if language == "bn"
                          else "Listening... speak")
        self._pulse.start()
        self._show()

    def schedule_hide(self, delay_ms: int = 3000):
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
        self._pulse.stop()
        self.set_language(language)
        self._set_dot("✓", theme.GREEN, 17)
        self.wave.hide()
        self._reset_text_style()
        shown = text if len(text) <= 96 else text[:95] + "…"
        self.text.setText(shown)
        self._show()
        self._hide_timer.start(1900)

    def show_error(self, message: str):
        self._state = "error"
        self._pulse.stop()
        self._set_dot("!", theme.RED, 17)
        self.wave.hide()
        self.text.setStyleSheet(
            f"color: {theme.RED}; font-size: 13px; font-weight: 600;"
            "background: transparent;")
        self.text.setText(message[:115])
        self._show()
        self._hide_timer.start(4400)

    def show_info(self, message: str, language: str = "bn"):
        self._state = "info"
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
            f"color: {theme.CREAM}; font-size: 14px; font-weight: 600;"
            "background: transparent;")

    def hide_pill(self):
        self._pulse.stop()
        self._hide_timer.stop()
        self.hide()

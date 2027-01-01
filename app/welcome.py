"""JK Voice first-run welcome card. Shown once, explains the hotkeys."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from . import APP_NAME, __version__, theme
from .assets import logo_pixmap
from .settings_window import keycap_row


class WelcomeWindow(QWidget):
    finished = Signal()

    def __init__(self, settings):
        super().__init__()
        self.setWindowTitle(f"Welcome to {APP_NAME}")
        self.setFixedSize(460, 560)
        self.setStyleSheet(theme.STYLESHEET)
        self._build(settings)

    def _build(self, settings):
        root = QVBoxLayout(self)
        root.setContentsMargins(34, 30, 34, 28)
        root.setSpacing(10)
        root.setAlignment(Qt.AlignTop)

        logo = QLabel()
        pixmap = logo_pixmap(76)
        if not pixmap.isNull():
            logo.setPixmap(pixmap)
        logo.setStyleSheet("background: transparent;")
        logo.setAlignment(Qt.AlignCenter)
        root.addWidget(logo)

        title = QLabel(APP_NAME)
        title.setObjectName("title")
        title.setAlignment(Qt.AlignCenter)
        root.addWidget(title)
        subtitle = QLabel("বাংলা + English dictation, পুরাপুরি তোমার PC-তে।\n"
                          "কোনো cloud নাই, কোনো খরচ নাই।")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignCenter)
        root.addWidget(subtitle)
        root.addSpacing(8)

        steps = [
            (settings.hotkey,
             "Press kore bolo, abar press korlei lekha cursor-e paste. "
             "Hold kore bolleo hobe, chharlei paste."),
            (settings.language_hotkey,
             "Bangla / English language switch."),
            (None,
             "Bangla bakke English word bolle English script-ei likhbe: "
             "meeting, client, project report."),
        ]
        for hotkey, text in steps:
            card = QFrame()
            card.setObjectName("card")
            layout = QVBoxLayout(card)
            layout.setContentsMargins(16, 12, 16, 12)
            layout.setSpacing(7)
            if hotkey:
                layout.addWidget(keycap_row(hotkey))
            label = QLabel(text)
            label.setWordWrap(True)
            label.setStyleSheet("background: transparent;")
            layout.addWidget(label)
            root.addWidget(card)

        self.status = QLabel("Voice model load hocche...")
        self.status.setObjectName("hint")
        self.status.setAlignment(Qt.AlignCenter)
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        root.addStretch(1)

        button = QPushButton("Bujhlam, shuru kori")
        button.setObjectName("primary")
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(self._done)
        root.addWidget(button)
        version = QLabel(f"{APP_NAME} {__version__} - tray icon-e settings pabe")
        version.setObjectName("hint")
        version.setAlignment(Qt.AlignCenter)
        root.addWidget(version)

    def set_status(self, text: str):
        self.status.setText(text)

    def _done(self):
        self.finished.emit()
        self.hide()

    def closeEvent(self, event):
        self.finished.emit()
        event.accept()

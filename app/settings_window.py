"""JK Voice settings window: sidebar navigation, premium ink + orange theme.

Pages: General, Hotkey, Language, Dictionary, History, About.
All settings keep working exactly as before; only the presentation changed.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QScrollArea,
    QStackedWidget, QVBoxLayout, QWidget,
)

from . import APP_NAME, PUBLISHER, __version__, theme
from .assets import logo_pixmap
from .audio import list_input_devices
from .hotkeys import format_hotkey, parse_hotkey

PAGES = ["General", "Hotkey", "Language", "Dictionary", "History", "About"]


class ToggleSwitch(QCheckBox):
    """Pill toggle switch with label. Same API as QCheckBox."""

    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(30)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        track_w, track_h = 42, 23
        y = (self.height() - track_h) // 2
        on = self.isChecked()
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.ORANGE if on else theme.PANEL_LIGHT))
        painter.drawRoundedRect(0, y, track_w, track_h, track_h // 2, track_h // 2)
        if not on:
            painter.setPen(QColor(theme.BORDER))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(0, y, track_w, track_h,
                                    track_h // 2, track_h // 2)
            painter.setPen(Qt.NoPen)
        knob = 17
        knob_x = track_w - knob - 3 if on else 3
        painter.setBrush(QColor("white" if on else theme.MUTED))
        painter.drawEllipse(knob_x, y + (track_h - knob) // 2, knob, knob)
        painter.setPen(QColor(theme.CREAM))
        painter.setFont(self.font())
        painter.drawText(track_w + 12, 0, self.width() - track_w - 12,
                         self.height(),
                         Qt.AlignLeft | Qt.AlignVCenter | Qt.TextWordWrap,
                         self.text())


def _card(title: str, rows: list) -> QFrame:
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(20, 16, 20, 18)
    layout.setSpacing(11)
    label = QLabel(title.upper())
    label.setObjectName("section")
    layout.addWidget(label)
    for row in rows:
        layout.addWidget(row)
    return frame


def _field(label_text: str, widget: QWidget, hint: str = "") -> QWidget:
    box = QWidget()
    box.setObjectName("transparent")
    layout = QVBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(5)
    label = QLabel(label_text)
    label.setStyleSheet("font-weight: 600; background: transparent;")
    layout.addWidget(label)
    layout.addWidget(widget)
    if hint:
        hint_label = QLabel(hint)
        hint_label.setObjectName("hint")
        hint_label.setWordWrap(True)
        layout.addWidget(hint_label)
    return box


def keycap_row(hotkey_text: str) -> QWidget:
    """Render a hotkey like ctrl+windows as key-cap chips: [Ctrl] + [Win]."""
    box = QWidget()
    box.setObjectName("transparent")
    layout = QHBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    parts = format_hotkey(hotkey_text).split("+") if hotkey_text else []
    for i, part in enumerate(parts):
        if i:
            plus = QLabel("+")
            plus.setObjectName("hint")
            layout.addWidget(plus)
        chip = QLabel(part)
        chip.setObjectName("keycap")
        layout.addWidget(chip)
    layout.addStretch(1)
    return box


def _page(title: str, subtitle: str, cards: list) -> QWidget:
    inner = QWidget()
    layout = QVBoxLayout(inner)
    layout.setContentsMargins(28, 24, 28, 24)
    layout.setSpacing(14)
    heading = QLabel(title)
    heading.setObjectName("pageTitle")
    layout.addWidget(heading)
    sub = QLabel(subtitle)
    sub.setObjectName("pageSub")
    sub.setWordWrap(True)
    layout.addWidget(sub)
    for card in cards:
        layout.addWidget(card)
    layout.addStretch(1)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(inner)
    return scroll


class SettingsWindow(QWidget):
    settings_saved = Signal()
    copy_requested = Signal(str)

    def __init__(self, store):
        super().__init__()
        self.store = store
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(780, 640)
        self.resize(840, 680)
        self.setStyleSheet(theme.STYLESHEET)
        self._build_widgets()
        self._build_layout()
        self.load_from_settings()

    # -- widgets ------------------------------------------------------------
    def _build_widgets(self):
        s = self.store.settings
        self.language_combo = QComboBox()
        self.language_combo.addItem("বাংলা (Bangla)", "bn")
        self.language_combo.addItem("English", "en")

        self.hotkey_edit = QLineEdit(s.hotkey)
        self.language_hotkey_edit = QLineEdit(s.language_hotkey)
        self.hotkey_edit.textChanged.connect(self._refresh_keycaps)
        self.language_hotkey_edit.textChanged.connect(self._refresh_keycaps)
        self.hotkey_caps = QWidget()
        self.hotkey_caps.setObjectName("transparent")
        self.language_caps = QWidget()
        self.language_caps.setObjectName("transparent")

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Smart: tap = start/stop, hold = push-to-talk", "smart")
        self.mode_combo.addItem("Toggle: press = start, press again = stop", "toggle")
        self.mode_combo.addItem("Hold: hold kore bolo, chharlei paste", "hold")

        self.mic_combo = QComboBox()
        self.mic_combo.addItem("System default microphone", "")
        for device in list_input_devices():
            self.mic_combo.addItem(device["name"], device["name"])

        self.paste_combo = QComboBox()
        self.paste_combo.addItem("Cursor-e auto paste (Ctrl+V)", "paste")
        self.paste_combo.addItem("Type kore likhbe (paste block hole)", "type")
        self.paste_combo.addItem("Shudhu clipboard-e copy", "clipboard")

        self.punctuation_check = ToggleSwitch(
            "Smart punctuation (question-e ?, statement-e । / .)")
        self.beep_check = ToggleSwitch(
            "Recording start/stop-e halka beep bajbe")
        self.filler_check = ToggleSwitch(
            "Filler word bad dibe (মানে, আসলে, um, uh)")
        self.code_switch_check = ToggleSwitch(
            "English word English-ei likhbe (meeting, client, project)")
        self.dual_model_check = ToggleSwitch(
            "Smart mixed mode: English model diye final check (ektu slow)")
        self.autostart_check = ToggleSwitch("Windows start hole auto chalu hobe")
        self.minimized_check = ToggleSwitch("Start hole tray-te lukiye thakbe")

        self.dictionary_edit = QPlainTextEdit()
        self.dictionary_edit.setFixedHeight(210)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet(
            f"color: {theme.RED}; background: transparent; font-weight: 600;")
        self.error_label.setWordWrap(True)

        self.history_list = QListWidget()
        self.history_list.setObjectName("history")
        self.history_list.itemDoubleClicked.connect(
            lambda item: self.copy_requested.emit(item.data(Qt.UserRole)))

    # -- layout ---------------------------------------------------------------
    def _build_layout(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._sidebar())

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        self.stack = QStackedWidget()
        self.stack.addWidget(self._general_page())
        self.stack.addWidget(self._hotkey_page())
        self.stack.addWidget(self._language_page())
        self.stack.addWidget(self._dictionary_page())
        self.stack.addWidget(self._history_page())
        self.stack.addWidget(self._about_page())
        right_layout.addWidget(self.stack, 1)
        right_layout.addWidget(self._savebar())
        root.addWidget(right, 1)

        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.setCurrentRow(0)

    def _sidebar(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("sidebar")
        frame.setFixedWidth(196)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 20, 12, 16)
        layout.setSpacing(4)

        logo = QLabel()
        pixmap = logo_pixmap(54)
        if not pixmap.isNull():
            logo.setPixmap(pixmap)
        logo.setStyleSheet("background: transparent;")
        layout.addWidget(logo)
        name = QLabel(APP_NAME)
        name.setStyleSheet(
            f"font-size: 20px; font-weight: 800; color: {theme.CREAM};"
            "background: transparent;")
        layout.addWidget(name)
        version = QLabel(f"Version {__version__}")
        version.setObjectName("hint")
        layout.addWidget(version)
        layout.addSpacing(14)

        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        for page in PAGES:
            self.nav.addItem(QListWidgetItem(page))
        layout.addWidget(self.nav, 1)

        footer = QLabel("100% local. Voice PC-r\nbaire jay na.")
        footer.setObjectName("hint")
        layout.addWidget(footer)
        return frame

    def _savebar(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("savebar")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(24, 12, 24, 12)
        layout.setSpacing(14)
        layout.addWidget(self.error_label, 1)
        save = QPushButton("Save settings")
        save.setObjectName("primary")
        save.setCursor(Qt.PointingHandCursor)
        save.clicked.connect(self._save)
        layout.addWidget(save)
        return frame

    # -- pages ------------------------------------------------------------------
    def _general_page(self) -> QWidget:
        return _page("General", "Lekha kivabe bosbe, ar app kivabe cholbe.", [
            _card("Lekha bosano", [
                _field("Text kivabe bosbe", self.paste_combo,
                       "Auto paste sobcheye fast. Kono app paste block korle "
                       "type mode, ba shudhu clipboard-e copy."),
                self.punctuation_check,
                self.beep_check,
                self.filler_check,
            ]),
            _card("Microphone", [
                _field("Microphone", self.mic_combo,
                       "Default thik thakle bodlanor dorkar nai."),
            ]),
            _card("App", [self.autostart_check, self.minimized_check]),
        ])

    def _hotkey_page(self) -> QWidget:
        return _page("Hotkey", "Keyboard theke dictation chalu korar shortcut.", [
            _card("Dictation hotkey", [
                self.hotkey_caps,
                _field("Hotkey", self.hotkey_edit,
                       "Default Ctrl+Windows (Wispr Flow style). Short tap: "
                       "start, abar tap: stop + paste. Hold kore bolle "
                       "chharlei stop + paste. Age Ctrl dhoro, tarpor "
                       "Windows key. Example: ctrl+windows, ctrl+space, f9"),
                _field("Mode", self.mode_combo),
            ]),
            _card("Language switch", [
                self.language_caps,
                _field("Language switch hotkey", self.language_hotkey_edit,
                       "Bangla / English bodlanor hotkey. Tray menu thekeo hobe."),
            ]),
        ])

    def _language_page(self) -> QWidget:
        return _page("Language", "Bangla, English, ar mixed bakko.", [
            _card("Language", [
                _field("Dictation language", self.language_combo,
                       "Bangla mode-e English word bolle English script-ei "
                       "likhbe (nicher option on thakle)."),
            ]),
            _card("Mixed Bangla + English", [
                self.code_switch_check,
                self.dual_model_check,
            ]),
        ])

    def _dictionary_page(self) -> QWidget:
        return _page("Dictionary", "Brand ar name jeno thik spelling-e ashe.", [
            _card("Custom word", [
                _field("Proti line-e ekta word", self.dictionary_edit,
                       "Brand / name: JK Voice, Rainfall Media, Scalventure. "
                       "Bangla uchcharon theke English chaile evabe lekho: "
                       "মিটিং = meeting"),
            ]),
        ])

    def _history_page(self) -> QWidget:
        clear = QPushButton("History clear koro")
        clear.clicked.connect(self._clear_history)
        return _page("History", "Shesh 50-ta dictation. Copy button ba "
                                 "double-click-e copy hobe.", [
            self.history_list,
            clear,
        ])

    def _about_page(self) -> QWidget:
        logo = QLabel()
        pixmap = logo_pixmap(72)
        if not pixmap.isNull():
            logo.setPixmap(pixmap)
        logo.setStyleSheet("background: transparent;")
        cheat = QWidget()
        cheat.setObjectName("transparent")
        cheat_layout = QVBoxLayout(cheat)
        cheat_layout.setContentsMargins(0, 0, 0, 0)
        cheat_layout.setSpacing(9)
        for hotkey, what in (
            (self.store.settings.hotkey,
             "Dictation start / stop (tap) ba hold kore push-to-talk"),
            (self.store.settings.language_hotkey, "Bangla / English switch"),
        ):
            row = QHBoxLayout()
            row.setSpacing(10)
            row.addWidget(keycap_row(hotkey))
            label = QLabel(what)
            label.setWordWrap(True)
            row.addWidget(label, 1)
            cheat_layout.addLayout(row)
        privacy = QLabel(
            "JK Voice puropuri tomar PC-te chole. Voice ba lekha kono "
            "cloud-e jay na, kono account lage na, kono masik khorcha nai. "
            "Engine: Telegram TinyASR (open source, Apache 2.0), Bangla + "
            "English model ekbar download hoy, tarpor offline.")
        privacy.setWordWrap(True)
        privacy.setObjectName("subtitle")
        return _page("About", f"{APP_NAME} {__version__} by {PUBLISHER}. "
                              "Bangla + English dictation, 100% local.", [
            _card("JK Voice", [logo, privacy]),
            _card("Hotkey cheat sheet", [cheat]),
        ])

    # -- data ---------------------------------------------------------------
    def _refresh_keycaps(self):
        for holder, edit in ((self.hotkey_caps, self.hotkey_edit),
                             (self.language_caps, self.language_hotkey_edit)):
            layout = holder.layout()
            if layout is None:
                layout = QHBoxLayout(holder)
                layout.setContentsMargins(0, 0, 0, 0)
            while layout.count():
                item = layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            layout.addWidget(keycap_row(edit.text().strip().lower()))

    def load_from_settings(self):
        s = self.store.settings
        self.language_combo.setCurrentIndex(
            max(0, self.language_combo.findData(s.language)))
        self.hotkey_edit.setText(s.hotkey)
        self.language_hotkey_edit.setText(s.language_hotkey)
        self._refresh_keycaps()
        self.mode_combo.setCurrentIndex(max(0, self.mode_combo.findData(s.mode)))
        self.mic_combo.setCurrentIndex(max(0, self.mic_combo.findData(s.mic_device)))
        self.paste_combo.setCurrentIndex(
            max(0, self.paste_combo.findData(s.paste_mode)))
        self.punctuation_check.setChecked(s.punctuation)
        self.beep_check.setChecked(s.beep)
        self.filler_check.setChecked(s.remove_fillers)
        self.code_switch_check.setChecked(s.code_switch)
        self.dual_model_check.setChecked(s.dual_model)
        self.autostart_check.setChecked(s.autostart)
        self.minimized_check.setChecked(s.start_minimized)
        self.dictionary_edit.setPlainText("\n".join(s.dictionary))
        self.refresh_history()

    def refresh_history(self):
        if not hasattr(self, "history_list"):
            return
        self.history_list.clear()
        for entry in self.store.history:
            when = entry.get("time", "")[:16].replace("T", " ")
            lang = "বাংলা" if entry.get("language") == "bn" else "EN"
            text = entry.get("text", "")
            item = QListWidgetItem()
            item.setData(Qt.UserRole, text)
            row = QWidget()
            row.setObjectName("transparent")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(8, 6, 4, 6)
            row_layout.setSpacing(10)
            label = QLabel(f"{when}  [{lang}]  {text}")
            label.setWordWrap(True)
            label.setStyleSheet("background: transparent;")
            row_layout.addWidget(label, 1)
            copy = QPushButton("Copy")
            copy.setObjectName("copy")
            copy.setCursor(Qt.PointingHandCursor)
            copy.clicked.connect(
                lambda _=False, t=text: self.copy_requested.emit(t))
            row_layout.addWidget(copy)
            item.setSizeHint(row.sizeHint())
            self.history_list.addItem(item)
            self.history_list.setItemWidget(item, row)

    def _clear_history(self):
        self.store.clear_history()
        self.refresh_history()

    def _save(self):
        hotkey = self.hotkey_edit.text().strip().lower()
        language_hotkey = self.language_hotkey_edit.text().strip().lower()
        try:
            parse_hotkey(hotkey)
            parse_hotkey(language_hotkey)
        except ValueError as exc:
            self.error_label.setText(f"Hotkey thik nai: {exc}")
            return
        if hotkey == language_hotkey:
            self.error_label.setText("Dui hotkey ek hote parbe na.")
            return
        self.error_label.setText("")
        s = self.store.settings
        s.language = self.language_combo.currentData()
        s.hotkey = hotkey
        s.language_hotkey = language_hotkey
        s.mode = self.mode_combo.currentData()
        s.mic_device = self.mic_combo.currentData() or ""
        s.paste_mode = self.paste_combo.currentData()
        s.punctuation = self.punctuation_check.isChecked()
        s.beep = self.beep_check.isChecked()
        s.remove_fillers = self.filler_check.isChecked()
        s.code_switch = self.code_switch_check.isChecked()
        s.dual_model = self.dual_model_check.isChecked()
        s.autostart = self.autostart_check.isChecked()
        s.start_minimized = self.minimized_check.isChecked()
        s.dictionary = [line.strip() for line in
                        self.dictionary_edit.toPlainText().splitlines()
                        if line.strip()]
        self.store.save_settings()
        self.settings_saved.emit()

    def hotkey_label(self) -> str:
        return format_hotkey(self.store.settings.hotkey)

    def show_page(self, index: int):
        self.nav.setCurrentRow(index)

    def closeEvent(self, event):
        # Closing the window hides to tray; app keeps running.
        event.ignore()
        self.hide()

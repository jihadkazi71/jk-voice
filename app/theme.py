"""JK Voice visual identity: deep ink charcoal, burnt orange, warm cream."""
from __future__ import annotations

INK = "#161311"
CHARCOAL = INK
SIDEBAR = "#1E1A17"
PANEL = "#26211D"
PANEL_LIGHT = "#322B26"
BORDER = "#453B33"
ORANGE = "#F05A28"
ORANGE_LIGHT = "#FF7A45"
ORANGE_DEEP = "#C2410C"
CREAM = "#FFF7ED"
MUTED = "#C4B5A6"
FAINT = "#8A7B6D"
GREEN = "#4ADE80"
RED = "#F87171"
AMBER = "#FBBF24"

STYLESHEET = f"""
QWidget {{
    background: {INK};
    color: {CREAM};
    font-family: "Segoe UI", "Noto Sans Bengali", "Hind Siliguri", sans-serif;
    font-size: 13px;
}}
QLabel {{ background: transparent; }}
QWidget#transparent {{ background: transparent; }}
QCheckBox {{ background: transparent; }}
QLabel#title {{ font-size: 24px; font-weight: 800; color: {CREAM}; }}
QLabel#subtitle {{ color: {MUTED}; font-size: 12px; }}
QLabel#section {{ font-size: 11px; font-weight: 800; color: {ORANGE_LIGHT};
                 letter-spacing: 1.4px; }}
QLabel#hint {{ color: {MUTED}; font-size: 11px; }}
QLabel#pageTitle {{ font-size: 19px; font-weight: 800; color: {CREAM}; }}
QLabel#pageSub {{ color: {MUTED}; font-size: 12px; }}
QLabel#keycap {{
    background: {PANEL_LIGHT};
    border: 1px solid {BORDER};
    border-bottom: 3px solid {BORDER};
    border-radius: 7px;
    padding: 3px 10px;
    font-weight: 700;
    font-size: 12px;
    color: {CREAM};
}}
QLabel#badge {{
    background: {ORANGE}; color: white; border-radius: 9px;
    padding: 2px 10px; font-size: 11px; font-weight: 800;
}}
QFrame#card {{
    background: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 16px;
}}
QFrame#sidebar {{
    background: {SIDEBAR};
    border: none;
    border-right: 1px solid {BORDER};
}}
QFrame#savebar {{
    background: {SIDEBAR};
    border: none;
    border-top: 1px solid {BORDER};
}}
QListWidget#nav {{
    background: transparent; border: none; outline: none;
}}
QListWidget#nav::item {{
    background: transparent; color: {MUTED};
    padding: 10px 14px; margin: 2px 8px;
    border-radius: 10px; font-weight: 600; border: none;
}}
QListWidget#nav::item:hover {{ background: {PANEL}; color: {CREAM}; }}
QListWidget#nav::item:selected {{
    background: {ORANGE}; color: white; font-weight: 700;
}}
QLineEdit, QComboBox, QPlainTextEdit {{
    background: {INK};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 8px 11px;
    color: {CREAM};
    selection-background-color: {ORANGE};
}}
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus {{
    border: 1px solid {ORANGE_LIGHT};
}}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{
    background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px;
    selection-background-color: {ORANGE}; color: {CREAM}; padding: 4px;
}}
QPushButton {{
    background: {PANEL_LIGHT};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 8px 16px;
    color: {CREAM};
    font-weight: 600;
}}
QPushButton:hover {{ border-color: {ORANGE_LIGHT}; }}
QPushButton#primary {{
    background: {ORANGE}; border: 1px solid {ORANGE}; color: white;
    font-weight: 800; padding: 10px 22px; border-radius: 11px;
}}
QPushButton#primary:hover {{ background: {ORANGE_LIGHT}; }}
QPushButton#copy {{
    padding: 4px 12px; font-size: 11px; border-radius: 8px;
}}
QPushButton#copy:hover {{ background: {ORANGE}; color: white;
                          border-color: {ORANGE}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px;
                               min-height: 32px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QListWidget#history {{
    background: {PANEL}; border: 1px solid {BORDER}; border-radius: 14px;
    padding: 6px; outline: none;
}}
QListWidget#history::item {{
    padding: 4px 6px; border-bottom: 1px solid {BORDER}; border-radius: 8px;
}}
QListWidget#history::item:selected {{ background: {PANEL_LIGHT}; }}
"""

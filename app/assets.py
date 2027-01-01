"""Locate bundled asset files in dev and in the PyInstaller build."""
from __future__ import annotations

import sys
from pathlib import Path


def asset_path(name: str) -> Path:
    """assets/<name> next to the code (dev) or inside _internal (frozen)."""
    candidates = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "assets" / name)
    candidates.append(Path(__file__).resolve().parent.parent / "assets" / name)
    candidates.append(Path(sys.executable).resolve().parent / "assets" / name)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return candidates[0]


def logo_pixmap(size: int):
    """JK Voice logo as a QPixmap at the requested size (may be null)."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPixmap

    for name in (f"jk-voice-{size}.png", "jk-voice-256.png", "jk-voice.png"):
        path = asset_path(name)
        if path.is_file():
            pixmap = QPixmap(str(path))
            if not pixmap.isNull():
                return pixmap.scaled(size, size, Qt.KeepAspectRatio,
                                     Qt.SmoothTransformation)
    return QPixmap()

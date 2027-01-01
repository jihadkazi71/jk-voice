"""Settings, history and file locations for JK Voice.

Everything lives in one per-user folder:
  Windows: %APPDATA%\\JKVoice
  Linux:   ~/.config/JKVoice   (development / testing)
  macOS:   ~/Library/Application Support/JKVoice

Migration: if the old KataDictate folder (pre-rebrand name, internal
reference only) has settings/history and JKVoice does not, they are
copied over once so nobody loses their setup.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

DEFAULT_DICTIONARY = [
    "JK Voice",
    "Rainfall Media",
    "Scalventure",
    "Kata",
    "EmiPulse",
    "Zam Zam",
    "CapVenture",
    "Islamic Life Bangla",
]

# Internal migration source only (old pre-rebrand folder name).
_OLD_FOLDER = "KataDictate"


def _base_dir() -> Path:
    if sys.platform.startswith("win"):
        return Path(os.environ.get("APPDATA")
                    or str(Path.home() / "AppData" / "Roaming"))
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support"
    return Path(os.environ.get("XDG_CONFIG_HOME")
                or str(Path.home() / ".config"))


def app_data_dir() -> Path:
    override = os.environ.get("JK_VOICE_HOME") or os.environ.get(
        "KATA_DICTATE_HOME")  # old env name kept for dev scripts
    if override:
        path = Path(override)
    else:
        path = _base_dir() / "JKVoice"
        _migrate_old_folder(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _migrate_old_folder(new_path: Path) -> None:
    """Copy settings/history from the old folder once, if present."""
    try:
        old = _base_dir() / _OLD_FOLDER
        if not old.is_dir():
            return
        new_path.mkdir(parents=True, exist_ok=True)
        for name in ("settings.json", "history.json"):
            src, dst = old / name, new_path / name
            if src.is_file() and not dst.exists():
                shutil.copyfile(src, dst)
    except Exception:
        pass  # migration is best-effort, never block startup


@dataclass
class Settings:
    language: str = "bn"                 # "bn" or "en"
    hotkey: str = "ctrl+windows"         # Ctrl+Win, Wispr Flow style
    language_hotkey: str = "ctrl+shift+l"
    mode: str = "smart"                  # "smart", "toggle" or "hold"
    mic_device: str = ""                 # device name, "" = system default
    punctuation: bool = True
    paste_mode: str = "paste"            # "paste", "type" or "clipboard"
    remove_fillers: bool = True
    dictionary: list = field(default_factory=lambda: list(DEFAULT_DICTIONARY))
    autostart: bool = False
    start_minimized: bool = True
    beam: int = 4
    code_switch: bool = True   # English word English script-e (Bangla bakke)
    dual_model: bool = True    # en model diye final check (smart mode)
    welcomed: bool = False     # first-run welcome card shown once
    beep: bool = True          # soft start/stop beep (capture feedback)

    def validate(self) -> "Settings":
        if self.language not in ("bn", "en"):
            self.language = "bn"
        if self.mode not in ("smart", "hold", "toggle"):
            self.mode = "smart"
        if self.paste_mode not in ("paste", "type", "clipboard"):
            self.paste_mode = "paste"
        self.beam = max(1, min(32, int(self.beam or 4)))
        self.dictionary = [str(w).strip() for w in self.dictionary if str(w).strip()]
        if "JK Voice" not in self.dictionary:
            self.dictionary.insert(0, "JK Voice")
        self.hotkey = (self.hotkey or "ctrl+windows").strip().lower()
        self.language_hotkey = (self.language_hotkey or "ctrl+shift+l").strip().lower()
        return self


class Store:
    """Thread-safe JSON store for settings + history."""

    HISTORY_LIMIT = 50

    def __init__(self, folder: Path | None = None):
        self.folder = folder or app_data_dir()
        self.folder.mkdir(parents=True, exist_ok=True)
        self.settings_path = self.folder / "settings.json"
        self.history_path = self.folder / "history.json"
        self._lock = threading.Lock()
        self.settings = self._load_settings()
        self.history = self._load_history()

    # -- settings ---------------------------------------------------------
    def _load_settings(self) -> Settings:
        try:
            raw = json.loads(self.settings_path.read_text(encoding="utf-8"))
            known = {f for f in Settings.__dataclass_fields__}
            return Settings(**{k: v for k, v in raw.items() if k in known}).validate()
        except Exception:
            return Settings()

    def save_settings(self) -> None:
        with self._lock:
            self._write(self.settings_path, asdict(self.settings.validate()))

    # -- history ----------------------------------------------------------
    def _load_history(self) -> list:
        try:
            raw = json.loads(self.history_path.read_text(encoding="utf-8"))
            return raw if isinstance(raw, list) else []
        except Exception:
            return []

    def add_history(self, text: str, language: str) -> dict:
        entry = {
            "text": text,
            "language": language,
            "time": datetime.now().isoformat(timespec="seconds"),
        }
        with self._lock:
            self.history.insert(0, entry)
            self.history = self.history[: self.HISTORY_LIMIT]
            self._write(self.history_path, self.history)
        return entry

    def clear_history(self) -> None:
        with self._lock:
            self.history = []
            self._write(self.history_path, self.history)

    @staticmethod
    def _write(path: Path, data) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)

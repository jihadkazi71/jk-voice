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
import logging
import os
import shutil
import sys
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)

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
    update_check: bool = True  # GitHub release check, notify only
    last_update_check: str = ""       # ISO date of last check attempt
    update_notified_version: str = ""  # notify once per new version

    def validate(self) -> "Settings":
        """Type-safe: a hand-edited or corrupt settings.json can never
        crash startup. Wrong types fall back to the field default."""
        defaults = Settings.__dataclass_fields__

        def as_bool(name):
            value = getattr(self, name)
            if isinstance(value, bool):
                return value
            if isinstance(value, int) and value in (0, 1):
                return bool(value)
            return defaults[name].default

        def as_str(name):
            value = getattr(self, name)
            return value if isinstance(value, str) else defaults[name].default

        for name in ("punctuation", "remove_fillers", "autostart",
                     "start_minimized", "code_switch", "dual_model",
                     "welcomed", "beep", "update_check"):
            setattr(self, name, as_bool(name))
        for name in ("language", "hotkey", "language_hotkey", "mode",
                     "mic_device", "paste_mode", "last_update_check",
                     "update_notified_version"):
            setattr(self, name, as_str(name))
        if self.language not in ("bn", "en"):
            self.language = "bn"
        if self.mode not in ("smart", "hold", "toggle"):
            self.mode = "smart"
        if self.paste_mode not in ("paste", "type", "clipboard"):
            self.paste_mode = "paste"
        beam = self.beam
        if isinstance(beam, bool) or not isinstance(beam, (int, float)):
            beam = 4
        self.beam = max(1, min(32, int(beam or 4)))
        raw_dict = self.dictionary if isinstance(self.dictionary, list) else []
        self.dictionary = [str(w).strip() for w in raw_dict
                           if isinstance(w, str) and w.strip()]
        if "JK Voice" not in self.dictionary:
            self.dictionary.insert(0, "JK Voice")
        self.hotkey = (self.hotkey or "ctrl+windows").strip().lower()
        self.language_hotkey = (self.language_hotkey or "ctrl+shift+l").strip().lower()
        # A stored hotkey that would hijack typing falls back to default
        # instead of registering (settings UI rejects it with a message).
        try:
            from .hotkeys import validate_hotkey_pair

            validate_hotkey_pair(self.hotkey, self.language_hotkey)
        except Exception:
            log.warning("stored hotkey invalid, using defaults")
            self.hotkey = "ctrl+windows"
            self.language_hotkey = "ctrl+shift+l"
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
    def _backup_corrupt(self, path: Path) -> None:
        """Keep the broken file as .bak before defaults replace it."""
        try:
            if path.is_file():
                shutil.copyfile(path, path.with_suffix(path.suffix + ".bak"))
                log.warning("corrupt %s backed up to .bak", path.name)
        except Exception:
            log.exception("corrupt-file backup fail")

    def _load_settings(self) -> Settings:
        if not self.settings_path.is_file():
            return Settings()
        try:
            raw = json.loads(self.settings_path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("settings root is not an object")
            known = {f for f in Settings.__dataclass_fields__}
            return Settings(**{k: v for k, v in raw.items() if k in known}).validate()
        except Exception:
            self._backup_corrupt(self.settings_path)
            return Settings()

    def save_settings(self) -> None:
        with self._lock:
            self._write(self.settings_path, asdict(self.settings.validate()))

    # -- history ----------------------------------------------------------
    def _load_history(self) -> list:
        if not self.history_path.is_file():
            return []
        try:
            raw = json.loads(self.history_path.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                raise ValueError("history root is not a list")
            return [e for e in raw
                    if isinstance(e, dict) and isinstance(e.get("text"), str)]
        except Exception:
            self._backup_corrupt(self.history_path)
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

    def delete_history(self, index: int) -> bool:
        with self._lock:
            if not 0 <= index < len(self.history):
                return False
            del self.history[index]
            self._write(self.history_path, self.history)
            return True

    def clear_history(self) -> None:
        with self._lock:
            self.history = []
            self._write(self.history_path, self.history)

    @staticmethod
    def _write(path: Path, data) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)


# -- dictionary import / export (pure, unit-tested) ---------------------------

def parse_dictionary_import(content: str) -> list:
    """Parse an imported dictionary file: JSON list, JSON object with a
    'dictionary' list, or plain text with one word per line."""
    text = (content or "").strip()
    if not text:
        return []
    if text[0] in "[{":
        data = json.loads(text)
        if isinstance(data, dict):
            data = data.get("dictionary") or data.get("words") or []
        if not isinstance(data, list):
            raise ValueError("JSON dictionary list hote hobe")
        words = [str(w).strip() for w in data if str(w).strip()]
    else:
        words = [line.strip() for line in text.splitlines() if line.strip()]
    seen, out = set(), []
    for word in words:
        if word not in seen:
            seen.add(word)
            out.append(word)
    return out


def format_dictionary_export(words: list, fmt: str = "txt") -> str:
    clean = [str(w).strip() for w in words if str(w).strip()]
    if fmt == "json":
        return json.dumps({"dictionary": clean}, ensure_ascii=False, indent=2)
    return "\n".join(clean) + ("\n" if clean else "")


def merge_dictionary(existing: list, imported: list) -> list:
    out = list(existing)
    for word in imported:
        if word not in out:
            out.append(word)
    return out

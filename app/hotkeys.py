"""Global hotkeys with Ctrl+Windows support and smart tap/hold logic.

The default hotkey is Ctrl+Windows, Wispr Flow style:
  - Short tap Ctrl+Win: start recording. Tap again: stop and paste.
  - Hold Ctrl+Win, speak, release after 0.6s: stop and paste.
Only the full combination triggers. Windows key alone never triggers,
and the final key of the combination is suppressed so the Start menu
does not open when Ctrl is held first and Windows is pressed second.
"""
from __future__ import annotations

import logging
import time

log = logging.getLogger(__name__)

# One logical key can arrive under several physical names.
ALIASES = {
    "ctrl": {"ctrl", "left ctrl", "right ctrl", "control"},
    "windows": {"windows", "left windows", "right windows", "win", "command", "cmd"},
    "win": {"windows", "left windows", "right windows", "win"},
    "shift": {"shift", "left shift", "right shift"},
    "alt": {"alt", "left alt", "right alt", "option"},
    "space": {"space", "spacebar"},
    "esc": {"esc", "escape"},
    "enter": {"enter", "return"},
}

KNOWN_KEYS = {
    "ctrl", "windows", "win", "shift", "alt", "space", "esc", "enter", "tab",
    "backspace", "delete", "insert", "home", "end", "page up", "page down",
    "left", "right", "up", "down", "caps lock", "num lock", "scroll lock",
    "print screen", "pause", "menu",
    *[f"f{i}" for i in range(1, 25)],
    *[chr(c) for c in range(ord("a"), ord("z") + 1)],
    *[str(d) for d in range(10)],
    "-", "=", "[", "]", ";", "'", ",", ".", "/", "\\", "`",
}


def parse_hotkey(text: str) -> list:
    """'ctrl+windows' -> ['ctrl', 'windows']. Raises ValueError if invalid."""
    if not text or not str(text).strip():
        raise ValueError("Hotkey khali rakha jabe na")
    parts = [p.strip().lower() for p in str(text).split("+") if p.strip()]
    if not parts:
        raise ValueError("Hotkey khali rakha jabe na")
    normalised = []
    for part in parts:
        if part == "win":
            part = "windows"
        if part == "control":
            part = "ctrl"
        if part not in KNOWN_KEYS:
            raise ValueError(f"Unknown key: {part}")
        if part not in normalised:
            normalised.append(part)
    return normalised


def format_hotkey(text: str) -> str:
    names = {"ctrl": "Ctrl", "windows": "Win", "shift": "Shift", "alt": "Alt"}
    try:
        parts = parse_hotkey(text)
    except ValueError:
        return text
    return "+".join(names.get(p, p.upper() if len(p) == 1 else p.title()) for p in parts)


class ComboTracker:
    """Pure logic: feed key events, get 'press' / 'release' for a combo.

    Returns (action, suppress) where action is 'press', 'release' or None.
    Suppress is True only for the key event that completes the combo and
    for repeats / the matching key-up, so Ctrl+Win does not open Start.
    """

    def __init__(self, hotkey: str):
        self.groups = [ALIASES.get(p, {p}) for p in parse_hotkey(hotkey)]
        self.pressed: set = set()
        self.active = False
        self._suppressed_names: set = set()

    def _group_index(self, name: str):
        for i, group in enumerate(self.groups):
            if name in group:
                return i
        return None

    def feed(self, name: str, event_type: str):
        name = (name or "").lower()
        idx = self._group_index(name)
        if idx is None:
            return None, False
        if event_type == "down":
            was_active = self.active
            self.pressed.add(idx)
            self.active = len(self.pressed) == len(self.groups)
            if self.active and not was_active:
                self._suppressed_names.add(name)
                return "press", True
            if self.active and was_active:
                return None, name in self._suppressed_names  # repeat: debounce
            return None, False
        if event_type == "up":
            was_active = self.active
            self.pressed.discard(idx)
            self.active = len(self.pressed) == len(self.groups)
            suppress = name in self._suppressed_names
            self._suppressed_names.discard(name)
            if was_active and not self.active:
                return "release", suppress
            return None, suppress
        return None, False

    def reset(self):
        self.pressed.clear()
        self.active = False
        self._suppressed_names.clear()


class TapHoldMachine:
    """Smart mode: short tap toggles, long hold is push-to-talk.

    Feed combo press/release with timestamps, get 'start' / 'stop' / None.
    Modes: 'smart' (default), 'toggle', 'hold'.
    """

    HOLD_SECONDS = 0.6

    def __init__(self, mode: str = "smart"):
        self.mode = mode if mode in ("smart", "toggle", "hold") else "smart"
        self.recording = False
        self._press_time = None
        self._latched = False       # recording kept on after a short tap
        self._stop_on_release = False

    def press(self, now: float | None = None):
        now = time.monotonic() if now is None else now
        if self._press_time is not None:
            return None  # repeat while held
        self._press_time = now
        if self.mode == "toggle":
            self.recording = not self.recording
            return "start" if self.recording else "stop"
        if self.mode == "hold":
            if not self.recording:
                self.recording = True
                return "start"
            return None
        # smart
        if self.recording and self._latched:
            self.recording = False
            self._latched = False
            self._stop_on_release = False
            return "stop"
        if not self.recording:
            self.recording = True
            self._latched = False
            return "start"
        return None

    def release(self, now: float | None = None):
        now = time.monotonic() if now is None else now
        if self._press_time is None:
            return None
        held = now - self._press_time
        self._press_time = None
        if self.mode == "toggle":
            return None
        if self.mode == "hold":
            if self.recording:
                self.recording = False
                return "stop"
            return None
        # smart: long hold release stops, short tap stays latched on
        if self.recording and not self._latched:
            if held >= self.HOLD_SECONDS:
                self.recording = False
                return "stop"
            self._latched = True
        return None

    def force_stop(self):
        self.recording = False
        self._latched = False
        self._press_time = None


class GlobalHotkeys:
    """keyboard-library hook feeding two ComboTrackers (dictate + language)."""

    def __init__(self, on_dictate_press, on_dictate_release, on_language):
        self.on_dictate_press = on_dictate_press
        self.on_dictate_release = on_dictate_release
        self.on_language = on_language
        self.dictate_tracker = None
        self.language_tracker = None
        self._hook = None

    def configure(self, dictate_hotkey: str, language_hotkey: str) -> None:
        # Validate first so a bad setting never kills the working hook.
        dictate = ComboTracker(dictate_hotkey)
        language = ComboTracker(language_hotkey)
        self.dictate_tracker = dictate
        self.language_tracker = language
        if self._hook is None:
            import keyboard

            self._hook = keyboard.hook(self._on_event, suppress=True)

    def _on_event(self, event) -> bool:
        """Blocking hook: return False to suppress, True to pass through."""
        try:
            name = (event.name or "").lower()
            suppress = False
            if self.dictate_tracker is not None:
                action, sup = self.dictate_tracker.feed(name, event.event_type)
                suppress = suppress or sup
                if action == "press":
                    self.on_dictate_press()
                elif action == "release":
                    self.on_dictate_release()
            if self.language_tracker is not None:
                action, sup = self.language_tracker.feed(name, event.event_type)
                suppress = suppress or sup
                if action == "press":
                    self.on_language()
            return not suppress
        except Exception:
            log.exception("hotkey hook error")
            return True

    def stop(self) -> None:
        if self._hook is not None:
            try:
                import keyboard

                keyboard.unhook(self._hook)
            except Exception:
                pass
            self._hook = None

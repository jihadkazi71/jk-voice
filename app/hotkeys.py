"""Global hotkeys with Ctrl+Windows support and smart tap/hold logic.

The default hotkey is Ctrl+Windows, Wispr Flow style:
  - Short tap Ctrl+Win: start recording. Tap again: stop and paste.
  - Hold Ctrl+Win, speak, release after 0.6s: stop and paste.
Press order does not matter (v1.0.1 fix): if the Windows key goes
down first it is buffered and suppressed for a short grace window.
If Ctrl completes the combo inside the window, Start/FxSound never
see the Windows key. If it does not (Win tap alone, Win+E, long Win
hold), the buffered Windows key is replayed so normal Windows
behaviour is preserved. After a combo release, the tracker only
re-arms once every combo key is fully released, so partial
release/re-press cycles can never flicker start/stop.
"""
from __future__ import annotations

import logging
import threading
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
        if part in normalised:
            raise ValueError(f"Ek key dubar deya jabe na: {part}")
        normalised.append(part)
    return normalised


MODIFIERS = {"ctrl", "windows", "shift", "alt"}


def validate_hotkey(text: str) -> list:
    """Stricter than parse_hotkey: a hotkey must not hijack normal typing.

    Rejects a single letter/digit/punctuation key, a single modifier
    (only Ctrl or only Win would fire constantly), and duplicates
    (parse_hotkey). A single function key (f9) and modifier combos
    like ctrl+windows are fine.
    """
    parts = parse_hotkey(text)
    if len(parts) == 1:
        only = parts[0]
        if only in MODIFIERS:
            raise ValueError(
                f"Shudhu {only} hotkey hobe na, sathe arekta key lagbe "
                "(jemon ctrl+windows)")
        if not (only.startswith("f") and only[1:].isdigit()):
            raise ValueError(
                f"Shudhu '{only}' hotkey hole lekhar somoy badha dibe. "
                "Ctrl/Alt sathe dao (jemon ctrl+space) ba f9 type key dao")
    return parts


def validate_hotkey_pair(dictate: str, language: str) -> None:
    """Both hotkeys valid, and neither may shadow the other."""
    first = set(validate_hotkey(dictate))
    second = set(validate_hotkey(language))
    if first == second:
        raise ValueError("Dui hotkey ek hote parbe na")
    if first < second or second < first:
        raise ValueError(
            "Ek hotkey arektar ongsho hole duita ek sathe fire hobe, "
            "alada hotkey dao")


def format_hotkey(text: str) -> str:
    names = {"ctrl": "Ctrl", "windows": "Win", "shift": "Shift", "alt": "Alt"}
    try:
        parts = parse_hotkey(text)
    except ValueError:
        return text
    return "+".join(names.get(p, p.upper() if len(p) == 1 else p.title()) for p in parts)


class ComboTracker:
    """Pure state machine: feed key events, get 'press' / 'release'.

    Returns (action, suppress). For a multi-key combo containing the
    Windows key, a Windows-first press is buffered (suppressed) for
    GRACE_SECONDS: completion inside the window fires the combo with
    the Windows key never reaching Windows; otherwise the buffered key
    is replayed through the replay callback (Win tap opens Start,
    Win+E still works, long Win hold passes through). After a combo
    release, re-arm happens only when every combo key is up, so
    partial release/re-press cycles never re-fire press (no flicker).
    Auto-repeat downs never fire press again.
    """

    GRACE_SECONDS = 0.30

    def __init__(self, hotkey: str, replay=None, clock=None):
        self.parts = parse_hotkey(hotkey)
        self.groups = [ALIASES.get(p, {p}) for p in self.parts]
        self.replay = replay or (lambda name, event_type: None)
        self.clock = clock or time.monotonic
        self.pressed: set = set()
        self.active = False
        self._suppressed_names: set = set()
        self._win_index = (self.parts.index("windows")
                           if "windows" in self.parts else None)
        self._buffer_name = None      # physical Windows key name buffered
        self._buffer_since = None
        self._passthrough = False     # buffered Win replayed, OS owns it
        self._draining = False        # released, waiting for all keys up

    @property
    def buffering(self) -> bool:
        return self._buffer_name is not None

    def _group_index(self, name: str):
        for i, group in enumerate(self.groups):
            if name in group:
                return i
        return None

    def _replay_buffered_down(self):
        name = self._buffer_name
        self._buffer_name = None
        self._buffer_since = None
        self._passthrough = True
        self._suppressed_names.discard(name)
        log.info("hotkey: replay buffered %s down", name)
        self.replay(name, "down")

    def expire(self, now: float | None = None) -> bool:
        """Grace window elapsed with Win still held alone: replay it."""
        now = self.clock() if now is None else now
        if (self.buffering
                and now - self._buffer_since >= self.GRACE_SECONDS):
            self._replay_buffered_down()
            return True
        return False

    def feed(self, name: str, event_type: str, now: float | None = None):
        now = self.clock() if now is None else now
        name = (name or "").lower()
        idx = self._group_index(name)

        if idx is None:
            # Non-combo key: Win+E style shortcut while Win is buffered.
            if event_type == "down" and self.buffering:
                self._replay_buffered_down()
            return None, False

        if event_type == "down":
            if idx in self.pressed:
                # Auto-repeat: never re-fire, keep suppression state.
                return None, name in self._suppressed_names
            self.pressed.add(idx)

            if self._draining or self._passthrough:
                # No re-trigger until every combo key is fully released.
                # Suppress combo keys we own; in passthrough the OS owns
                # the replayed Windows key, so let its repeats pass.
                if self._passthrough and idx == self._win_index:
                    return None, False
                self._suppressed_names.add(name)
                return None, True

            if len(self.pressed) == len(self.groups):
                # Combo complete (either press order).
                self._buffer_name = None
                self._buffer_since = None
                self.active = True
                self._suppressed_names.add(name)
                return "press", True

            if (idx == self._win_index and len(self.groups) > 1
                    and len(self.pressed) == 1):
                # Windows key first, alone: buffer and suppress it so
                # Start/FxSound never see it if Ctrl follows quickly.
                self._buffer_name = name
                self._buffer_since = now
                self._suppressed_names.add(name)
                return None, True
            return None, False

        if event_type == "up":
            was_active = self.active
            self.pressed.discard(idx)
            suppress = name in self._suppressed_names
            self._suppressed_names.discard(name)

            if self.buffering and idx == self._win_index:
                # Win tapped alone inside grace: replay a real tap so
                # the Start menu still opens.
                buffered = self._buffer_name
                self._buffer_name = None
                self._buffer_since = None
                log.info("hotkey: replay buffered %s tap", buffered)
                self.replay(buffered, "down")
                self.replay(buffered, "up")
                if not self.pressed:
                    self._passthrough = False
                    self._draining = False
                return None, True

            if was_active:
                self.active = False
                self._draining = bool(self.pressed)
                return "release", suppress
            if not self.pressed:
                self._draining = False
                self._passthrough = False
            return None, suppress
        return None, False

    def reset(self):
        self.pressed.clear()
        self.active = False
        self._suppressed_names.clear()
        self._buffer_name = None
        self._buffer_since = None
        self._passthrough = False
        self._draining = False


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
    """keyboard-library hook feeding two ComboTrackers (dictate + language).

    Owns the grace timer for Windows-first buffering and the replay
    injection, guarded so replayed events never recurse into the hook.
    """

    def __init__(self, on_dictate_press, on_dictate_release, on_language):
        self.on_dictate_press = on_dictate_press
        self.on_dictate_release = on_dictate_release
        self.on_language = on_language
        self.dictate_tracker = None
        self.language_tracker = None
        self._hook = None
        self._lock = threading.RLock()
        self._timer = None
        self._replaying = False

    def configure(self, dictate_hotkey: str, language_hotkey: str) -> None:
        # Validate first so a bad setting never kills the working hook.
        validate_hotkey_pair(dictate_hotkey, language_hotkey)
        dictate = ComboTracker(dictate_hotkey, replay=self._replay)
        language = ComboTracker(language_hotkey, replay=self._replay)
        with self._lock:
            self._cancel_timer()
            self.dictate_tracker = dictate
            self.language_tracker = language
        if self._hook is None:
            import keyboard

            self._hook = keyboard.hook(self._on_event, suppress=True)

    def _replay(self, name: str, event_type: str) -> None:
        try:
            import keyboard

            self._replaying = True
            try:
                if event_type == "down":
                    keyboard.press(name)
                else:
                    keyboard.release(name)
            finally:
                self._replaying = False
        except Exception:
            log.exception("hotkey replay fail %s %s", name, event_type)

    def _cancel_timer(self):
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _sync_timer(self):
        # Both trackers can buffer a Windows-first press (the language
        # hotkey may also contain Win), so both need grace expiry.
        buffering = any(t is not None and t.buffering
                        for t in (self.dictate_tracker,
                                  self.language_tracker))
        if buffering:
            if self._timer is None:
                self._timer = threading.Timer(
                    ComboTracker.GRACE_SECONDS + 0.02, self._on_grace_expired)
                self._timer.daemon = True
                self._timer.start()
        else:
            self._cancel_timer()

    def _on_grace_expired(self):
        with self._lock:
            self._timer = None
            for tracker in (self.dictate_tracker, self.language_tracker):
                if tracker is not None:
                    tracker.expire()
            self._sync_timer()

    def _on_event(self, event) -> bool:
        """Blocking hook: return False to suppress, True to pass through."""
        if self._replaying or getattr(event, "is_injected", False):
            return True
        try:
            name = (event.name or "").lower()
            suppress = False
            actions = []
            with self._lock:
                if self.dictate_tracker is not None:
                    action, sup = self.dictate_tracker.feed(
                        name, event.event_type)
                    suppress = suppress or sup
                    if action:
                        actions.append(("dictate", action))
                if self.language_tracker is not None:
                    action, sup = self.language_tracker.feed(
                        name, event.event_type)
                    suppress = suppress or sup
                    if action == "press":
                        actions.append(("language", action))
                self._sync_timer()
            for kind, action in actions:
                log.info("hotkey %s %s", kind, action)
                if kind == "dictate" and action == "press":
                    self.on_dictate_press()
                elif kind == "dictate" and action == "release":
                    self.on_dictate_release()
                elif kind == "language":
                    self.on_language()
            return not suppress
        except Exception:
            log.exception("hotkey hook error")
            return True

    def stop(self) -> None:
        with self._lock:
            self._cancel_timer()
            for tracker in (self.dictate_tracker, self.language_tracker):
                if tracker is not None:
                    tracker.reset()
        if self._hook is not None:
            try:
                import keyboard

                keyboard.unhook(self._hook)
            except Exception:
                pass
            self._hook = None

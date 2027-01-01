"""Unit tests: cleanup, code-switch, hotkey logic, settings, history."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.cleanup import clean_text
from app.codeswitch import (
    apply_dictionary, dual_model_replace, parse_user_pairs, phonetic_match,
)
from app.config import Settings, Store
from app.capture_health import CaptureHealth
from app.hotkeys import ComboTracker, TapHoldMachine, format_hotkey, parse_hotkey


# -- cleanup ---------------------------------------------------------------
def test_english_caps_and_punct():
    assert clean_text("hello world i am ready", "en") == "Hello world I am ready."


def test_bangla_danda():
    assert clean_text("আমি আজকে যাব", "bn") == "আমি আজকে যাব।"


def test_bangla_keeps_question():
    assert clean_text("তুমি কি যাবে?", "bn") == "তুমি কি যাবে?"


def test_filler_removed_en():
    assert clean_text("um i think uh it works", "en") == "I think it works."


def test_filler_removed_bn():
    out = clean_text("মানে আমি আসলে আজকে যাব", "bn")
    assert "মানে" not in out and "আসলে" not in out


def test_brand_correction():
    assert "Rainfall Media" in clean_text("rain fall media team", "en")
    assert "Scalventure" in clean_text("scale venture account", "en")


def test_punctuation_off():
    assert clean_text("hello world", "en", punctuation=False) == "Hello world"


def test_empty():
    assert clean_text("", "bn") == ""
    assert clean_text("   ", "en") == ""


# -- code-switch dictionary + suffixes (20+ cases) --------------------------
CASES = [
    ("আমি আজকে মিটিংয়ে যাব", "আমি আজকে meeting-এ যাব"),
    ("মিটিংয়ের পরে যাব", "meeting-এর পরে যাব"),
    ("মিটিংয়েতে সবাই আসবে", "meeting-এতে সবাই আসবে"),
    ("মিটিং-য়ে ক্লায়েন্ট আসবে", "meeting-এ client আসবে"),
    ("পেজয়ে পোস্ট দাও", "page-এ post দাও"),
    ("পেজে পোস্ট দাও", "page-এ post দাও"),
    ("ভিডিওয়ো আপলোড হবে", "video-ও upload হবে"),
    ("ক্লায়েন্টের সাথে কথা বলব", "client-এর সাথে কথা বলব"),
    ("প্রজেক্টটা রেডি", "project-টা ready"),
    ("ভিডিওটা আপলোড করো", "video-টা upload করো"),
    ("রিপোর্টটা পাঠাও", "report-টা পাঠাও"),
    ("ফেসবুক পেজে পোস্ট দাও", "Facebook page-এ post দাও"),
    ("ইউটিউব চ্যানেলে ভিডিও আপলোড হবে", "YouTube channel-এ video upload হবে"),
    ("ক্যাম্পেইনের বাজেট ঠিক করো", "campaign-এর budget ঠিক করো"),
    ("মার্কেটিং টিম মিটিং করবে", "marketing team meeting করবে"),
    ("ওয়েবসাইটটা আপডেট করো", "website-টা update করো"),
    ("অ্যাপটা ডাউনলোড করো", "app-টা download করো"),
    ("ইমেইলটা চেক করো", "email-টা check করো"),
    ("পাসওয়ার্ডটা বদলাও", "password-টা বদলাও"),
    ("কাস্টমারকে মেসেজ দাও", "customer-কে message দাও"),
    ("অর্ডারগুলো ডেলিভারি হবে", "order-গুলো delivery হবে"),
    ("কমেন্টগুলোতে রিপ্লাই দাও", "comment-গুলোতে রিপ্লাই দাও"),
    ("থাম্বনেইলটা ডিজাইন করো", "thumbnail-টা design করো"),
    ("স্ক্রিপ্টটা ফাইনাল করো", "script-টা final করো"),
    ("ড্যাশবোর্ডে অ্যানালিটিক্স দেখো", "dashboard-এ analytics দেখো"),
    ("ল্যাপটপটা অফিসে আছে", "laptop-টা office-এ আছে"),
    ("মিটিং-এ ক্লায়েন্ট আসবে", "meeting-এ client আসবে"),
    ("ভিডিও দিয়ে প্রমোশন হবে", "video দিয়ে promotion হবে"),
    ("টাকা বাংলা স্কুল", "টাকা বাংলা স্কুল"),  # loanwords stay Bangla
    ("আমি আজকে মিটিংয়ে ক্লায়েন্টের সাথে প্রজেক্ট রিপোর্ট নিয়ে কথা বলব",
     "আমি আজকে meeting-এ client-এর সাথে project report নিয়ে কথা বলব"),
]


def test_codeswitch_cases():
    for raw, expected in CASES:
        assert apply_dictionary(raw) == expected, raw


def test_user_pairs():
    pairs = parse_user_pairs(["জমজম = Zam Zam", "Rainfall Media"])
    assert pairs == {"জমজম": "Zam Zam"}
    assert apply_dictionary("জমজম অফিস", pairs) == "Zam Zam office"


def test_phonetic_match():
    assert phonetic_match("কম্পিউটার", "computer")
    assert phonetic_match("মিটিং", "meeting")
    assert not phonetic_match("আজকে", "meeting")


class W:
    def __init__(self, text, start, end):
        self.text, self.start, self.end = text, start, end


def test_dual_model_replace_known_word():
    bn = [W("আমি", 0.0, 0.4), W("স্প্রেডশিট", 0.4, 1.2), W("দেখব", 1.2, 1.7)]
    en = [W("spreadsheet", 0.4, 1.2)]
    text, reps = dual_model_replace(bn, en)
    # spreadsheet is not in dictionary; phonetic match must accept it
    assert "spreadsheet" in text and reps


def test_dual_model_protects_bangla():
    bn = [W("আমি", 0.0, 0.4), W("আজকে", 0.4, 0.9), W("যাব", 0.9, 1.3)]
    en = [W("meeting", 0.4, 0.9), W("client", 0.9, 1.3)]
    text, reps = dual_model_replace(bn, en)
    assert text == "আমি আজকে যাব" and reps == []


def test_dual_model_rejects_garble():
    bn = [W("বাজার", 0.0, 0.6), W("গেলাম", 0.6, 1.1)]
    en = [W("zebra", 0.0, 0.6), W("quantum", 0.6, 1.1)]
    text, reps = dual_model_replace(bn, en)
    assert text == "বাজার গেলাম" and reps == []


# -- hotkey logic -------------------------------------------------------------
def test_parse_hotkey():
    assert parse_hotkey("ctrl+windows") == ["ctrl", "windows"]
    assert parse_hotkey("Ctrl+Win") == ["ctrl", "windows"]
    assert parse_hotkey("f9") == ["f9"]
    assert format_hotkey("ctrl+windows") == "Ctrl+Win"
    for bad in ["", "ctrl+banana", "  "]:
        try:
            parse_hotkey(bad)
            raise AssertionError(bad)
        except ValueError:
            pass


def test_combo_ctrl_win_only_together():
    replays = []
    tracker = ComboTracker(
        "ctrl+windows", replay=lambda n, e: replays.append((n, e)))
    # Win alone: buffered+suppressed, tap replayed so Start still opens.
    assert tracker.feed("left windows", "down", now=0.0) == (None, True)
    assert tracker.feed("left windows", "up", now=0.1) == (None, True)
    assert replays == [("left windows", "down"), ("left windows", "up")]
    assert tracker.feed("left ctrl", "down", now=1.0) == (None, False)
    assert tracker.feed("left windows", "down", now=1.1) == ("press", True)
    assert tracker.feed("left windows", "down", now=1.2) == (None, True)
    assert tracker.feed("left windows", "up", now=2.0) == ("release", True)
    assert tracker.feed("left ctrl", "up", now=2.1) == (None, False)


def test_combo_win_first_then_ctrl():
    replays = []
    tracker = ComboTracker(
        "ctrl+windows", replay=lambda n, e: replays.append((n, e)))
    assert tracker.feed("right windows", "down", now=0.0) == (None, True)
    assert tracker.feed("right ctrl", "down", now=0.1) == ("press", True)
    assert tracker.feed("right ctrl", "up", now=1.0) == ("release", True)
    assert tracker.feed("right windows", "up", now=1.1) == (None, True)
    assert replays == []  # Windows key never reached Windows/FxSound


def test_smart_tap_toggles():
    m = TapHoldMachine("smart")
    assert m.press(0.0) == "start"
    assert m.release(0.2) is None       # short tap: stays recording
    assert m.recording
    assert m.press(5.0) == "stop"       # second tap stops
    assert m.release(5.2) is None
    assert not m.recording


def test_smart_hold_push_to_talk():
    m = TapHoldMachine("smart")
    assert m.press(0.0) == "start"
    assert m.press(0.3) is None         # repeat debounced
    assert m.release(2.5) == "stop"     # long hold release stops
    assert not m.recording


def test_toggle_and_hold_modes():
    m = TapHoldMachine("toggle")
    assert m.press(0.0) == "start"
    assert m.release(2.0) is None
    assert m.press(3.0) == "stop"
    m = TapHoldMachine("hold")
    assert m.press(0.0) == "start"
    assert m.release(0.2) == "stop"


# -- settings + history ---------------------------------------------------------
def test_settings_defaults():
    s = Settings()
    assert s.hotkey == "ctrl+windows"
    assert s.mode == "smart"
    assert s.language == "bn"
    assert s.code_switch is True and s.dual_model is True


def test_store_roundtrip_and_history_cap(tmp_path):
    store = Store(tmp_path)
    store.settings.language = "en"
    store.save_settings()
    again = Store(tmp_path)
    assert again.settings.language == "en"
    for i in range(60):
        again.add_history(f"text {i}", "bn")
    assert len(again.history) == 50
    assert again.history[0]["text"] == "text 59"
    again.clear_history()
    assert Store(tmp_path).history == []


# -- JK Voice rebrand -----------------------------------------------------------
def test_jk_voice_identity_and_defaults():
    from app import APP_NAME, __version__

    assert APP_NAME == "JK Voice"
    assert __version__ == "1.0.1"
    s = Settings().validate()
    assert "JK Voice" in s.dictionary
    assert s.welcomed is False


def test_jk_voice_brand_codeswitch():
    assert apply_dictionary("জে কে ভয়েস অ্যাপটা") == "JK Voice app-টা"


def test_old_folder_migration(tmp_path, monkeypatch):
    import json

    from app import config

    old = tmp_path / "KataDictate"  # pre-rebrand folder name
    old.mkdir()
    (old / "settings.json").write_text(
        json.dumps({"language": "en", "welcomed": True}), encoding="utf-8")
    (old / "history.json").write_text(
        json.dumps([{"text": "purano lekha", "language": "bn",
                     "time": "2027-01-01T10:00:00"}]), encoding="utf-8")
    monkeypatch.setattr(config, "_base_dir", lambda: tmp_path)
    monkeypatch.delenv("JK_VOICE_HOME", raising=False)
    monkeypatch.delenv("KATA_DICTATE_HOME", raising=False)
    store = Store(config.app_data_dir())
    assert store.folder.name == "JKVoice"
    assert store.settings.language == "en"
    assert store.settings.welcomed is True
    assert store.history[0]["text"] == "purano lekha"


# -- v1.0.1 hotkey flicker / Win-first simulation ----------------------------
class Sim:
    """ComboTracker + TapHoldMachine with fake clock and recorded output."""

    def __init__(self, hotkey="ctrl+windows", mode="smart"):
        self.replays = []
        self.tracker = ComboTracker(
            hotkey, replay=lambda n, e: self.replays.append((n, e)))
        self.machine = TapHoldMachine(mode)
        self.actions = []
        self.suppressed = []

    def feed(self, name, event_type, now):
        action, suppress = self.tracker.feed(name, event_type, now=now)
        self.suppressed.append(suppress)
        if action == "press":
            result = self.machine.press(now)
            if result:
                self.actions.append(result)
        elif action == "release":
            result = self.machine.release(now)
            if result:
                self.actions.append(result)
        return action, suppress


def test_sim_win_first_hold_repeats_partial_cycle_no_flicker():
    sim = Sim()
    assert sim.feed("left windows", "down", 0.0) == (None, True)
    assert sim.feed("left ctrl", "down", 0.1) == ("press", True)
    for i in range(60):  # auto-repeat storm while held 3s
        sim.feed("left windows", "down", 0.2 + i * 0.04)
        sim.feed("left ctrl", "down", 0.2 + i * 0.04)
    assert sim.actions == ["start"]
    sim.feed("left ctrl", "up", 3.0)          # release one key
    sim.feed("left ctrl", "down", 3.1)        # re-press, Win still held
    sim.feed("left ctrl", "up", 3.2)
    sim.feed("left windows", "up", 3.3)       # full release
    assert sim.actions == ["start", "stop"]
    assert sim.replays == []


def test_sim_ctrl_first_hold_repeats():
    sim = Sim()
    sim.feed("left ctrl", "down", 0.0)
    sim.feed("left windows", "down", 0.1)
    for i in range(60):
        sim.feed("left ctrl", "down", 0.2 + i * 0.04)
        sim.feed("left windows", "down", 0.2 + i * 0.04)
    sim.feed("left windows", "up", 3.0)
    sim.feed("left ctrl", "up", 3.1)
    assert sim.actions == ["start", "stop"]
    assert sim.replays == []


def test_sim_short_tap_twice_toggles():
    sim = Sim()
    sim.feed("left windows", "down", 0.0)
    sim.feed("left ctrl", "down", 0.05)
    sim.feed("left ctrl", "up", 0.15)
    sim.feed("left windows", "up", 0.16)
    assert sim.actions == ["start"] and sim.machine.recording
    sim.feed("left ctrl", "down", 5.0)
    sim.feed("left windows", "down", 5.05)
    sim.feed("left windows", "up", 5.15)
    sim.feed("left ctrl", "up", 5.16)
    assert sim.actions == ["start", "stop"] and not sim.machine.recording


def test_sim_win_alone_tap_replays():
    sim = Sim()
    sim.feed("left windows", "down", 0.0)
    sim.feed("left windows", "up", 0.12)
    assert sim.actions == []
    assert sim.replays == [("left windows", "down"), ("left windows", "up")]


def test_sim_win_e_shortcut_passes():
    sim = Sim()
    assert sim.feed("left windows", "down", 0.0) == (None, True)
    assert sim.feed("e", "down", 0.1) == (None, False)  # E passes through
    assert sim.replays == [("left windows", "down")]
    assert sim.feed("e", "up", 0.3) == (None, False)
    assert sim.feed("left windows", "up", 0.4) == (None, False)
    assert sim.actions == []


def test_sim_win_held_alone_beyond_grace_replays():
    sim = Sim()
    sim.feed("left windows", "down", 0.0)
    assert sim.tracker.expire(now=0.2) is False
    assert sim.tracker.expire(now=0.35) is True
    assert sim.replays == [("left windows", "down")]
    assert sim.feed("left windows", "up", 1.0) == (None, False)
    assert sim.actions == []


def test_sim_rapid_partial_cycles_x10():
    sim = Sim()
    sim.feed("left windows", "down", 0.0)
    sim.feed("left ctrl", "down", 0.05)
    t = 1.0
    for _ in range(10):
        sim.feed("left ctrl", "up", t)
        sim.feed("left ctrl", "down", t + 0.05)
        t += 0.1
    sim.feed("left ctrl", "up", t)
    sim.feed("left windows", "up", t + 0.05)
    assert sim.actions == ["start", "stop"]
    assert sim.replays == []


def test_sim_language_hotkey_once_per_press():
    sim = Sim(hotkey="ctrl+shift+l")
    presses = []
    for name, ev, now in [
            ("left ctrl", "down", 0.0), ("left shift", "down", 0.05),
            ("l", "down", 0.1), ("l", "down", 0.2), ("l", "down", 0.3),
            ("l", "up", 0.4), ("l", "down", 0.5),  # partial re-press
            ("left shift", "up", 0.6), ("left ctrl", "up", 0.7),
            ("l", "up", 0.8)]:
        action, _ = sim.tracker.feed(name, ev, now=now)
        if action == "press":
            presses.append(now)
    assert presses == [0.1]


# -- capture health ------------------------------------------------------------
def test_capture_health_no_frames_error():
    health = CaptureHealth(started_at=0.0)
    assert health.state(0.5) == "ok"
    assert health.state(1.0) == "error"
    assert health.state(3.0) == "error"


def test_capture_health_silent_frames_warning_then_recovery():
    health = CaptureHealth(started_at=0.0)
    for i in range(30):
        health.frame(i * 0.1, rms=0.0001)  # frames, near silence
    assert health.state(2.4) == "ok"
    assert health.state(2.6) == "warning"
    health.frame(2.7, rms=0.05)            # voice returns
    assert health.state(2.7) == "ok"
    assert health.state(4.0) == "ok"       # short pause, no warning
    assert health.state(5.3) == "warning"


def test_capture_health_voice_ok_and_stream_error():
    health = CaptureHealth(started_at=0.0)
    health.frame(0.1, rms=0.04)
    health.frame(0.2, rms=0.03)
    assert health.state(0.2) == "ok"
    health.stream_error()
    assert health.state(0.3) == "error"

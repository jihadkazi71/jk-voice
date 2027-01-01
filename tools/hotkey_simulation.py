"""Standalone hotkey simulation: exact user sequences, fake clock.

Run: python tools/hotkey_simulation.py
Prints one line per sequence with start/stop counts and replays.
Exit code 0 only if every sequence matches the expected result.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.hotkeys import ComboTracker, TapHoldMachine  # noqa: E402


class Sim:
    def __init__(self, hotkey="ctrl+windows"):
        self.replays = []
        self.tracker = ComboTracker(
            hotkey, replay=lambda n, e: self.replays.append((n, e)))
        self.machine = TapHoldMachine("smart")
        self.actions = []

    def feed(self, name, event_type, now):
        action, suppress = self.tracker.feed(name, event_type, now=now)
        if action == "press":
            result = self.machine.press(now)
            if result:
                self.actions.append(result)
        elif action == "release":
            result = self.machine.release(now)
            if result:
                self.actions.append(result)
        return action, suppress


def run(name, steps, expected_actions, expected_replays):
    sim = Sim()
    for step in steps:
        if step[0] == "expire":
            sim.tracker.expire(now=step[1])
        else:
            sim.feed(step[0], step[1], step[2])
    ok = sim.actions == expected_actions and sim.replays == expected_replays
    print(f"{'PASS' if ok else 'FAIL'}  {name}: actions={sim.actions} "
          f"replays={sim.replays}")
    return ok


def main() -> int:
    results = []
    repeats = []
    for i in range(60):
        repeats.append(("left windows", "down", 0.2 + i * 0.04))
        repeats.append(("left ctrl", "down", 0.2 + i * 0.04))
    results.append(run(
        "Win first, hold 3s, 60 repeats, partial re-press",
        [("left windows", "down", 0.0), ("left ctrl", "down", 0.1)]
        + repeats
        + [("left ctrl", "up", 3.0), ("left ctrl", "down", 3.1),
           ("left ctrl", "up", 3.2), ("left windows", "up", 3.3)],
        ["start", "stop"], []))
    results.append(run(
        "Ctrl first, hold 3s, 60 repeats",
        [("left ctrl", "down", 0.0), ("left windows", "down", 0.1)]
        + repeats
        + [("left windows", "up", 3.0), ("left ctrl", "up", 3.1)],
        ["start", "stop"], []))
    results.append(run(
        "Short tap, tap again (toggle)",
        [("left windows", "down", 0.0), ("left ctrl", "down", 0.05),
         ("left ctrl", "up", 0.15), ("left windows", "up", 0.16),
         ("left ctrl", "down", 5.0), ("left windows", "down", 5.05),
         ("left windows", "up", 5.15), ("left ctrl", "up", 5.16)],
        ["start", "stop"], []))
    results.append(run(
        "Win alone tap (Start menu)",
        [("left windows", "down", 0.0), ("left windows", "up", 0.12)],
        [], [("left windows", "down"), ("left windows", "up")]))
    results.append(run(
        "Win+E shortcut",
        [("left windows", "down", 0.0), ("e", "down", 0.1),
         ("e", "up", 0.3), ("left windows", "up", 0.4)],
        [], [("left windows", "down")]))
    results.append(run(
        "Win held alone beyond grace",
        [("left windows", "down", 0.0), ("expire", 0.35),
         ("left windows", "up", 1.0)],
        [], [("left windows", "down")]))
    cycles = [("left windows", "down", 0.0), ("left ctrl", "down", 0.05)]
    t = 1.0
    for _ in range(10):
        cycles.append(("left ctrl", "up", t))
        cycles.append(("left ctrl", "down", t + 0.05))
        t += 0.1
    cycles += [("left ctrl", "up", t), ("left windows", "up", t + 0.05)]
    results.append(run(
        "Rapid partial release/re-press x10", cycles,
        ["start", "stop"], []))
    print(f"\n{sum(results)}/{len(results)} sequences PASS")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())

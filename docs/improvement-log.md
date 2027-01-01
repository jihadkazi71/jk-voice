# JK Voice improvement log

Keep/kill record for fixes and features. KEEP means shipped and
verified by tests or simulation; KILL means tried or considered and
rejected with a reason. No entry without evidence.

## v1.0.3 (1 Jan 2027)

### P0 reliability

- KEEP mic always closes: session run wrapped, recorder.stop() in
  finally, stop-before-start race closed with a _stopped flag and a
  single end marker. Engine error can no longer leave the mic open.
- KEEP exactly one done/error per session: post-streaming exceptions
  (cleanup, final pass) emit session_error instead of wedging the
  processing flag. Session ids make stale results ignorable.
- KEEP processing watchdog (5 min): a thread that never returns
  resets state so the next hotkey press works.
- KEEP quit joins the session thread (3s bound) before engine close.

### P1 fixes

- KEEP info/error pill queue: side notices never kill the recording
  indicator; they show after the pill finishes. Language switch
  mid-recording updates the badge only.
- KEEP model-ready no longer overwrites warning/capture-error pill.
- KEEP loading pill shows the elapsed timer from recording start.
- KEEP warning/capture-error pill re-shows after a hide.
- KEEP pill click-through (WA_TransparentForMouseEvents).
- KEEP pill placement only on show; partial text resizes around the
  same center instead of re-placing on every update.
- KEEP capture stall detection: frames stopping for over 2s
  mid-session is an error and auto-stops the session. Audio callback
  exceptions feed capture health instead of dying silently.
- KEEP 10 minute max dictation with auto stop.
- KEEP paste waits for Ctrl/Win/Shift/Alt release first (Ctrl+Win+V
  clipboard-history trap), and the previous clipboard is restored
  with full mime data so a copied image survives a paste. If the
  snapshot fails, it logs a warning instead of pretending.
- KEEP single-instance listen result checked with one retry.
- KEEP autostart verify + repair: stale Run path rewritten, missing
  entry restored, installer-created entry adopted.
- KEEP corrupt settings/history backed up to .bak before defaults;
  settings validation is type-safe against hand-edited JSON.
- KEEP log privacy: dictated text is never logged, length only.
- KEEP setup_logging fallback: unwritable log folder cannot block
  startup.
- KEEP hotkey validation: single letter, single Ctrl/Win, duplicate
  keys and shadowing pairs rejected in settings, config load and
  registration.
- KEEP language hotkey Windows-first grace expiry (both trackers).
- KEEP version_info filevers/prodvers synced to the release version.
- KEEP installer: MinVersion Windows 10, desktop shortcut checked,
  autostart unchecked by default, uninstall always deletes the Run
  value even if the app created it later.
- KILL auto-install updates: notify only. Silent self-update of an
  unsigned binary is a trust and safety problem; the user downloads
  from GitHub Releases.

### Features

- KEEP update check: GitHub Releases API, setting default on, once
  per day, notify once per version via tray + pill, silent offline.
- KEEP mic test button in Settings with live level bar, 10s auto
  stop, stops on page change, save and window close.
- KEEP history search, per-entry copy and delete, .txt export.
- KEEP dictionary import/export (.txt and .json), import merges
  without duplicates and waits for Save.
- KEEP run.py --version/--help/--selftest without importing Qt
  (app.main imported lazily only for a normal launch).

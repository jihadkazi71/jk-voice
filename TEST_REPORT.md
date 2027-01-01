# JK Voice test report (1 Jan 2027, Linux build machine)

Rebrand + redesign + EXE installer prep. The app was Kata Dictate
before; settings/history migrate automatically from the old folder.

## Unit tests
25 passed: cleanup (English caps/punctuation, Bangla danda, filler,
brand correction), code-switch dictionary + suffix handling (30 cases),
dual-model accept/protect/reject, hotkey parse, Ctrl+Win combo tracker
(Win alone never triggers, repeat debounce, suppress flag), smart
tap/hold machine, toggle/hold modes, settings defaults, history cap 50,
JK Voice identity/defaults, JK Voice brand code-switch, old-folder
settings/history migration.

## CLI
- `python run.py --version` prints `JK Voice 1.0.0`, exit 0.
- `python run.py --selftest` PASS imports/assets/config/codeswitch/
  cleanup/hotkeys, exit 0. No GUI, mic or model download. On Windows
  the same flags run against JKVoice.exe in CI and must exit 0.
  (Linux dev note: sounddevice PortAudio missing here only warns;
  the Windows wheel bundles PortAudio and CI enforces the import.)

## Real transcription (gTTS sample audio, 16 kHz mono, rerun after rebrand)
Models loaded in 1.8s (cached).

Mixed 1 (5.4s):
- FINAL: আমি আজকে meeting-এ client-এর সাথে project report নিয়ে কথা বলব।
- English words in English script: 4/4
- Latency: bn 0.80s (RTF 0.15), dual en check +0.29s, 14 stream events

Mixed 2 (8.8s):
- FINAL: video-টা YouTube-এ upload করে Facebook page-এ share করব
  campaign-এর budget আর thumbnail ready আছে।
- English words in English script: 10/10
- Latency: bn 0.79s (RTF 0.09), dual en check +0.29s, 16 stream events

English (5.8s):
- FINAL: identical to spoken text, latency 0.17s (RTF 0.03)

## UI
Headless Qt smoke OK. Screenshots in screenshots/: jk-settings-*.png
(all 6 sidebar pages), jk-welcome.png (first-run card),
jk-pill-recording/processing/done.png. Design checked visually:
deep ink charcoal, burnt orange/coral, JK logo, toggle switches,
key-cap chips, history copy buttons, no overlap or truncation seen.

## Windows packaging (prepared, builds on GitHub Actions)
- JKVoice.spec: PyInstaller one-dir windowed, JK icon, version resource
  (JK Voice 1.0.0, publisher MD Jihad Kazi), pytinyasr + PortAudio +
  PySide6 plugins collected.
- installer/JKVoice.iss: Inno Setup, per-user install (no admin),
  desktop shortcut + autostart tasks, wizard images, launch after
  install, uninstaller.
- .github/workflows/build-windows.yml: push to main / tag v* / manual
  runs unit tests, source selftest, PyInstaller build, bundled-file
  checks, JKVoice.exe --version/--selftest smoke, Inno Setup install,
  JK-Voice-Setup.exe + JK-Voice-Portable.zip + SHA256, artifacts, and
  an idempotent GitHub Release (v1.0.0 or the pushed tag). Repository
  is private, so the release is owner-only after GitHub login.
- Install.bat fallback kept and rebranded (portable Python route).

## Not tested here (needs the Actions run + real Windows PC)
- The .exe and installer are NOT built yet. They build on the first
  GitHub Actions run after the private repo is created and pushed.
- Installer first run, Ctrl+Win hook + Start menu suppression, paste
  into real apps, microphone capture, tray icon on Windows.
- Sample audio is gTTS, not the user's voice.

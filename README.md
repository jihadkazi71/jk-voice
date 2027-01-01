# JK Voice

Version 1.0.3

Bangla + English voice dictation, Wispr Flow style, kintu **100% local**.
Telegram TinyASR engine diye chole. Kono cloud nai, kono API key nai,
kono masik khorcha nai. Tomar voice PC-r baire jay na.

![JK Voice settings](screenshots/jk-settings-general.png)

## Download ar install (Windows)

**Note:** Ei repository ar release **private**. Download korte hole
nijer GitHub account-e login kore thakte hobe, onno keu download
korte parbe na.

1. GitHub repo-r **Releases** page-e jao (login kora thaka lagbe).
2. **JK-Voice-Setup.exe** download kore double-click koro.
3. Install wizard-e Desktop shortcut ar Windows start-e auto chalu
   hobe kina select koro. Admin permission lagbe na, per-user install.
4. Install sesh hole JK Voice nijei chalu hobe, welcome card dekhabe.
   Prothombar Bangla + English voice model download hobe (pray 70 MB),
   tarpor puropuri offline chole.

Portable version chaile **JK-Voice-Portable.zip** extract kore
`JKVoice.exe` chalao, install lagbe na.

Python age theke install thaka lagbe na. Uninstall: Windows Settings >
Apps > JK Voice. Settings ar history `%APPDATA%\JKVoice`-e theke jay,
tai abar install korle ager setup-i fire ashe.

Fallback (exe na thakle): source zip extract kore **Install.bat**
double-click korle portable Python diye setup hoye jay.

## Babohar

- **Ctrl+Windows** press koro, bolo, abar **Ctrl+Windows** press koro.
  Lekha cursor jekhane ache sekhane paste hoye jabe.
- Chaile **hold** koreo bolte paro: Ctrl+Win dhore bolo, chharlei paste.
  Short tap = start/stop toggle, lomba hold = push-to-talk. Dutoi chole.
- Press order matter kore na (v1.0.1 theke): age Windows key dhore
  tarpor Ctrl press korleo Start menu ba FxSound khulbe na. Shudhu
  Windows key tap korle Start menu ager motoi khulbe, Win+E type
  shortcut-o kaj korbe.
- Recording cholar somoy screen-er niche boro pill ta sobsomoy
  dekhabe (v1.0.2 theke fade bug fix): lal dot pulse korbe, waveform
  spike tomar asol voice level-e norbe, pashe elapsed timer (00:05)
  cholbe, tray icon-eo lal recording dot asbe, ar start/stop-e halka
  beep bajbe (Settings-e off kora jay). Mic theke sound na ashle
  pill-e lal error dekhabe ("Mic theke sound ashche na"), ar sound
  khub kom hole holud warning dekhabe. Mane capture hocche kina
  sobsomoy bojha jabe.
- Bolte bolte screen-er niche JK Voice pill-e live lekha, waveform ar
  language badge (বাংলা / EN) dekhabe.
- **Language bodlano:** Ctrl+Shift+L, othoba tray icon-e right-click
  kore বাংলা / English.
- **Bangla bakke English word:** Bangla bolte bolte "meeting, client,
  project report" bolle ogulo English script-ei likhbe:
  `আমি আজকে meeting-এ client-এর সাথে project report নিয়ে কথা বলব।`
  Settings-e "English word English-ei likhbe" option default on.
  "Smart mixed mode" on thakle English model diye final check hoy,
  accuracy bare, ektu somoy beshi lage.

## Settings

Tray icon (ghori-r pashe, JK logo) double-click ba right-click > Settings.
Sidebar-e page vag kora: General, Hotkey, Language, Dictionary,
History, About.

- Hotkey bodlano jay (jemon `ctrl+space`, `f9`, `ctrl+shift+d`),
  key-cap chip-e dekhabe.
- Mode: Smart / Toggle / Hold.
- Microphone select.
- Lekha kivabe bosbe: auto paste (Ctrl+V) / type kore / shudhu clipboard.
- Punctuation, filler word (মানে, আসলে, um, uh) bad deya.
- Dictionary: brand name (JK Voice, Rainfall Media, Scalventure) proti
  line-e ekta. Bangla uchcharon theke English chaile: `মিটিং = meeting`
  evabe lekho.
- History page-e shesh 50-ta dictation, search, Copy, single Delete,
  ar .txt export.
- Dictionary .txt / .json import-export.
- General page-e mic test button: live level bar-e mic thik ache kina
  dekha jay.
- Notun version ashle notification (Settings > General-e off kora jay):
  dine ekbar GitHub Releases check hoy, shudhu janay, nije install kore
  na. Offline thakle chupchap skip.
- Ekta dictation sorbochcho 10 minute, tarpor auto stop + paste.

Settings thake `%APPDATA%\JKVoice\settings.json`-e, history o sekhanei.
Log: `%APPDATA%\JKVoice\jk-voice.log`.

## Smart punctuation ar correction skill

- Question korle **?**, statement-e **।** ba **.**, exclamation-e **!**,
  clause-e comma, lomba dictation-e pause onujayi sentence vag.
  "তুমি কি আজকে office-এ যাবা?" ar "আমি আজকে meeting-এ যাব।"
  Rules: [docs/punctuation-skill.md](docs/punctuation-skill.md)
- Context bujhe vul word thik kore: "দাঁড়াইয়া use করা হয় নাই" ->
  "দাঁড়ি use করা হয় নাই", "কোনো বয়স ছিল না" -> "কোনো উপায় ছিল না",
  kintu "সে দাঁড়াইয়া আছে" thik thake.
  Rules: [docs/correction-skill.md](docs/correction-skill.md)
- 68-ta example sentence regression test hisebe chole:
  [docs/examples.md](docs/examples.md)
- Sob local ar free. Kono cloud API nai, API key lage na.

## Problem hole

- **Mic kaj kore na:** Windows Settings > Privacy & security > Microphone
  > "Let desktop apps access your microphone" on koro. Settings window-e
  sothik microphone select korecho kina dekho.
- **Ctrl+Win dhorle pill ashe-jay / FxSound khule (v1.0.0 bug):**
  v1.0.1-e fix hoyeche. **Indicator dekhay na (v1.0.1 bug):** pill
  fade-in sesh holei lukiye jeto, v1.0.2-e fix. Release page theke
  notun JK-Voice-Setup.exe download kore abar install koro, settings
  theke jabe.
- **Pill-e lal error "Mic theke sound ashche na":** Mic theke kono
  audio ashche na. Settings window-e sothik microphone select koro,
  Windows mic privacy on ache kina dekho, onno app mic dhore rekheche
  kina dekho.
- **Hotkey kaj kore na:** Onno app eki hotkey dhore rekheche kina dekho
  (Wispr Flow chalu thakle bondho koro). Settings theke hotkey bodle dao.
- **Admin app-e paste hoy na:** Windows niyom: normal app admin (Run as
  administrator) window-te paste korte pare na. JK Voice-keo admin
  hisebe chalale hobe, na hole clipboard mode use koro.
- **Antivirus / SmartScreen sotorko kore:** Global hotkey shunte keyboard
  hook lage, ar installer code-signed na, tai Windows prothombar
  "More info > Run anyway" chaite pare. App ta local, voice ba lekha
  kothao pathay na.
- **Prothom dictation slow:** Model prothombar load hoy. Erpor memory-tei
  thake, fast hobe.

## Developer note

- Engine: pytinyasr 0.1.0 (Telegram TinyASR, Apache 2.0), Bangla pack
  `bn`, English pack `en-es-it-pt`, 16 kHz mono, CPU-tei chole.
- Code: `app/` folder. Test: `python -m pytest tests/ -q`
- Self-test (GUI/mic chara): `python run.py --selftest`,
  version: `python run.py --version`
- Windows build: GitHub Actions workflow
  `.github/workflows/build-windows.yml` push holei windows-latest-e
  PyInstaller diye `JKVoice.exe`, Inno Setup diye
  `JK-Voice-Setup.exe` ar portable zip baniye Release-e publish kore.
  Local Windows-e banate chaile `build_exe.bat` chalao.
- Logo/icon: `python tools/make_icon.py` (Pillow lage, dev-only).

## Privacy

JK Voice is 100% local. Voice, text and settings never leave your computer.
Network use: the one-time download of the open source TinyASR Bangla and
English models on first run, plus an optional once-a-day check of the
public GitHub Releases page to notify about a new version (Settings >
General, can be turned off; nothing about you is sent). No account, no
telemetry, no ads.

## Code signing policy

Free code signing provided by SignPath.io, certificate by SignPath Foundation.

Windows releases of JK Voice are built from this public repository by GitHub
Actions and signed through SignPath Foundation so Windows can verify the
publisher. Only binaries built from this source code are signed, and every
release is approved manually by the maintainer, MD Jihad Kazi.

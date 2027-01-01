; JK Voice installer (Inno Setup 6)
; Per-user install, no admin needed. Build after PyInstaller:
;   ISCC.exe installer\JKVoice.iss
; Output: installer\output\JK-Voice-Setup.exe

#define MyAppName "JK Voice"
#define MyAppVersion "1.0.3"
#define MyAppPublisher "MD Jihad Kazi"
#define MyAppExeName "JKVoice.exe"

[Setup]
AppId={{01E52211-279D-462B-BF43-F9D9B3D142CC}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppComments=Bangla + English dictation, 100% local. Ctrl+Windows press kore bolo.
VersionInfoVersion={#MyAppVersion}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=JK Voice Setup
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
DefaultDirName={localappdata}\Programs\JK Voice
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
MinVersion=10.0
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=output
OutputBaseFilename=JK-Voice-Setup
SetupIconFile=..\assets\jk-voice.ico
WizardImageFile=..\assets\wizard-large.bmp
WizardSmallImageFile=..\assets\wizard-small.bmp
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Desktop-e shortcut banabe"; GroupDescription: "Shortcut:"
Name: "autostart"; Description: "Windows start hole JK Voice auto chalu hobe"; GroupDescription: "Startup:"; Flags: unchecked

[Files]
Source: "..\dist\JKVoice\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
; Autostart (same value the app itself manages in Settings)
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "JKVoice"; ValueData: """{app}\{#MyAppExeName}"""; Flags: uninsdeletevalue; Tasks: autostart
; Clean up the pre-rebrand autostart entry if it exists
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "KataDictate"; Flags: deletevalue dontcreatekey

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "JK Voice ekhon chalu koro"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Settings and history in %APPDATA%\JKVoice are kept on purpose,
; so reinstalling restores the same setup.
Type: files; Name: "{app}\*.log"

[Code]
// Always remove the autostart Run value on uninstall, even if the
// value was created later from inside the app (not by this installer).
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
    RegDeleteValue(HKCU,
      'Software\Microsoft\Windows\CurrentVersion\Run', 'JKVoice');
end;

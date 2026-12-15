; RunePilot Inno Setup Script — compiles the single downloadable RunePilotSetup.exe
; Supports Windows 10 & Windows 11 64-bit, offline-first bundled runtime, no admin required,
; Start Menu & Desktop shortcuts, Windows Apps & Features registration, proper uninstaller,
; and preserves %APPDATA%\RunePilot user data on upgrade or reinstall.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

#define AppName "PilotCore"
#define AppDataName "RunePilot"
#define AppPublisher "PilotCore"
#define AppExeName "PilotCore.exe"
#define AppId "{{B9B2C52E-4C4E-4F31-9B18-8E3B9A4A77D1}"

[Setup]
AppId={#AppId}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist\installer
OutputBaseFilename=PilotCoreSetup
SetupIconFile=..\runepilot\assets\runepilot.ico
UninstallDisplayIcon={app}\{#AppExeName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=yes
DisableDirPage=no
ShowLanguageDialog=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
; Bundle the complete PyInstaller output (Python runtime, PySide6, OpenCV, PilotCore.exe, PilotCoreUpdater.exe)
Source: "..\dist\PilotCore\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
; Ensure user data directories exist separately from installation files (preserve existing RunePilot data)
Name: "{userappdata}\{#AppDataName}"
Name: "{userappdata}\{#AppDataName}\server_profiles"
Name: "{userappdata}\{#AppDataName}\training_profiles"
Name: "{userappdata}\{#AppDataName}\calibration_images"
Name: "{localappdata}\{#AppDataName}\logs"
Name: "{localappdata}\{#AppDataName}\updates"
Name: "{localappdata}\{#AppDataName}\backups"
Name: "{localappdata}\{#AppDataName}\temp"

[InstallDelete]
; Clean up legacy desktop shortcuts when upgrading to PilotCore
Type: files; Name: "{autodesktop}\RunePilot.lnk"
Type: files; Name: "{autodesktop}\Pilot Core.lnk"

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch {#AppName} now"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Clean temporary files only — preserve user settings & profiles unless user removes them manually
Type: filesandordirs; Name: "{localappdata}\{#AppDataName}\temp"
Type: filesandordirs; Name: "{localappdata}\{#AppDataName}\updates"

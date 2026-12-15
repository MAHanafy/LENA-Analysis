#define AppName "ADELA"
#define AppVersion "3.3.0"
#define AppExe "ADELA.exe"

[Setup]
AppId={{B742D66A-621A-48DC-BE6A-5AD70DCE44DA}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\ADELA
DefaultGroupName=ADELA
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
MinVersion=10.0
OutputDir=output
OutputBaseFilename=ADELA-Setup-{#AppVersion}
UninstallDisplayName={#AppName}
UninstallDisplayIcon={app}\{#AppExe}
SetupIconFile=..\assets\anvurel.ico
VersionInfoVersion={#AppVersion}
VersionInfoProductName=ADELA
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked

[InstallDelete]
; Version 3.3.0 renamed the application from ANVUREL; remove the old program file and shortcuts on update.
Type: files; Name: "{app}\ANVUREL.exe"
Type: files; Name: "{autoprograms}\ANVUREL.lnk"
Type: files; Name: "{autodesktop}\ANVUREL.lnk"

[Files]
Source: "..\dist\ADELA\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "QUICK_START.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}\docs"; Flags: ignoreversion
Source: "..\docs\images\*"; DestDir: "{app}\docs\images"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\ADELA"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\ADELA"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Start ADELA"; Flags: postinstall nowait skipifsilent

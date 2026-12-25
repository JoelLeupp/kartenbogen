; Inno Setup recipe. Installs for the current user, so no administrator is needed.
#ifndef AppVersion
  #error Pass the version with /DAppVersion=x.y.z
#endif

[Setup]
AppId={{6D0C1B0E-3B0B-4C39-9C5E-5E9D1A4F7A21}
AppName=Kartenbogen
AppVersion={#AppVersion}
AppPublisher=Joel Leupp
AppPublisherURL=https://github.com/JoelLeupp/kartenbogen
DefaultDirName={autopf}\Kartenbogen
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=Kartenbogen-{#AppVersion}-Windows-Setup
SetupIconFile=..\build\icons\app.ico
UninstallDisplayIcon={app}\Kartenbogen.exe
WizardStyle=modern

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\kartenbogen\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Kartenbogen"; Filename: "{app}\Kartenbogen.exe"
Name: "{autodesktop}\Kartenbogen"; Filename: "{app}\Kartenbogen.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Kartenbogen.exe"; Description: "{cm:LaunchProgram,Kartenbogen}"; Flags: nowait postinstall skipifsilent

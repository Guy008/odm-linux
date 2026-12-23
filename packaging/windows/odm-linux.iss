; Inno Setup script for the Windows installer. Built by .github/workflows/release.yml:
;   iscc /DAppVersion=0.2.0 /DSourceDir=dist\odm-linux packaging\windows\odm-linux.iss
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\..\dist\odm-linux"
#endif

[Setup]
AppId={{6C1F3B5E-8F7A-4C55-9C0B-0D3E2A7F5B11}
AppName=ODM Linux
AppVersion={#AppVersion}
AppVerName=ODM Linux {#AppVersion}
AppPublisher=ODM Linux contributors
AppPublisherURL=https://github.com/Guy008/odm-linux
AppSupportURL=https://github.com/Guy008/odm-linux/issues
DefaultDirName={autopf}\ODM Linux
DefaultGroupName=ODM Linux
DisableProgramGroupPage=yes
; Per-user install by default (no admin needed); the dialog offers all users.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputBaseFilename=ODM_Linux-{#AppVersion}-windows-x64-setup
OutputDir=..\..\dist\packages
SetupIconFile=..\pyinstaller\odm-linux.ico
UninstallDisplayIcon={app}\odm-gui.exe
LicenseFile=..\..\LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ChangesEnvironment=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "hebrew"; MessagesFile: "compiler:Languages\Hebrew.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "addtopath"; Description: "Add odm and odm-server to PATH (command line)"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\ODM Linux"; Filename: "{app}\odm-gui.exe"
Name: "{group}\Uninstall ODM Linux"; Filename: "{uninstallexe}"
Name: "{autodesktop}\ODM Linux"; Filename: "{app}\odm-gui.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Environment"; ValueType: expandsz; ValueName: "Path"; \
  ValueData: "{olddata};{app}"; Tasks: addtopath; Check: NeedsAddPath(ExpandConstant('{app}'))

[Run]
Filename: "{app}\odm-gui.exe"; Description: "{cm:LaunchProgram,ODM Linux}"; Flags: nowait postinstall skipifsilent

[Code]
function NeedsAddPath(Dir: string): Boolean;
var
  Path: string;
begin
  if not RegQueryStringValue(HKCU, 'Environment', 'Path', Path) then
    Path := '';
  Result := Pos(';' + Uppercase(Dir) + ';', ';' + Uppercase(Path) + ';') = 0;
end;

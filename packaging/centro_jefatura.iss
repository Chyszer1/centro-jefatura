; Inno Setup script for Centro Jefatura (per-user Windows install in %LOCALAPPDATA%\Centro Jefatura\app)
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{7A9C3D18-62B1-4F7A-9B24-1E8D5C4F3A22}
AppName=Centro Jefatura
AppVersion={#AppVersion}
AppPublisher=Centro Jefatura · Colegio Santa María
AppPublisherURL=https://github.com/Chyszer1/centro-jefatura
AppSupportURL=https://github.com/Chyszer1/centro-jefatura/releases
DefaultDirName={localappdata}\Centro Jefatura\app
DisableDirPage=yes
DefaultGroupName=Centro Jefatura
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=CentroJefatura-Setup-v{#AppVersion}
SetupIconFile=..\assets\colegio_santa_maria.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el Escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "..\dist\CentroJefatura\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
Name: "{localappdata}\Centro Jefatura\data"; Flags: uninsneveruninstall
Name: "{userdocs}\Jefatura_Colegio_Santa_Maria"; Flags: uninsneveruninstall

[Icons]
Name: "{group}\Centro Jefatura"; Filename: "{app}\CentroJefatura.exe"; IconFilename: "{app}\_internal\assets\colegio_santa_maria.ico"
Name: "{group}\Presentaciones Jefatura"; Filename: "{userdocs}\Jefatura_Colegio_Santa_Maria"
Name: "{autodesktop}\Centro Jefatura"; Filename: "{app}\CentroJefatura.exe"; IconFilename: "{app}\_internal\assets\colegio_santa_maria.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\CentroJefatura.exe"; Description: "Abrir Centro Jefatura"; Flags: nowait postinstall skipifsilent

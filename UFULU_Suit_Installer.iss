; UFULU_Suit_Installer.iss
; Inno Setup script para UFULU Suite v4
; Descarga Inno Setup: https://jrsoftware.org/isinfo.php

#define MyAppName "UFULU Suite"
#define MyAppVersion "4.0"
#define MyAppPublisher "UFULU Audio"
#define MyAppURL "https://github.com/efaudiocreation-del/ufulu_3.0"
#define MyAppExeName "UFULU_Suit.exe"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=installer
OutputBaseFilename=UFULU_Suite_v4_Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el Escritorio"; GroupDescription: "Accesos directos:"; Flags: checkedonce

[Files]
; El ejecutable y todo lo compilado por PyInstaller
Source: "dist\UFULU_Suit\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; Datos iniciales que se copian a Documents
Source: "assets\proverbios.txt"; DestDir: "{userdocs}\UFULU\data"; Flags: ignoreversion onlyifdoesntexist
Source: "assets\manual\*"; DestDir: "{userdocs}\UFULU\data\manual"; Flags: ignoreversion recursesubdirs createallsubdirs onlyifdoesntexist

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Iniciar UFULU Suite"; Flags: nowait postinstall skipifsilent

[Code]
// Crear carpeta de datos en Documents si no existe
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    if not DirExists(ExpandConstant('{userdocs}\UFULU\data')) then
      CreateDir(ExpandConstant('{userdocs}\UFULU\data'));
    if not DirExists(ExpandConstant('{userdocs}\UFULU\data\manual')) then
      CreateDir(ExpandConstant('{userdocs}\UFULU\data\manual'));
  end;
end;
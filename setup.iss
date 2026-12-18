[Setup]
AppId=VarianceBridgeDesktop
AppName=Variance Bridge
AppVersion=0.4.1
DefaultDirName={localappdata}\Programs\VarianceBridge
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=release
OutputBaseFilename=VarianceBridge-Setup-0.4.1
UninstallDisplayIcon={app}\VarianceBridge.exe
Compression=lzma/fast
SolidCompression=yes
WizardStyle=modern
[Files]
Source: "dist\VarianceBridge\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
[Icons]
Name: "{userprograms}\Variance Bridge"; Filename: "{app}\VarianceBridge.exe"
Name: "{userdesktop}\Variance Bridge"; Filename: "{app}\VarianceBridge.exe"
[Run]
Filename: "{app}\VarianceBridge.exe"; Description: "Open Variance Bridge"; Flags: nowait postinstall skipifsilent

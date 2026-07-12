#define AppName "Frameflow Cleaner"
#define AppVersion "0.2.0"
#define AppExeName "Frameflow Cleaner.exe"

[Setup]
AppId={{B9E61F63-76E1-45F4-9D27-7B2F8A214BFD}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={localappdata}\FrameflowCleaner
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=Frameflow-Cleaner-Setup-x64
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest

[Files]
Source: "..\dist\Frameflow Cleaner\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Frameflow Cleaner"; Filename: "{app}\{#AppExeName}"

[Run]
Filename: "{app}\{#AppExeName}"; Description: "启动 Frameflow Cleaner"; Flags: nowait postinstall skipifsilent

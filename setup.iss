[Setup]
AppId={{6D3CF568-8FC5-44E5-B443-08A0A86FDAA8}
AppName=FetchFlow
AppVersion=1.3.0
AppPublisher=Muhammad Taha
DefaultDirName={localappdata}\Programs\FetchFlow
DefaultGroupName=FetchFlow
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=release
OutputBaseFilename=FetchFlow-Setup
Compression=lzma2/ultra64
LZMADictionarySize=131072
LZMAUseSeparateProcess=yes
SolidCompression=yes
WizardStyle=modern
InfoBeforeFile=QUICK-START.txt
UninstallDisplayIcon={app}\FetchFlow.exe
CloseApplications=yes
[Files]
Source: "dist\FetchFlow\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "browser-extension\*"; DestDir: "{app}\browser-extension"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "firefox-extension\*"; DestDir: "{app}\firefox-extension"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "THIRD-PARTY.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "QUICK-START.txt"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\FetchFlow Quick Start"; Filename: "{app}\QUICK-START.txt"
Name: "{group}\FetchFlow"; Filename: "{app}\FetchFlow.exe"
Name: "{group}\Uninstall FetchFlow"; Filename: "{uninstallexe}"
Name: "{autodesktop}\FetchFlow"; Filename: "{app}\FetchFlow.exe"; Tasks: desktopicon
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
[Run]
Filename: "{app}\FetchFlow.exe"; Description: "Launch FetchFlow"; Flags: nowait postinstall skipifsilent





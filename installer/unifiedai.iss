[Setup]
AppName=UNIFIED AI
AppVersion=0.1
DefaultDirName={autopf}\UnifiedAI
DefaultGroupName=UNIFIED AI
OutputBaseFilename=UnifiedAI-Setup
OutputDir=..\installer_out
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
[Files]
Source: "..\dist\UnifiedAI\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
[Icons]
Name: "{group}\UNIFIED AI"; Filename: "{app}\UnifiedAI.exe"
Name: "{autodesktop}\UNIFIED AI"; Filename: "{app}\UnifiedAI.exe"
[Run]
Filename: "{app}\UnifiedAI.exe"; Description: "Lancer UNIFIED AI"; Flags: nowait postinstall skipifsilent

; Inno Setup Script for Aegis AI Forensic Data Recovery
[Setup]
AppName=Aegis AI Forensic Data Recovery
AppVersion=1.0.0
AppPublisher=NODE_SECURE
DefaultDirName={pf}\AegisAI
DefaultGroupName=Aegis AI
OutputBaseFilename=AegisAI_Setup_v1.0.0
Compression=lzma
SolidCompression=yes
PrivilegesRequired=admin
SetupIconFile=..\aegis_forensic_desktop\assets\brand\app_icon.ico

[Files]
; Flutter desktop build output
Source: "..\aegis_forensic_desktop\build\windows\x64\runner\Release\*"; DestDir: "{app}"; Flags: recursesubdirs
; Python backend (PyInstaller bundle)
Source: "..\dist\aegis_backend\*"; DestDir: "{app}\backend"; Flags: recursesubdirs
; Default config
Source: "..\aegis_config.json"; DestDir: "{app}"; Flags: onlyifdoesntexist

[Icons]
Name: "{group}\Aegis AI"; Filename: "{app}\aegis_forensic_desktop.exe"
Name: "{commondesktop}\Aegis AI"; Filename: "{app}\aegis_forensic_desktop.exe"

[Run]
; Install backend as Windows Service or just run it
; For simplicity in this demo, we run it as a normal process or you can use NSSM/similar
; Filename: "{app}\backend\aegis_backend.exe"; Parameters: "install"; Flags: runhidden waituntilterminated
; Filename: "sc"; Parameters: "start AegisForensicNode"; Flags: runhidden
Filename: "{app}\aegis_forensic_desktop.exe"; Description: "{cm:LaunchProgram,Aegis AI}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Filename: "sc"; Parameters: "stop AegisForensicNode"; Flags: runhidden
; Filename: "{app}\backend\aegis_backend.exe"; Parameters: "remove"; Flags: runhidden waituntilterminated

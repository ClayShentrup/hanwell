; Inno Setup script for the Windows installer (built by CI)
#define AppVer GetEnv("HANWELL_VERSION")
[Setup]
AppName=Hanwell
AppVersion={#AppVer}
AppPublisher=Hanwell
AppPublisherURL=https://github.com/ClayShentrup/hanwell
DefaultDirName={autopf}\Hanwell
DefaultGroupName=Hanwell
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=Hanwell-Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
WizardStyle=modern
LicenseFile=..\LICENSE
UninstallDisplayName=Hanwell

[Files]
Source: "..\build\Hanwell_artefacts\Release\VST3\Hanwell.vst3\*"; DestDir: "{commoncf64}\VST3\Hanwell.vst3"; Flags: recursesubdirs ignoreversion
Source: "..\build\Hanwell_artefacts\Release\CLAP\Hanwell.clap"; DestDir: "{commoncf64}\CLAP"; Flags: ignoreversion
Source: "..\build\Hanwell_artefacts\Release\Standalone\Hanwell.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Hanwell"; Filename: "{app}\Hanwell.exe"

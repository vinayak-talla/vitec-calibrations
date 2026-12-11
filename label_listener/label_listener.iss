; Inno Setup script for the Vitec label listener. Build with build.bat (see README.md).
;
; Installs label_listener.exe to C:\Program Files\LabelListener, asks for the app address
; and this computer's label token, writes them to config.ini there, and starts the
; listener at every Windows sign-in (all users). Installing over version 1.0 upgrades it.

#define AppVersion "2.0"

[Setup]
; Same AppId/AppName/folder as version 1.0, so this upgrades the old install in place.
AppId=Label Listener
AppName=Label Listener
AppVersion={#AppVersion}
AppPublisher=Vitec Calibrations
DefaultDirName={commonpf}\LabelListener
DefaultGroupName=Label Listener
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=LabelListenerInstaller-{#AppVersion}
Compression=lzma
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
; Stop a running listener (old or new) so its files can be replaced.
CloseApplications=force
RestartApplications=no
UninstallDisplayIcon={app}\label_listener.exe

[Files]
Source: "dist\label_listener.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "config.example.ini"; DestDir: "{app}"; Flags: ignoreversion

[InstallDelete]
; Version 1.0 started from the installing user's Startup folder; 2.0 uses the all-users one.
Type: files; Name: "{userstartup}\Label Listener.lnk"

[Icons]
Name: "{commonstartup}\Label Listener"; Filename: "{app}\label_listener.exe"; WorkingDir: "{app}"
Name: "{group}\Label Listener status"; Filename: "http://127.0.0.1:5000/health"
Name: "{group}\Uninstall Label Listener"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\label_listener.exe"; Description: "Start the Label Listener now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM label_listener.exe"; Flags: runhidden; RunOnceId: "StopListener"

[UninstallDelete]
Type: files; Name: "{app}\config.ini"

[Code]
var
  SettingsPage: TInputQueryWizardPage;

function ConfigFile(): String;
begin
  Result := ExpandConstant('{app}\config.ini');
end;

procedure InitializeWizard();
begin
  SettingsPage := CreateInputQueryPage(wpSelectDir,
    'Vitec app connection',
    'Where the listener gets label data, and this computer''s label token.',
    'Create the token in the Vitec app: Admin > Label tokens > Add label token. ' +
    'It is shown only once. When upgrading, leave the token as it is to keep the current one.');
  SettingsPage.Add('Vitec app address:', False);
  SettingsPage.Add('Label token:', True);
  SettingsPage.Values[0] := 'https://admin.viteccalibrations.com';
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  // On an upgrade, prefill what's already configured.
  if (CurPageID = SettingsPage.ID) and FileExists(ConfigFile()) then
  begin
    SettingsPage.Values[0] := GetIniString('server', 'url', SettingsPage.Values[0], ConfigFile());
    if SettingsPage.Values[1] = '' then
      SettingsPage.Values[1] := GetIniString('server', 'token', '', ConfigFile());
  end;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = SettingsPage.ID then
  begin
    SettingsPage.Values[0] := Trim(SettingsPage.Values[0]);
    SettingsPage.Values[1] := Trim(SettingsPage.Values[1]);
    if (Pos('https://', Lowercase(SettingsPage.Values[0])) <> 1) and
       (Pos('http://', Lowercase(SettingsPage.Values[0])) <> 1) then
    begin
      MsgBox('The app address must start with https://', mbError, MB_OK);
      Result := False;
    end
    else if SettingsPage.Values[1] = '' then
    begin
      MsgBox('Paste this computer''s label token from the Vitec app.', mbError, MB_OK);
      Result := False;
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    SetIniString('server', 'url', SettingsPage.Values[0], ConfigFile());
    SetIniString('server', 'token', SettingsPage.Values[1], ConfigFile());
  end;
end;

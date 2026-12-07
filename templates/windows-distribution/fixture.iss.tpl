#ifndef PublishDir
  #error PublishDir required
#endif
#ifndef OutputDirPath
  #error OutputDirPath required
#endif
[Setup]
AppId={{@@GUID@@}
AppName=@@APP_NAME@@
AppPublisher=@@PUBLISHER@@
AppVersion=@@VERSION@@-preview
VersionInfoVersion=@@VERSION@@.0
DefaultDirName={localappdata}\Programs\@@APP_ID@@
DefaultGroupName=@@APP_ID@@
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableDirPage=no
DisableProgramGroupPage=no
AllowRootDirectory=no
AllowUNCPath=no
AllowNetworkDrive=no
AppendDefaultDirName=no
CloseApplications=no
RestartApplications=no
OutputDir={#OutputDirPath}
OutputBaseFilename=@@APP_ID@@-Setup
WizardStyle=modern
UninstallDisplayIcon={app}\@@EXE@@
[Languages]
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
[CustomMessages]
japanese.Desktop=デスクトップにショートカットを作成する
japanese.Startup=サインイン時に自動起動する
japanese.UninstallNote=データと更新版は保持します。
english.Desktop=Create desktop shortcut
english.Startup=Start when signing in
english.UninstallNote=Data and managed versions will be retained.
[Tasks]
Name: "desktopicon"; Description: "{cm:Desktop}"; @@DESKTOP_FLAGS@@
Name: "startup"; Description: "{cm:Startup}"; Flags: unchecked
[Files]
Source: "{#PublishDir}\@@EXE@@"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\@@APP_ID@@"; Filename: "{app}\@@EXE@@"
Name: "{userdesktop}\@@APP_ID@@"; Filename: "{app}\@@EXE@@"; Tasks: desktopicon
Name: "{userstartup}\@@APP_ID@@"; Filename: "{app}\@@EXE@@"; Tasks: startup
[Registry]
Root: HKCU; Subkey: "Software\AppFactoryApps\@@APP_ID@@"; ValueType: string; ValueName: "InstallDir"; ValueData: "{app}"; Flags: uninsdeletevalue uninsdeletekeyifempty
[Code]
function GetFileAttributesW(Path: String): LongWord;
  external 'GetFileAttributesW@kernel32.dll stdcall';
function GetDriveTypeW(Path: String): Integer;
  external 'GetDriveTypeW@kernel32.dll stdcall';
function Canon(Path: String): String;
begin
  Result := Lowercase(ExpandFileName(Path));
  while (Length(Result)>3) and (Result[Length(Result)]='\') do
    Delete(Result,Length(Result),1);
end;
function InTree(Path, Root: String): Boolean;
begin
  Path := Canon(Path); Root := Canon(Root);
  Result := (Path=Root) or (Pos(AddBackslash(Root),Path)=1);
end;
function PrepareToInstall(var NeedsRestart: Boolean): String;
var P, Parent, Existing: String; A: LongWord; R: TFindRec;
begin
  Result := 'Choose a fresh dedicated local fixture folder under LocalAppData\Programs.';
  P := Canon(WizardDirValue);
  if not InTree(P,ExpandConstant('{localappdata}\Programs')) then Exit;
  if P=Canon(ExpandConstant('{localappdata}\Programs')) then Exit;
  if GetDriveTypeW(AddBackslash(ExtractFileDrive(P)))<>3 then Exit;
  if RegQueryStringValue(HKCU,'Software\AppFactoryApps\@@APP_ID@@','InstallDir',Existing) then Exit;
  Parent := P;
  while Length(Parent)>=3 do begin
    A := GetFileAttributesW(Parent);
    if A<>$FFFFFFFF then begin
      if ((A and $400)<>0) or ((A and $10)=0) then Exit;
    end;
    if ExtractFileDir(Parent)=Parent then Break;
    Parent := ExtractFileDir(Parent);
  end;
  if FindFirst(AddBackslash(P)+'*',R) then begin
    try
      repeat
        if (R.Name<>'.') and (R.Name<>'..') then Exit;
      until not FindNext(R);
    finally
      FindClose(R);
    end;
  end;
  Result := '';
end;
procedure InitializeUninstallProgressForm;
begin
  if not UninstallSilent then MsgBox(CustomMessage('UninstallNote'),mbInformation,MB_OK);
end;

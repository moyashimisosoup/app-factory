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
DisableProgramGroupPage=yes
AllowNoIcons=no
AllowRootDirectory=no
AllowUNCPath=no
AllowNetworkDrive=no
AppendDefaultDirName=no
AppMutex=Local\AppFactoryApps.@@APP_ID@@
SetupMutex=Local\AppFactoryApps.Setup.@@APP_ID@@
CloseApplications=no
RestartApplications=no
OutputDir={#OutputDirPath}
OutputBaseFilename=@@APP_ID@@-Setup
WizardStyle=modern
#ifdef SetupIconPath
SetupIconFile={#SetupIconPath}
#endif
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
@@FILES@@
[Icons]
Name: "{userprograms}\@@APP_ID@@\@@APP_ID@@"; Filename: "{app}\@@EXE@@"
Name: "{userdesktop}\@@APP_ID@@"; Filename: "{app}\@@EXE@@"; Tasks: desktopicon
Name: "{userstartup}\@@APP_ID@@"; Filename: "{app}\@@EXE@@"; Tasks: startup
[Registry]
Root: HKCU; Subkey: "Software\AppFactoryApps\@@APP_ID@@"; ValueType: string; ValueName: "InstallDir"; ValueData: "{app}"; Flags: uninsdeletevalue uninsdeletekeyifempty
@@UNINSTALL_RECEIPT_REGISTRY@@
[Run]
Filename: "{app}\@@EXE@@"; Description: "{cm:LaunchProgram,@@APP_NAME@@}"; Flags: nowait postinstall skipifsilent runasoriginaluser unchecked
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
function SafeTree(Path: String; Depth: Integer; var Count: Integer): Boolean;
var R: TFindRec; Child: String; A: LongWord;
begin
  Result := False;
  if Depth>40 then Exit;
  if FindFirst(AddBackslash(Path)+'*',R) then begin
    try
      repeat
        if (R.Name<>'.') and (R.Name<>'..') then begin
          Count := Count+1;
          if Count>10000 then Exit;
          Child := AddBackslash(Path)+R.Name;
          A := GetFileAttributesW(Child);
          if (A=$FFFFFFFF) or ((A and $400)<>0) then Exit;
          if ((A and $10)<>0) and (not SafeTree(Child,Depth+1,Count)) then Exit;
        end;
      until not FindNext(R);
    finally FindClose(R); end;
  end;
  Result := True;
end;
function SafeShortcut(Link, Target: String; Registered: Boolean): Boolean;
var Shell, Shortcut: Variant;
begin
  Result := True;
  if not FileExists(Link) then Exit;
  Result := False;
  if not Registered then Exit;
  try
    Shell := CreateOleObject('WScript.Shell');
    Shortcut := Shell.CreateShortcut(Link);
    Result := (Canon(Shortcut.TargetPath)=Canon(Target)) and (Shortcut.Arguments='');
  except
    Result := False;
  end;
end;
function PrepareToInstall(var NeedsRestart: Boolean): String;
var P, Parent, Existing, Target: String; A: LongWord; R: TFindRec; Registered: Boolean; Count: Integer; V: Int64;
begin
  Result := 'Choose a fresh dedicated local fixture folder under LocalAppData\Programs.';
  P := Canon(WizardDirValue);
  if not InTree(P,ExpandConstant('{localappdata}\Programs')) then Exit;
  if P=Canon(ExpandConstant('{localappdata}\Programs')) then Exit;
  if GetDriveTypeW(AddBackslash(ExtractFileDrive(P)))<>3 then Exit;
  Registered := RegQueryStringValue(HKCU,'Software\AppFactoryApps\@@APP_ID@@','InstallDir',Existing);
  if Registered and (Canon(Existing)<>P) then Exit;
  Target := AddBackslash(P)+'@@EXE@@';
  if not SafeShortcut(ExpandConstant('{userdesktop}\@@APP_ID@@.lnk'),Target,Registered) then Exit;
  if not SafeShortcut(ExpandConstant('{userstartup}\@@APP_ID@@.lnk'),Target,Registered) then Exit;
  if not SafeShortcut(ExpandConstant('{userprograms}\@@APP_ID@@\@@APP_ID@@.lnk'),Target,Registered) then Exit;
  Parent := P;
  while Length(Parent)>=3 do begin
    A := GetFileAttributesW(Parent);
    if A<>$FFFFFFFF then begin
      if ((A and $400)<>0) or ((A and $10)=0) then Exit;
    end;
    if ExtractFileDir(Parent)=Parent then Break;
    Parent := ExtractFileDir(Parent);
  end;
  if Registered then begin
    Count := 0;
    if not DirExists(P) then Exit;
    if not SafeTree(P,0,Count) then Exit;
    if not GetPackedVersion(Target,V) then Exit;
    if ComparePackedVersion(V,PackVersionComponents(@@VERSION_COMMAS@@,0))>0 then Exit;
    Result := '';
    Exit;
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
procedure CurStepChanged(CurStep: TSetupStep);
var Existing, Target, Link, UninstallExe, UninstallData, UninstallMsg, MsgDigest: String; BootstrapExit: Integer;
begin
  if (CurStep=ssInstall) and RegQueryStringValue(HKCU,'Software\AppFactoryApps\@@APP_ID@@','InstallDir',Existing) then begin
    Target := AddBackslash(Existing)+'@@EXE@@';
    Link := ExpandConstant('{userstartup}\@@APP_ID@@.lnk');
    if (not WizardIsTaskSelected('startup')) and SafeShortcut(Link,Target,True) then DeleteFile(Link);
    Link := ExpandConstant('{userdesktop}\@@APP_ID@@.lnk');
    if (not WizardIsTaskSelected('desktopicon')) and SafeShortcut(Link,Target,True) then DeleteFile(Link);
  end;
@@BOOTSTRAP_CODE@@
@@UNINSTALL_RECEIPT_CODE@@
end;
procedure InitializeUninstallProgressForm;
begin
  if not UninstallSilent then MsgBox(CustomMessage('UninstallNote'),mbInformation,MB_OK);
end;

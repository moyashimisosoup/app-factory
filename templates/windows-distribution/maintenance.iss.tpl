#ifndef PublishDir
  #error PublishDir required
#endif
#ifndef OutputDirPath
  #error OutputDirPath required
#endif
[Setup]
AppId=@@APP_ID@@-offline-maintenance
AppName=@@APP_NAME@@ Maintenance
AppPublisher=@@PUBLISHER@@
AppVersion=@@VERSION@@-preview
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CreateAppDir=no
Uninstallable=no
CreateUninstallRegKey=no
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableWelcomePage=no
UsePreviousAppDir=no
DisableStartupPrompt=yes
AppMutex=Local\AppFactoryApps.@@APP_ID@@
SetupMutex=Local\AppFactoryApps.Setup.@@APP_ID@@
CloseApplications=no
RestartApplications=no
OutputDir={#OutputDirPath}
OutputBaseFilename=@@APP_ID@@-Maintenance
WizardStyle=modern
#ifdef SetupIconPath
SetupIconFile={#SetupIconPath}
#endif
[Languages]
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
[CustomMessages]
japanese.Caption=オフラインメンテナンス
japanese.Description=同梱版：@@VERSION@@（自分用評価）
japanese.Instruction=アプリを保存して終了してください。データ・設定を保持します。起動用ファイルや登録の修復は通常Setupで別途行います。
japanese.Repair=同一版を修復（元の配布物が必要）
japanese.Update=同梱版へ更新（現在の版が正常な場合のみ）
japanese.Run=実行
japanese.NotRegistered=標準の登録済み導入先が確認できません。新規導入には通常Setupを使ってください。
japanese.NoAction=操作が指定されていません。
japanese.Failed=メンテナンスに失敗しました。版・元の配布物・アプリの終了状態を確認してください。データは削除していません。
english.Caption=Offline maintenance
english.Description=Bundled version: @@VERSION@@ (own-use evaluation)
english.Instruction=Save and close the app. User data and settings are retained. Use normal Setup separately for launcher and registration repair.
english.Repair=Repair exact installed version (original package required)
english.Update=Update to bundled version (healthy current version only)
english.Run=Run
english.NotRegistered=Registered default installation not found. Use normal Setup for a new installation.
english.NoAction=No operation selected.
english.Failed=Maintenance failed. Check the version, original package and whether the app is closed. User data was not deleted.
[Files]
Source: "{#PublishDir}\af-update-worker.exe"; Flags: dontcopy noencryption
Source: "{#PublishDir}\app-dist.json"; Flags: dontcopy noencryption
Source: "{#PublishDir}\initial\manifest.json"; Flags: dontcopy noencryption
Source: "{#PublishDir}\initial\@@ARCHIVE@@"; Flags: dontcopy noencryption
Source: "{#PublishDir}\initial\manifest.p7s"; Flags: dontcopy noencryption
Source: "{#PublishDir}\dependency-notice.txt"; Flags: dontcopy noencryption
Source: "{#PublishDir}\AF-WINDOWS-MIT.txt"; Flags: dontcopy noencryption
[Code]
var Choice: TInputOptionWizardPage;
    FinishedOperation: Boolean;

procedure InitializeWizard;
begin
  Choice := CreateInputOptionPage(wpWelcome, CustomMessage('Caption'),
    CustomMessage('Description'), CustomMessage('Instruction'), True, False);
  Choice.Add(CustomMessage('Repair'));
  Choice.Add(CustomMessage('Update'));
  Choice.SelectedValueIndex := 0;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID=wpReady then WizardForm.NextButton.Caption := CustomMessage('Run');
end;

function Canon(Path: String): String;
begin
  Result := Lowercase(ExpandFileName(Path));
  while (Length(Result)>3) and (Result[Length(Result)]='\') do
    Delete(Result,Length(Result),1);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var Existing, Action, Args: String; ExitCode: Integer;
begin
  Result := CustomMessage('NotRegistered');
  if not RegQueryStringValue(HKCU,'Software\AppFactoryApps\@@APP_ID@@','InstallDir',Existing) then Exit;
  if Canon(Existing)<>Canon(ExpandConstant('{localappdata}\Programs\@@APP_ID@@')) then Exit;
  if not DirExists(Existing) then Exit;
  if not RegKeyExists(HKCU,'Software\Microsoft\Windows\CurrentVersion\Uninstall\{@@GUID@@}_is1') then Exit;
  Result := CustomMessage('NoAction');
  if WizardSilent then Action := ExpandConstant('{param:AFMAINTENANCE|}')
  else if Choice.SelectedValueIndex=0 then Action := 'repair'
  else if Choice.SelectedValueIndex=1 then Action := 'update'
  else Action := '';
  if Action='update' then Action := 'apply';
  if (Action<>'repair') and (Action<>'apply') then Exit;
  if FinishedOperation then begin
    Result := '';
    Exit;
  end;
  Result := CustomMessage('Failed');
  try
    ExtractTemporaryFile('af-update-worker.exe');
    ExtractTemporaryFile('app-dist.json');
    ExtractTemporaryFile('manifest.json');
    ExtractTemporaryFile('@@ARCHIVE@@');
    Args := ExpandConstant('--profile "{tmp}\app-dist.json" --managed-root "{localappdata}\@@APP_ID@@\managed" '+
      Action+' --manifest "{tmp}\manifest.json" --archive "{tmp}\@@ARCHIVE@@" --trusted-manifest-sha256 @@DIGEST@@ --confirm');
    if not Exec(ExpandConstant('{tmp}\af-update-worker.exe'), Args, ExpandConstant('{tmp}'), SW_HIDE, ewWaitUntilTerminated, ExitCode) then Exit;
    if ExitCode<>0 then Exit;
    FinishedOperation := True;
    Result := '';
  except
    Result := CustomMessage('Failed');
  end;
end;

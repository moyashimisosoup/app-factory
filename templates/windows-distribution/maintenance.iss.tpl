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
japanese.Instruction=アプリを保存して終了してください。データ・設定を保持します。本体と起動用ファイルを検証済みの同梱物から復元します。
japanese.Repair=同一版を修復（元の配布物が必要）
japanese.Update=同梱版へ更新（所有記録が必要）
japanese.Rollback=旧版に戻す（互換性確認済みの場合）
japanese.Recover=中断した更新を整理する
japanese.RestoreState=破損した版管理記録を復元
japanese.RestoreReceipt=稼働版のファイル所有記録を復元
japanese.BackupUninstaller=アンインストーラーの復旧用コピーを保存
japanese.RestoreUninstaller=保存済みコピーからアンインストーラーを復元
japanese.Uninstall=アンインストール（データ・設定を保持）
japanese.UninstallConfirm=アプリを削除します。データと設定は保持されます。実行しますか？
japanese.Run=実行
japanese.NotRegistered=標準の登録済み導入先が確認できません。新規導入には通常Setupを使ってください。
japanese.NoAction=操作が指定されていません。
japanese.Failed=メンテナンスに失敗しました。版・元の配布物・アプリの終了状態を確認してください。データは削除していません。
english.Caption=Offline maintenance
english.Description=Bundled version: @@VERSION@@ (own-use evaluation)
english.Instruction=Save and close the app. User data and settings are retained. Restore application and owned launcher files from the reviewed bundle.
english.Repair=Repair exact installed version (original package required)
english.Update=Update to bundled version (ownership record required)
english.Rollback=Roll back to retained compatible version
english.Recover=Recover interrupted update
english.RestoreState=Restore damaged version state
english.RestoreReceipt=Restore the active version's file receipt
english.BackupUninstaller=Save a recovery copy of the uninstaller
english.RestoreUninstaller=Restore the uninstaller from its saved copy
english.Uninstall=Uninstall (retain data and settings)
english.UninstallConfirm=Remove the application and keep data and settings. Continue?
english.Run=Run
english.NotRegistered=Registered default installation not found. Use normal Setup for a new installation.
english.NoAction=No operation selected.
english.Failed=Maintenance failed. Check the version, original package and whether the app is closed. User data was not deleted.
[Files]
Source: "{#PublishDir}\af-update-worker.exe"; Flags: dontcopy noencryption
Source: "{#PublishDir}\app-dist.json"; Flags: dontcopy noencryption
Source: "{#PublishDir}\AFLauncher.exe"; Flags: dontcopy noencryption
Source: "{#PublishDir}\af-runtime-receipt.json"; Flags: dontcopy noencryption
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
  Choice.Add(CustomMessage('Rollback'));
  Choice.Add(CustomMessage('Recover'));
  Choice.Add(CustomMessage('RestoreState'));
  Choice.Add(CustomMessage('Uninstall'));
  Choice.Add(CustomMessage('RestoreReceipt'));
  Choice.Add(CustomMessage('BackupUninstaller'));
  Choice.Add(CustomMessage('RestoreUninstaller'));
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

function GetFileAttributesW(Path: String): LongWord;
  external 'GetFileAttributesW@kernel32.dll stdcall';

function SafeOwnedShortcut(Link, Target: String): Boolean;
var Shell, Shortcut: Variant; A: LongWord;
begin
  Result := False;
  A := GetFileAttributesW(Link);
  if A=$FFFFFFFF then begin
    Result := not FileExists(Link) and not DirExists(Link);
    Exit;
  end;
  if ((A and $400)<>0) or ((A and $10)<>0) then Exit;
  try
    Shell := CreateOleObject('WScript.Shell');
    Shortcut := Shell.CreateShortcut(Link);
    Result := (Canon(Shortcut.TargetPath)=Canon(Target)) and (Shortcut.Arguments='');
  except
    Result := False;
  end;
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
  else if Choice.SelectedValueIndex=2 then Action := 'rollback'
  else if Choice.SelectedValueIndex=3 then Action := 'recover'
  else if Choice.SelectedValueIndex=4 then Action := 'restore-state'
  else if Choice.SelectedValueIndex=5 then Action := 'uninstall'
  else if Choice.SelectedValueIndex=6 then Action := 'restore-receipt'
  else if Choice.SelectedValueIndex=7 then Action := 'backup-uninstaller'
  else if Choice.SelectedValueIndex=8 then Action := 'restore-uninstaller'
  else Action := '';
  if (Action<>'repair') and (Action<>'update') and (Action<>'rollback') and (Action<>'recover') and
     (Action<>'restore-state') and (Action<>'uninstall') and (Action<>'restore-receipt') and
     (Action<>'backup-uninstaller') and (Action<>'restore-uninstaller') then Exit;
  if FinishedOperation then begin
    Result := '';
    Exit;
  end;
  Result := CustomMessage('Failed');
  if Action='uninstall' then begin
    if not SafeOwnedShortcut(ExpandConstant('{userdesktop}\@@APP_ID@@.lnk'),AddBackslash(Existing)+'AFLauncher.exe') then Exit;
    if not SafeOwnedShortcut(ExpandConstant('{userstartup}\@@APP_ID@@.lnk'),AddBackslash(Existing)+'AFLauncher.exe') then Exit;
    if not SafeOwnedShortcut(ExpandConstant('{userprograms}\@@APP_ID@@\@@APP_ID@@.lnk'),AddBackslash(Existing)+'AFLauncher.exe') then Exit;
    if not WizardSilent then
      if MsgBox(CustomMessage('UninstallConfirm'),mbConfirmation,MB_YESNO)<>IDYES then Exit;
  end;
  try
    ExtractTemporaryFile('af-update-worker.exe');
    ExtractTemporaryFile('app-dist.json');
    ExtractTemporaryFile('AFLauncher.exe');
    ExtractTemporaryFile('af-runtime-receipt.json');
    ExtractTemporaryFile('dependency-notice.txt');
    ExtractTemporaryFile('AF-WINDOWS-MIT.txt');
    ExtractTemporaryFile('manifest.json');
    ExtractTemporaryFile('@@ARCHIVE@@');
    Args := ExpandConstant('--profile "{tmp}\app-dist.json" --managed-root "{localappdata}\@@APP_ID@@\managed" '+
      'maintain --operation '+Action+' --install-root "{localappdata}\Programs\@@APP_ID@@" --bundle-root "{tmp}" --runtime-sha256 @@RUNTIME_DIGEST@@ --manifest "{tmp}\manifest.json" --archive "{tmp}\@@ARCHIVE@@" --trusted-manifest-sha256 @@DIGEST@@ --confirm');
    if (Action='uninstall') and WizardSilent then Args := Args+' --uninstall-silent';
    if not Exec(ExpandConstant('{tmp}\af-update-worker.exe'), Args, ExpandConstant('{tmp}'), SW_HIDE, ewWaitUntilTerminated, ExitCode) then Exit;
    if ExitCode<>0 then Exit;
    FinishedOperation := True;
    Result := '';
  except
    Result := CustomMessage('Failed');
  end;
end;

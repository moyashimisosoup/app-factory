#ifndef ChildDir
  #error ChildDir required
#endif
#ifndef OutputDirPath
  #error OutputDirPath required
#endif
[Setup]
AppId=@@APP_ID@@-offline-entry
AppName=@@APP_NAME@@
AppPublisher=@@PUBLISHER@@
AppVersion=@@VERSION@@-preview
VersionInfoVersion=@@VERSION@@.0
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
SetupMutex=Local\AppFactoryApps.Entry.@@APP_ID@@
CloseApplications=no
RestartApplications=no
OutputDir={#OutputDirPath}
OutputBaseFilename=@@APP_ID@@-Setup
WizardStyle=modern
#ifdef SetupIconPath
SetupIconFile={#SetupIconPath}
#endif
[Languages]
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
[CustomMessages]
japanese.Caption=セットアップ
japanese.Description=同梱版：@@VERSION@@（自分用オフライン評価）
japanese.New=新規インストール
japanese.Repair=修復（同一版の本体・起動用ファイル）
japanese.Update=同梱版に更新
japanese.Reinstall=再インストール（同一版・登録とリンクを再作成）
japanese.Rollback=互換性のある旧版に戻す
japanese.Recover=中断した更新を整理
japanese.RestoreState=破損した版管理記録を復元
japanese.RestoreReceipt=稼働版のファイル所有記録を復元
japanese.BackupUninstaller=アンインストーラーの復旧用コピーを保存
japanese.RestoreUninstaller=保存済みコピーからアンインストーラーを復元
japanese.Uninstall=アンインストール（データ・設定を保持）
japanese.Instruction=アプリを保存して終了し、操作を選んでください。データ・設定は保持されます。
japanese.Run=実行
japanese.Confirm=選択した操作を実行しますか？
japanese.BadRegistration=導入登録が不完全です。上書きせず停止しました。
japanese.NoAction=この導入状態では選択した操作を実行できません。
japanese.BadTasks=ショートカットの指定が不正です。
japanese.Failed=処理が完了しませんでした。アプリの終了、同梱版、導入記録を確認してください。
english.Caption=Setup
english.Description=Bundled version: @@VERSION@@ (own-use offline evaluation)
english.New=Install
english.Repair=Repair exact version and launcher files
english.Update=Update to bundled version
english.Reinstall=Reinstall exact version and registration
english.Rollback=Roll back to compatible retained version
english.Recover=Recover interrupted update
english.RestoreState=Restore damaged version state
english.RestoreReceipt=Restore the active version's file receipt
english.BackupUninstaller=Save a recovery copy of the uninstaller
english.RestoreUninstaller=Restore the uninstaller from its saved copy
english.Uninstall=Uninstall (retain data and settings)
english.Instruction=Save and close the application, then select an operation. Data and settings are retained.
english.Run=Run
english.Confirm=Run the selected operation?
english.BadRegistration=Incomplete installation registration. No overwrite attempted.
english.NoAction=The selected operation is unavailable for this installation.
english.BadTasks=Invalid shortcut selection.
english.Failed=Operation did not complete. Check that the app is closed, the bundled version and installation records.
[Files]
Source: "{#ChildDir}\@@INSTALL_NAME@@"; Flags: dontcopy noencryption
Source: "{#ChildDir}\@@MAINTENANCE_NAME@@"; Flags: dontcopy noencryption
[Code]
var Choice: TInputOptionWizardPage;
    EntryState: Integer;
    FinishedOperation: Boolean;

function Canon(Path: String): String;
begin
  Result := Lowercase(ExpandFileName(Path));
  while (Length(Result)>3) and (Result[Length(Result)]='\') do
    Delete(Result,Length(Result),1);
end;

function RegistrationState: Integer;
var Existing: String; HasKey, HasArp: Boolean;
begin
  HasKey := RegKeyExists(HKCU,'Software\AppFactoryApps\@@APP_ID@@');
  HasArp := RegKeyExists(HKCU,'Software\Microsoft\Windows\CurrentVersion\Uninstall\{@@GUID@@}_is1');
  Result := -1;
  if (not HasKey) and (not HasArp) then begin
    Result := 0;
    Exit;
  end;
  if not (HasKey and HasArp) then Exit;
  if not RegQueryStringValue(HKCU,'Software\AppFactoryApps\@@APP_ID@@','InstallDir',Existing) then Exit;
  if Canon(Existing)<>Canon(ExpandConstant('{localappdata}\Programs\@@APP_ID@@')) then Exit;
  if not DirExists(Existing) then Exit;
  Result := 1;
end;

procedure InitializeWizard;
begin
  EntryState := RegistrationState;
  Choice := CreateInputOptionPage(wpWelcome, CustomMessage('Caption'),
    CustomMessage('Description'), CustomMessage('Instruction'), True, False);
  if EntryState=0 then Choice.Add(CustomMessage('New'))
  else if EntryState=1 then begin
    Choice.Add(CustomMessage('Repair'));
    Choice.Add(CustomMessage('Update'));
    Choice.Add(CustomMessage('Reinstall'));
    Choice.Add(CustomMessage('Rollback'));
    Choice.Add(CustomMessage('Recover'));
    Choice.Add(CustomMessage('RestoreState'));
    Choice.Add(CustomMessage('Uninstall'));
    Choice.Add(CustomMessage('RestoreReceipt'));
    Choice.Add(CustomMessage('BackupUninstaller'));
    Choice.Add(CustomMessage('RestoreUninstaller'));
  end
  else Choice.Add(CustomMessage('BadRegistration'));
  Choice.SelectedValueIndex := 0;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID=wpReady then WizardForm.NextButton.Caption := CustomMessage('Run');
end;

function ChildRun(Name, Digest, Args: String): Boolean;
var Path: String; ExitCode: Integer;
begin
  Result := False;
  ExtractTemporaryFile(Name);
  Path := ExpandConstant('{tmp}\')+Name;
  if Lowercase(GetSHA256OfFile(Path))<>Digest then Exit;
  if not Exec(Path,Args,ExpandConstant('{tmp}'),SW_SHOW,ewWaitUntilTerminated,ExitCode) then Exit;
  Result := ExitCode=0;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var Action, Args, Tasks, CommonArgs, MaintenanceAction: String; StateNow: Integer;
begin
  Result := '';
  if FinishedOperation then Exit;
  StateNow := RegistrationState;
  Result := CustomMessage('BadRegistration');
  if (EntryState<0) or (StateNow<>EntryState) then Exit;
  Result := CustomMessage('NoAction');
  if WizardSilent then Action := ExpandConstant('{param:AFOPERATION|}')
  else if EntryState=0 then Action := 'install'
  else if Choice.SelectedValueIndex=0 then Action := 'repair'
  else if Choice.SelectedValueIndex=1 then Action := 'update'
  else if Choice.SelectedValueIndex=2 then Action := 'reinstall'
  else if Choice.SelectedValueIndex=3 then Action := 'rollback'
  else if Choice.SelectedValueIndex=4 then Action := 'recover'
  else if Choice.SelectedValueIndex=5 then Action := 'restore-state'
  else if Choice.SelectedValueIndex=6 then Action := 'uninstall'
  else if Choice.SelectedValueIndex=7 then Action := 'restore-receipt'
  else if Choice.SelectedValueIndex=8 then Action := 'backup-uninstaller'
  else if Choice.SelectedValueIndex=9 then Action := 'restore-uninstaller'
  else Action := '';
  if EntryState=0 then begin
    if Action<>'install' then Exit;
  end else begin
    if (Action<>'repair') and (Action<>'update') and (Action<>'reinstall') and
       (Action<>'rollback') and (Action<>'recover') and (Action<>'restore-state') and
       (Action<>'uninstall') and (Action<>'restore-receipt') and
       (Action<>'backup-uninstaller') and (Action<>'restore-uninstaller') then Exit;
  end;
  Tasks := ExpandConstant('{param:TASKS|}');
  Result := CustomMessage('BadTasks');
  if (Tasks<>'') and (Tasks<>'desktopicon') and (Tasks<>'startup') and
     (Tasks<>'desktopicon,startup') and (Tasks<>'startup,desktopicon') then Exit;
  Result := CustomMessage('Failed');
  if not WizardSilent then
    if MsgBox(CustomMessage('Confirm'),mbConfirmation,MB_YESNO)<>IDYES then Exit;
  CommonArgs := '/NORESTART /LANG='+ActiveLanguage;
  try
    if Action<>'install' then begin
      MaintenanceAction := Action;
      if Action='reinstall' then MaintenanceAction := 'repair';
      Args := CommonArgs+' /AFMAINTENANCE='+MaintenanceAction;
      if WizardSilent then Args := Args+' /VERYSILENT /SUPPRESSMSGBOXES'
      else Args := Args+' /SILENT';
      if not ChildRun('@@MAINTENANCE_NAME@@','@@MAINTENANCE_DIGEST@@',Args) then Exit;
    end;
    if (Action='install') or (Action='reinstall') then begin
      Args := CommonArgs;
      if WizardSilent then begin
        Args := Args+' /VERYSILENT /SUPPRESSMSGBOXES';
        if Tasks<>'' then Args := Args+' /TASKS='+Tasks;
      end;
      if not ChildRun('@@INSTALL_NAME@@','@@INSTALL_DIGEST@@',Args) then Exit;
    end;
    FinishedOperation := True;
    Result := '';
  except
    Result := CustomMessage('Failed');
  end;
end;

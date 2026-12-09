# Local evaluation UI. No automatic trust configuration.
param([switch]$Smoke)
$ErrorActionPreference='Stop'
if ($env:OS -ne 'Windows_NT') { throw 'Windows only' }
if ([Threading.Thread]::CurrentThread.ApartmentState -ne 'STA') { throw 'Start Windows PowerShell in STA mode.' }
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$form=[Windows.Forms.Form]::new()
$form.Text='App Factory Signer - 本人用評価'
$form.StartPosition='CenterScreen'
$form.ClientSize=[Drawing.Size]::new(650,460)
$form.MinimumSize=[Drawing.Size]::new(620,470)
$form.Font=[Drawing.Font]::new('Meiryo UI',10)
$form.AutoScaleMode='Dpi'
$form.AllowDrop=$true
$layout=[Windows.Forms.TableLayoutPanel]::new()
$layout.Dock='Fill';$layout.Padding=[Windows.Forms.Padding]::new(18)
$layout.ColumnCount=1;$layout.RowCount=10
foreach($height in @(42,36,40,35,40,35,40,35,35)) {
    $null=$layout.RowStyles.Add([Windows.Forms.RowStyle]::new([Windows.Forms.SizeType]::Absolute,$height))
}
$null=$layout.RowStyles.Add([Windows.Forms.RowStyle]::new([Windows.Forms.SizeType]::Percent,100))
$form.Controls.Add($layout)
function Label([string]$Text) {
    $l=[Windows.Forms.Label]::new()
    $l.Text=$Text;$l.Dock='Fill';$l.TextAlign='MiddleLeft'
    return $l
}
function Button([string]$Text,[int]$Width=110) {
    $b=[Windows.Forms.Button]::new()
    $b.Text=$Text;$b.Width=$Width;$b.Height=28
    return $b
}
function Row($left,$right) {
    $r=[Windows.Forms.TableLayoutPanel]::new()
    $r.Dock='Fill';$r.ColumnCount=2;$r.RowCount=1
    $null=$r.ColumnStyles.Add([Windows.Forms.ColumnStyle]::new([Windows.Forms.SizeType]::Percent,100))
    $null=$r.ColumnStyles.Add([Windows.Forms.ColumnStyle]::new([Windows.Forms.SizeType]::Absolute,124))
    $left.Dock='Fill';$r.Controls.Add($left,0,0);$r.Controls.Add($right,1,0)
    return $r
}
$title=Label 'App Factory Signer'
$title.Font=[Drawing.Font]::new('Meiryo UI',19,[Drawing.FontStyle]::Bold)
$layout.Controls.Add($title,0,0)
$layout.Controls.Add((Label '本人用評価コピーの署名。信頼設定や一般公開は行いません。'),0,1)
$combo=[Windows.Forms.ComboBox]::new()
$combo.DropDownStyle='DropDownList'
$new=Button '証明書を作成'
$layout.Controls.Add((Row $combo $new),0,2)
$layout.Controls.Add((Label '署名する自己所有のEXE（ドラッグ＆ドロップ可）'),0,3)
$inputBox=[Windows.Forms.TextBox]::new()
$inputBox.ReadOnly=$true
$browse=Button '参照…'
$layout.Controls.Add((Row $inputBox $browse),0,4)
$layout.Controls.Add((Label '別途確認した元EXEのSHA-256（64桁）'),0,5)
$hashBox=[Windows.Forms.TextBox]::new()
$hashBox.Dock='Fill';$hashBox.MaxLength=64
$layout.Controls.Add($hashBox,0,6)
$own=[Windows.Forms.CheckBox]::new()
$own.Text='自分が所有・確認した未署名の成果物です。';$own.Dock='Fill'
$layout.Controls.Add($own,0,7)
$sign=Button '別名コピーに署名' 165
$sign.Anchor='Right'
$layout.Controls.Add($sign,0,8)
$status=Label '証明書とファイル、SHA-256を確認してから署名します。'
$status.TextAlign='TopLeft'
$layout.Controls.Add($status,0,9)

$script:certs=@()
function RefreshCerts {
    $combo.Items.Clear()
    $script:certs=@(Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert | Where-Object {
        $_.HasPrivateKey -and $_.FriendlyName -like 'AF-Windows local: *' -and $_.Subject -eq $_.Issuer -and $_.NotAfter -gt (Get-Date)
    })
    foreach($c in $script:certs) {
        $null=$combo.Items.Add("$($c.Subject) | $($c.NotAfter.ToString('yyyy-MM-dd')) | $($c.Thumbprint.Substring(0,12))")
    }
    if ($combo.Items.Count -eq 1) { $combo.SelectedIndex=0 }
}
function ShowError($message) {
    [void][Windows.Forms.MessageBox]::Show($form,[string]$message,'App Factory Signer','OK','Warning')
}
function SetInput([string]$path) {
    $inputBox.Text=$path
    $hashBox.Clear()
    $own.Checked=$false
    $status.Text='独立して確認した元EXEのSHA-256を入力してください。'
}
$new.Add_Click({
    if ([Windows.Forms.MessageBox]::Show($form,'非エクスポートの自己署名証明書を現在のユーザーの個人ストアに作成します。信頼設定は変更しません。','証明書を作成','YesNo','Question','Button2') -ne 'Yes') { return }
    try {
        $c=& "$PSScriptRoot\New-AFLocalSigningCertificate.ps1" -Confirm:$false
        RefreshCerts
        for($i=0;$i -lt $script:certs.Count;$i++) { if($script:certs[$i].Thumbprint -eq $c.Thumbprint){$combo.SelectedIndex=$i} }
        $status.Text="証明書を作成しました。自動信頼なし。 $($c.Thumbprint)"
    } catch { ShowError $_.Exception.Message }
})
$browse.Add_Click({
    $dialog=[Windows.Forms.OpenFileDialog]::new()
    $dialog.Filter='Windows executable (*.exe)|*.exe'
    try { if($dialog.ShowDialog($form) -eq 'OK'){SetInput $dialog.FileName} } finally {$dialog.Dispose()}
})
$form.Add_DragEnter({
    param($sender,$eventArgs)
    if ($eventArgs.Data.GetDataPresent([Windows.Forms.DataFormats]::FileDrop)) {
        $eventArgs.Effect=[Windows.Forms.DragDropEffects]::Copy
    }
})
$form.Add_DragDrop({
    param($sender,$eventArgs)
    $files=@($eventArgs.Data.GetData([Windows.Forms.DataFormats]::FileDrop))
    if($files.Count -eq 1 -and [IO.Path]::GetExtension($files[0]) -eq '.exe'){SetInput $files[0]}
    else {ShowError 'EXEを1個選択してください。'}
})
$sign.Add_Click({
    try {
        if ($combo.SelectedIndex -lt 0 -or !$own.Checked -or $hashBox.Text -notmatch '^[A-Fa-f0-9]{64}$') {throw '証明書・元ハッシュ・所有確認を入力してください。'}
        $item=Get-Item -LiteralPath $inputBox.Text -Force
        if($item.Length -gt 250000000) {throw 'この評価UIは250MB以下のEXEに対応します。'}
        $save=[Windows.Forms.SaveFileDialog]::new()
        $save.Filter='Windows executable (*.exe)|*.exe'
        $save.InitialDirectory=$item.DirectoryName
        $save.FileName=$item.BaseName+'-local-signed.exe'
        $save.OverwritePrompt=$true
        try {if($save.ShowDialog($form) -ne 'OK'){return};$dest=$save.FileName} finally {$save.Dispose()}
        $selected=$script:certs[$combo.SelectedIndex]
        if ([Windows.Forms.MessageBox]::Show($form,("元EXEは変更せず別名コピーを署名します。一般配布しないでください。"+[Environment]::NewLine+"証明書: $($selected.Thumbprint)"),'署名確認','YesNo','Question','Button2') -ne 'Yes'){return}
        $form.UseWaitCursor=$true;$sign.Enabled=$false
        $status.Text='署名と検証を行っています…';$form.Refresh()
        $r=& "$PSScriptRoot\Sign-AFLocalExecutableCopy.ps1" -InputFile $item.FullName -ExpectedSha256 $hashBox.Text -CertificateThumbprint $selected.Thumbprint -OutputFile $dest -OwnReviewedArtifact -Confirm:$false
        $trust=if($r.TrustVerified){'Windows信頼確認済み'}else{'Windows信頼未確認'}
        $status.Text="署名コピー作成: $($r.WindowsStatus) / $trust"+[Environment]::NewLine+$r.Path
        [void][Windows.Forms.MessageBox]::Show($form,("$trust"+[Environment]::NewLine+"署名後SHA256: $($r.OutputSha256)"+[Environment]::NewLine+'一般配布用署名ではありません。'),'署名結果','OK','Information')
    } catch {ShowError $_.Exception.Message;$status.Text='署名処理を完了できませんでした。'}
    finally {$form.UseWaitCursor=$false;$sign.Enabled=$true}
})
try {
    if ($Smoke) {
        if($layout.Controls.Count -ne 10 -or !$form.AllowDrop -or $hashBox.MaxLength -ne 64){throw 'GUI controls missing'}
        $form.CreateControl()
        Write-Host 'Local signer GUI construction passed; no certificate or file created.'
    } else {
        RefreshCerts
        [Windows.Forms.Application]::Run($form)
    }
} finally {$form.Dispose()}

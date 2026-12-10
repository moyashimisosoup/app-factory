// App-specific, evaluation-only native bootstrap. No Python or pwsh 7 needed.
// Build with .NET Framework 4.8, /target:winexe and embedded original PE gate.
using System;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Forms;

internal static class Bootstrap {
    internal const string App=@@APP@@, Url=@@URL@@, Asset=@@ASSET@@, Hash=@@HASH@@, Pin=@@PIN@@;
    internal const long Size=@@SIZE@@;
    internal const string Gate="verify_windows_signatures.ps1";
    static readonly string[] Hosts={"github.com","release-assets.githubusercontent.com","objects.githubusercontent.com"};

    static void Need(bool value) { if(!value) throw new InvalidDataException("Verification failed."); }
    static void PlainDirectory(string path) {
        var dir=new DirectoryInfo(Path.GetFullPath(path));
        while(dir!=null) {
            Need(dir.Exists && (dir.Attributes & FileAttributes.ReparsePoint)==0);
            dir=dir.Parent;
        }
    }
    internal static string NewStage() {
        string root=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        PlainDirectory(root);
        string stage=Path.Combine(root,"AF-Setup-"+Guid.NewGuid().ToString("N"));
        Need(!Directory.Exists(stage) && !File.Exists(stage));
        Directory.CreateDirectory(stage);
        PlainDirectory(stage);
        return stage;
    }
    internal static void Clean(string stage) {
        if(stage==null) return;
        try {
            PlainDirectory(stage);
            foreach(string name in new[]{Asset,Gate,"allowlist.json"}) {
                string path=Path.Combine(stage,name);
                if(File.Exists(path) && (File.GetAttributes(path)&FileAttributes.ReparsePoint)==0)
                    File.Delete(path);
            }
            Directory.Delete(stage,false);
        } catch { /* leave isolated files, never recurse */ }
    }
    static void Guard(Uri uri) {
        Need(uri.Scheme=="https" && uri.Port==443 && String.IsNullOrEmpty(uri.UserInfo)
            && String.IsNullOrEmpty(uri.Fragment) && Array.IndexOf(Hosts,uri.Host)>=0);
    }
    internal static void Download(string stage, BackgroundWorker worker) {
        var clock=Stopwatch.StartNew();
        Uri uri=new Uri(Url);
        for(int redirects=0;redirects<=5;redirects++) {
            if(worker.CancellationPending) throw new OperationCanceledException();
            Need(clock.Elapsed.TotalSeconds<=120);
            Guard(uri);
            var req=(HttpWebRequest)WebRequest.Create(uri);
            req.AllowAutoRedirect=false; req.Timeout=10000; req.ReadWriteTimeout=10000;
            req.UseDefaultCredentials=false; req.Credentials=null;
            req.UserAgent="AppFactory-Windows-Evaluation"; req.Headers[HttpRequestHeader.AcceptEncoding]="identity";
            using(var res=(HttpWebResponse)req.GetResponse()) {
                int code=(int)res.StatusCode;
                if(code>=300 && code<400) {
                    string next=res.Headers[HttpResponseHeader.Location];
                    Need(!String.IsNullOrEmpty(next) && redirects<5);
                    uri=new Uri(uri,next); Guard(uri); continue;
                }
                Need(code==200 && (res.ContentLength<0 || res.ContentLength==Size));
                Need(String.IsNullOrEmpty(res.ContentEncoding) || res.ContentEncoding=="identity");
                using(var input=res.GetResponseStream())
                using(var output=new FileStream(Path.Combine(stage,Asset),FileMode.CreateNew,FileAccess.Write,FileShare.None)) {
                    long total=0; int last=-1; byte[] buf=new byte[65536];
                    while(true) {
                        if(worker.CancellationPending) throw new OperationCanceledException();
                        Need(clock.Elapsed.TotalSeconds<=120);
                        int n=input.Read(buf,0,buf.Length); if(n==0) break;
                        total+=n; Need(total<=Size); output.Write(buf,0,n);
                        int percent=(int)(100*total/Size);
                        if(percent!=last) { worker.ReportProgress(percent); last=percent; }
                    }
                    Need(total==Size);
                }
                return;
            }
        }
        throw new InvalidDataException("Too many redirects.");
    }
    internal static bool BytesMatch(string file) {
        if(!File.Exists(file) || (File.GetAttributes(file)&FileAttributes.ReparsePoint)!=0) return false;
        using(var stream=new FileStream(file,FileMode.Open,FileAccess.Read,FileShare.Read))
        using(var sha=SHA256.Create()) {
            return stream.Length==Size && BitConverter.ToString(sha.ComputeHash(stream)).Replace("-","").ToLowerInvariant()==Hash;
        }
    }
    static string Q(string s) {
        Need(!s.Contains("\"")&&!s.EndsWith("\\"));
        return "\""+s+"\"";
    }
    internal static bool SignatureValid(string stage) {
        PlainDirectory(stage);
        string path=Path.Combine(stage,Asset);
        Need(BytesMatch(path));
        string gate=Path.Combine(stage,Gate), list=Path.Combine(stage,"allowlist.json");
        using(var source=Assembly.GetExecutingAssembly().GetManifestResourceStream(Gate))
        using(var output=new FileStream(gate,FileMode.CreateNew,FileAccess.Write,FileShare.None)) {
            Need(source!=null); source.CopyTo(output);
        }
        using(var stream=new FileStream(list,FileMode.CreateNew,FileAccess.Write,FileShare.None))
        using(var writer=new StreamWriter(stream,new UTF8Encoding(false))) writer.Write("[\""+Asset+"\"]");
        string shell=Path.Combine(Environment.SystemDirectory,@"WindowsPowerShell\v1.0\powershell.exe");
        Need(File.Exists(shell));
        var start=new ProcessStartInfo(shell,"-NoProfile -NonInteractive -File "+Q(gate)
            +" -Root "+Q(stage)+" -Allowlist "+Q(list)+" -ExpectedSignerSha256 "+Pin);
        start.UseShellExecute=false; start.CreateNoWindow=true; start.WorkingDirectory=stage;
        start.EnvironmentVariables["PSModulePath"]=Path.Combine(Path.GetDirectoryName(shell),"Modules");
        using(var p=Process.Start(start)) {
            if(!p.WaitForExit(180000)) { p.Kill(); p.WaitForExit(); return false; }
            return p.ExitCode==0 && BytesMatch(path);
        }
    }
    internal static int Install(string stage) {
        string file=Path.Combine(stage,Asset);
        // Recheck final bytes immediately before launch. Same-user hostile
        // processes are out of scope; no new runtime trust settings are accepted.
        Need(BytesMatch(file));
        var start=new ProcessStartInfo(file);
        start.UseShellExecute=false; start.WorkingDirectory=stage;
        using(var p=Process.Start(start)) { p.WaitForExit(); return p.ExitCode; }
    }
    [STAThread] static int Main(string[] args) {
        ServicePointManager.SecurityProtocol=SecurityProtocolType.Tls12;
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        if(args.Length==1 && args[0]=="--smoke") {
            using(var f=new SetupForm()) { f.CreateControl(); return 0; }
        }
#if AF_FIXTURE
        // Only compiled into the hosted fixture, never into normal bootstrap.
        if(args.Length==2 && args[0]=="--fixture-verify") {
            string stage=null;
            try {
                stage=NewStage();
                File.Copy(args[1],Path.Combine(stage,Asset),false);
                if(!BytesMatch(Path.Combine(stage,Asset))) return 2;
                return SignatureValid(stage)?0:3;
            } catch { return 4; } finally { Clean(stage); }
        }
#endif
        if(args.Length!=0) return 2;
        Application.Run(new SetupForm());
        return 0;
    }
}
internal sealed class SetupForm : Form {
    readonly Label status;
    readonly ProgressBar progress;
    readonly Button action,cancel;
    BackgroundWorker worker;
    string stage;
    bool ready, installing;
    public SetupForm() {
        Text="アプリのセットアップ（評価版）";
        ClientSize=new Size(480,225);
        FormBorderStyle=FormBorderStyle.FixedDialog; MaximizeBox=false;
        StartPosition=FormStartPosition.CenterScreen;
        Font=new Font("Yu Gothic UI",10);
        var name=new Label {Text=Bootstrap.App,Left=22,Top=20,Width=436,Height=36,Font=new Font("Yu Gothic UI",16,FontStyle.Bold)};
        status=new Label {Text="承認済みの導入パッケージを取得します。",Left=22,Top=72,Width=436,Height=48};
        progress=new ProgressBar {Left=22,Top=128,Width=436,Height=14};
        action=new Button {Text="取得して確認",Left=304,Top=165,Width=154,Height=35};
        cancel=new Button {Text="中止",Left=210,Top=165,Width=84,Height=35,Enabled=false};
        Controls.AddRange(new Control[]{name,status,progress,action,cancel});
        action.Click+=delegate { if(ready) BeginInstall(); else BeginDownload(); };
        cancel.Click+=delegate { if(worker!=null && worker.IsBusy && !installing) {
            worker.CancelAsync(); cancel.Enabled=false; status.Text="通信・検証の終了を待っています。";
        } else if(ready) { Bootstrap.Clean(stage); stage=null; ready=false; Reset("中止しました。"); } };
        FormClosing+=delegate(object s,FormClosingEventArgs e) {
            if(worker!=null && worker.IsBusy) { e.Cancel=true; if(!installing) worker.CancelAsync(); }
            else { Bootstrap.Clean(stage); stage=null; }
        };
    }
    void Reset(string text) {
        action.Text="取得して確認"; action.Enabled=true; cancel.Enabled=false;
        progress.Style=ProgressBarStyle.Continuous; progress.Value=0; status.Text=text;
    }
    void BeginDownload() {
        if(worker!=null && worker.IsBusy) return;
        Bootstrap.Clean(stage); stage=null; ready=false;
        action.Enabled=false; cancel.Enabled=true; progress.Value=0; status.Text="取得しています。";
        worker=new BackgroundWorker {WorkerReportsProgress=true,WorkerSupportsCancellation=true};
        worker.ProgressChanged+=delegate(object s,ProgressChangedEventArgs e) {
            progress.Value=e.ProgressPercentage;
            status.Text=e.ProgressPercentage==100?"電子署名を確認しています。":"ダウンロード中："+e.ProgressPercentage+"%";
        };
        worker.DoWork+=delegate(object s,DoWorkEventArgs e) {
            try {
                stage=Bootstrap.NewStage();
                Bootstrap.Download(stage,worker);
                if(worker.CancellationPending) throw new OperationCanceledException();
                if(!Bootstrap.BytesMatch(Path.Combine(stage,Bootstrap.Asset)) || !Bootstrap.SignatureValid(stage))
                    throw new InvalidDataException("Untrusted package.");
                if(worker.CancellationPending) throw new OperationCanceledException();
            } catch(OperationCanceledException) { e.Cancel=true; }
        };
        worker.RunWorkerCompleted+=delegate(object s,RunWorkerCompletedEventArgs e) {
            if(e.Cancelled || worker.CancellationPending || e.Error!=null) {
                Bootstrap.Clean(stage); stage=null;
                Reset(e.Cancelled||worker.CancellationPending?"中止しました。":"取得または署名確認に失敗しました。再試行できます。");
            } else { ready=true; progress.Value=100; action.Text="インストール"; action.Enabled=true;
                     cancel.Enabled=true; status.Text="確認が完了しました。インストールを開始できます。"; }
        };
        worker.RunWorkerAsync();
    }
    void BeginInstall() {
        if(!ready) return;
        ready=false; installing=true; cancel.Enabled=false; action.Enabled=false;
        status.Text="インストーラーを実行しています。"; progress.Style=ProgressBarStyle.Marquee;
        worker=new BackgroundWorker();
        worker.DoWork+=delegate(object s,DoWorkEventArgs e) { e.Result=Bootstrap.Install(stage); };
        worker.RunWorkerCompleted+=delegate(object s,RunWorkerCompletedEventArgs e) {
            installing=false; Bootstrap.Clean(stage); stage=null;
            if(e.Error==null && (int)e.Result==0) { status.Text="導入パッケージの処理が完了しました。"; Close(); }
            else Reset("導入が完了しませんでした。再試行できます。");
        };
        worker.RunWorkerAsync();
    }
}

// Stable launcher candidate: app-specific identity, no network, no shell.
// The application must package the verified worker and trusted profile beside it.
using System;
using System.Diagnostics;
using System.IO;
using System.Threading;
[assembly: System.Reflection.AssemblyFileVersion("@@VERSION@@.0")]
class AFLauncher {
  static string Q(string s) {
    if (s.IndexOf('"') >= 0 || s.EndsWith("\\")) throw new ArgumentException();
    return "\"" + s + "\"";
  }
  static int Main() {
    try {
      string dir=AppDomain.CurrentDomain.BaseDirectory;
      string worker=Path.Combine(dir,"af-update-worker.exe");
      string profile=Path.Combine(dir,"app-dist.json");
      string root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"@@APP_ID@@","managed");
      if (!File.Exists(worker) || !File.Exists(profile)) return 2;
      using (var mutex=new Mutex(false,@"Local\AppFactoryApps.@@APP_ID@@")) {
        var info=new ProcessStartInfo(worker,"--profile "+Q(profile)+" --managed-root "+Q(root)+" launch");
        info.UseShellExecute=false; info.WorkingDirectory=dir;
        using (var child=Process.Start(info)) { child.WaitForExit(); return child.ExitCode; }
      }
    } catch { return 2; }
  }
}

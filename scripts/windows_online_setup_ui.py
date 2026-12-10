"""Japanese evaluation Setup UI. No production distribution or trust enrollment."""
from __future__ import annotations
import argparse
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
import uuid
import windows_dist as w
import windows_signed_feed as signed
import windows_online_prepare as online
import windows_online_install as install
import windows_update_core as core

LABELS = {
    "checking-installed-state": "インストール状況を確認しています",
    "checking-releases": "最新版を確認しています",
    "authenticating-and-downloading": "配布情報を取得しています",
    "verifying-manifest-signature": "配布元の電子署名を確認しています",
    "verifying-downloaded-package": "取得したファイルを検証しています",
    "rechecking-before-handoff": "取得内容を再確認しています",
    "verified-handoff-candidate": "導入前の確認が完了しました",
    "rechecking-before-install": "導入の最終確認をしています",
    "installing-staged-version": "インストールしています",
    "verifying-staged-publisher": "実行ファイルの電子署名を確認しています",
    "testing-isolated-launch": "試験起動しています",
    "installed-preview": "インストールが完了しました",
    "no-eligible-newer-release": "新しい対象バージョンはありません",
}

class Cancelled(Exception):
    pass

class Boundary:
    """Cancellation and commit start are mutually exclusive."""
    def __init__(self):
        self.lock = threading.Lock()
        self.cancelled = False
        self.committed = False

    def cancel(self):
        with self.lock:
            if self.committed:
                return False
            self.cancelled = True
            return True

    def check(self):
        with self.lock:
            if self.cancelled:
                raise Cancelled()

    def begin(self):
        with self.lock:
            if self.cancelled:
                raise Cancelled()
            self.committed = True

class Setup:
    def __init__(self, root, profile=None, policy=None, pin=None, managed=None, downloads=None, prepare_local=None):
        self.root, self.profile, self.policy, self.pin = root, profile, policy, pin
        self.managed, self.downloads = managed, downloads
        self.prepare_local = prepare_local
        self.events = queue.Queue()
        self.boundary = None
        self.busy = False
        root.title("アプリのセットアップ（評価版）")
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.close)
        frame = ttk.Frame(root, padding=24)
        frame.grid(sticky="nsew")
        name = profile["display_name"] if profile else "サンプルアプリ"
        ttk.Label(frame, text=name, font=("Yu Gothic UI", 18, "bold")).grid(sticky="w")
        ttk.Label(frame, text="最新版を取得し、署名を検証してインストールします。", wraplength=420).grid(sticky="w", pady=(8, 3))
        ttk.Label(frame, text="評価版・一般配布不可", foreground="#666666").grid(sticky="w")
        self.status = tk.StringVar(value="準備ができました。")
        ttk.Label(frame, textvariable=self.status, wraplength=420).grid(sticky="w", pady=(22, 8))
        self.bar = ttk.Progressbar(frame, length=420, maximum=100)
        self.bar.grid(sticky="ew")
        self.detail = tk.StringVar(value="")
        ttk.Label(frame, textvariable=self.detail).grid(sticky="w", pady=(5, 18))
        row = ttk.Frame(frame)
        row.grid(sticky="e")
        self.recover_button = ttk.Button(row, text="復旧", command=self.recover, state="disabled")
        self.recover_button.pack(side="left", padx=4)
        self.cancel_button = ttk.Button(row, text="中止", command=self.cancel, state="disabled")
        self.cancel_button.pack(side="left", padx=4)
        self.start_button = ttk.Button(row, text="取得してインストール", command=self.start)
        self.start_button.pack(side="left", padx=4)
        root.after(70, self.poll)

    def close(self):
        if self.busy:
            self.cancel()
            return
        self.root.destroy()

    def cancel(self):
        if self.boundary and self.boundary.cancel():
            self.cancel_button.configure(state="disabled")
            self.status.set("中止しています。通信の終了を待っています。")

    def set_busy(self, cancellable):
        self.busy = True
        self.start_button.configure(state="disabled")
        self.recover_button.configure(state="disabled")
        self.cancel_button.configure(state="normal" if cancellable else "disabled")
        self.bar.configure(mode="indeterminate")
        self.bar.start(12)
        self.detail.set("")

    def start(self):
        if self.busy or self.profile is None:
            return
        if not messagebox.askyesno("インストール", "配布元への接続と、検証済み最新版の導入を許可しますか？"):
            return
        self.boundary = Boundary()
        self.set_busy(True)
        self.status.set("最新版を確認しています")
        threading.Thread(target=self.run, daemon=False).start()

    def run(self):
        b = self.boundary
        folder = self.downloads / ("setup-" + uuid.uuid4().hex)
        last_percent = None
        def progress(stage, **kw):
            nonlocal last_percent
            b.check()
            if stage == "downloading-bytes":
                total = kw["total"]
                percent = int(100 * kw["received"] / total) if total else None
                key = (kw["asset"], percent)
                if key == last_percent:
                    return
                last_percent = key
            self.events.put(("progress", stage, kw))
        try:
            b.check()
            if self.prepare_local:
                self.prepare_local()
            b.check()
            prepared = online.prepare(self.profile, self.policy, self.managed, folder,
                                      confirm_network=True, progress=progress)
            b.check()
            if prepared["status"] == "no-eligible-newer-release":
                self.events.put(("done", "新しい対象バージョンはありません。"))
                return
            target = dict(self.profile, version=prepared["version"])
            b.begin()
            self.events.put(("commit",))
            result = install.apply_prepared(target, self.policy, self.pin, self.managed, folder,
                                            confirm_install=True, progress=progress)
            self.events.put(("done", "インストール完了： " + result["active"]))
        except Cancelled:
            self.events.put(("done", "中止しました。インストールは変更していません。"))
        except Exception:
            self.events.put(("error", "処理を完了できませんでした。通信・署名・復旧状態を確認してください。"))

    def recover(self):
        if self.busy or self.profile is None or not self.managed.exists():
            return
        if not messagebox.askyesno("復旧", "中断した更新を隔離し、確認済みの旧版を保持しますか？"):
            return
        self.boundary = None
        self.set_busy(False)
        self.status.set("復旧しています")
        def run():
            try:
                if self.prepare_local:
                    self.prepare_local()
                core.recover(self.managed, self.profile, confirm=True)
                self.events.put(("done", "復旧確認完了。再試行できます。"))
            except Exception:
                self.events.put(("error", "復旧できませんでした。現在のデータを保持しています。"))
        threading.Thread(target=run, daemon=False).start()

    def poll(self):
        try:
            while True:
                event = self.events.get_nowait()
                kind = event[0]
                if kind == "progress":
                    stage, info = event[1:]
                    if self.boundary and self.boundary.cancelled:
                        continue
                    if stage == "downloading-bytes":
                        self.bar.stop()
                        self.bar.configure(mode="determinate")
                        total = info["total"]
                        percent = min(100, int(info["received"] * 100 / total)) if total else 0
                        self.bar["value"] = percent
                        self.status.set("ダウンロードしています")
                        self.detail.set(f"{info['received']:,} / {total:,} バイト  ({percent}%)" if total else "")
                    else:
                        self.bar.configure(mode="indeterminate")
                        self.bar.start(12)
                        self.status.set(LABELS.get(stage, "検証しています"))
                        self.detail.set("")
                elif kind == "commit":
                    self.cancel_button.configure(state="disabled")
                    self.detail.set("導入中は中止できません。")
                elif kind in ("done", "error"):
                    self.busy = False
                    self.bar.stop()
                    self.bar.configure(mode="determinate")
                    self.bar["value"] = 100 if kind == "done" and event[1].startswith("インストール完了") else 0
                    self.status.set(event[1])
                    self.detail.set("")
                    self.start_button.configure(state="normal")
                    self.cancel_button.configure(state="disabled")
                    self.recover_button.configure(state="normal" if kind == "error" and self.managed and self.managed.exists() else "disabled")
        except queue.Empty:
            pass
        self.root.after(70, self.poll)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--smoke", action="store_true")
    for name in ("profile", "policy", "managed-root", "download-root"):
        p.add_argument("--"+name, type=Path)
    p.add_argument("--pe-signer-sha256")
    a = p.parse_args()
    if a.smoke:
        for name in ("verify_windows_manifest.ps1", "verify_windows_signatures.ps1"):
            if not Path(__file__).resolve().with_name(name).is_file():
                return 2
        root = tk.Tk()
        Setup(root)
        root.update_idletasks()
        root.destroy()
        return 0
    if not all((a.profile, a.policy, a.managed_root, a.download_root, a.pe_signer_sha256)):
        p.error("Reviewed local profile, policy, signer pin and dedicated roots are required.")
    try:
        profile, policy = w.read_json(a.profile), w.read_json(a.policy)
        signed.validate_policy(profile, policy)
        install.validate_pin(a.pe_signer_sha256)
        managed, downloads = install.separate_paths(a.managed_root, a.download_root)
        core.plain(core.path_root(downloads), True)
    except (OSError, ValueError, TypeError):
        p.error("Invalid local evaluation configuration.")
    root = tk.Tk()
    Setup(root, profile, policy, a.pe_signer_sha256, managed, downloads)
    root.mainloop()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

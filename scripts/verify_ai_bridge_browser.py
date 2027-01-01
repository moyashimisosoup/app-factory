"""Run the Factory-only browser boundary smoke on loopback; no real records."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1] / "evaluation" / "ai-bridge"
ALLOW = {"/boundary.browser.html", "/boundary.browser.mjs", "/boundary.mjs",
         "/lexical-vectors.synthetic.json"}

class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ALLOW:
            self.send_error(404)
            return
        super().do_GET()

    def end_headers(self):
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; connect-src 'self'; "
                         "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass

def main():
    chrome = next((p for name in ("google-chrome", "google-chrome-stable", "chromium")
                   if (p := shutil.which(name))), None)
    if not chrome:
        raise SystemExit("Chrome required for browser smoke; no silent skip")
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        with tempfile.TemporaryDirectory(prefix="af-ai-bridge-browser-") as profile:
            url = f"http://127.0.0.1:{server.server_port}/boundary.browser.html"
            cmd = [chrome, "--headless", "--disable-gpu", "--disable-dev-shm-usage",
                   "--disable-background-networking", "--no-first-run",
                   "--no-default-browser-check", f"--user-data-dir={profile}",
                   "--virtual-time-budget=10000", "--dump-dom", url]
            outcome = subprocess.run(cmd, text=True, capture_output=True,
                                     timeout=60, check=False)
            expected = '<output id="result">PASS:31 shared vectors + routing/timezone</output>'
            if outcome.returncode or expected not in outcome.stdout:
                raise SystemExit("Browser boundary smoke did not report PASS")
            print("Browser boundary smoke PASS: 31 shared vectors + routing/timezone")
    finally:
        server.shutdown()
        server.server_close()
        worker.join()

if __name__ == "__main__":
    main()

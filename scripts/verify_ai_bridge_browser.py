"""Run the Factory-only browser boundary and IndexedDB checks on loopback."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1] / "evaluation" / "ai-bridge"
ALLOW = {"/boundary.browser.html", "/boundary.browser.mjs", "/boundary.mjs",
         "/lexical-vectors.synthetic.json", "/commit-receipt.browser.html",
         "/commit-receipt.browser.mjs", "/commit-receipt.mjs", "/draft-controller.mjs"}
CASES = (
    ("boundary.browser.html", "31 shared vectors + routing/timezone"),
    ("commit-receipt.browser.html", "IndexedDB abort, concurrency, conflict and reload"),
)

class Handler(SimpleHTTPRequestHandler):
    def empty_response(self, status):
        try:
            self.send_response(status)
            self.end_headers()
        except ConnectionError:
            pass  # A closing or reloading document can abandon the request.

    def do_GET(self):
        if self.path == "/commit-receipt-wait":
            # Keep the browser load pending through the actual IndexedDB I/O
            # and reload. The final document signals after setting its output.
            finished = self.server.receipt_finished.wait(20)
            self.empty_response(204 if finished else 504)
            return
        if self.path not in ALLOW:
            self.empty_response(404)
            return
        super().do_GET()

    def do_POST(self):
        if self.path != "/commit-receipt-done":
            self.empty_response(404)
            return
        self.server.receipt_finished.set()
        self.empty_response(204)

    def end_headers(self):
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; script-src 'self'; connect-src 'self'; img-src 'self'; "
                         "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chrome", help="Path to the Chrome executable")
    chrome = parser.parse_args().chrome or next((p for name in ("google-chrome", "google-chrome-stable", "chromium")
                   if (p := shutil.which(name))), None)
    if not chrome:
        raise SystemExit("Chrome required for browser smoke; no silent skip")
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
    server.receipt_finished = threading.Event()
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        for page, label in CASES:
            with tempfile.TemporaryDirectory(prefix="af-ai-bridge-browser-") as profile:
                url = f"http://127.0.0.1:{server.server_port}/{page}"
                cmd = [chrome, "--headless", "--disable-gpu", "--disable-dev-shm-usage",
                       "--disable-background-networking", "--no-first-run",
                       "--no-default-browser-check", f"--user-data-dir={profile}"]
                if page == "boundary.browser.html":
                    cmd.append("--virtual-time-budget=10000")
                cmd.extend(["--dump-dom", url])
                outcome = subprocess.run(cmd, text=True, capture_output=True,
                                         timeout=60, check=False)
                expected = f'<output id="result">PASS:{label}</output>'
                if outcome.returncode or expected not in outcome.stdout:
                    marker = outcome.stdout.partition('<output id="result">')[2].partition("</output>")[0]
                    raise SystemExit(f"{page} did not report PASS (Chrome exit {outcome.returncode}): {marker}")
                print(f"Browser PASS: {label}")
    finally:
        server.shutdown()
        server.server_close()
        worker.join()

if __name__ == "__main__":
    main()

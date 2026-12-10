import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import windows_public_feed as feed
try:
    from windows_online_setup_ui import Boundary, Cancelled
except ModuleNotFoundError as e:
    if e.name not in ("tkinter", "_tkinter"):
        raise
    Boundary = None

class Bytes(io.BytesIO):
    def geturl(self):
        return "https://github.com/fixture"

class ProgressTests(unittest.TestCase):
    def test_byte_progress_and_stop(self):
        raw = b"x" * 70000
        events = []
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/"file"
            with patch.object(feed, "build_opener") as opener:
                opener.return_value.open.return_value = Bytes(raw)
                feed.stream("https://github.com/fixture", feed.ASSET_HOSTS, len(raw),
                            destination=out, expected_size=len(raw),
                            expected_sha=hashlib.sha256(raw).hexdigest(),
                            progress=lambda done,total: events.append((done,total)))
            self.assertEqual(events, [(0,70000),(65536,70000),(70000,70000)])
            self.assertEqual(out.read_bytes(), raw)
            def stop(done,total):
                if done:
                    raise RuntimeError("cancelled")
            partial = Path(d)/"partial"
            with patch.object(feed, "build_opener") as opener:
                opener.return_value.open.return_value = Bytes(raw)
                with self.assertRaisesRegex(RuntimeError, "cancelled"):
                    feed.stream("https://github.com/fixture", feed.ASSET_HOSTS, len(raw),
                                destination=partial, expected_size=len(raw), progress=stop)
            self.assertEqual(partial.stat().st_size, 65536)

    @unittest.skipIf(Boundary is None, "Tk unavailable on this host")
    def test_cancel_and_commit_are_exclusive(self):
        b = Boundary()
        self.assertTrue(b.cancel())
        with self.assertRaises(Cancelled):
            b.begin()
        b = Boundary()
        b.begin()
        self.assertFalse(b.cancel())
        b.check()

if __name__ == "__main__":
    unittest.main()

import binascii
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
import zlib

import windows_icon_pack as ico


def chunk(kind, payload):
    return (struct.pack(">I", len(payload)) + kind + payload
            + struct.pack(">I", binascii.crc32(kind + payload) & 0xffffffff))


def png(size, *, transparent=False, filter_byte=0, extra=b""):
    first = bytes((7, 13, 29, 0))
    other = bytes((30, 60, 120, 0 if transparent else 255))
    row = first + other * (size - 1)
    pixels = (bytes([filter_byte]) + row) * size + extra
    return (ico.PNG_SIGNATURE
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(pixels))
            + chunk(b"IEND", b""))


class WindowsIconTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.out = self.root / "sample.ico"
        for n in ico.SIZES:
            (self.root / f"icon-{n}.png").write_bytes(png(n))

    def test_exact_directory_and_dib(self):
        raw = ico.pack(self.root)
        self.assertEqual(struct.unpack_from("<HHH", raw), (0, 1, 7))
        end = 6 + 16 * 7
        for i, size in enumerate(ico.SIZES):
            w, h, colors, reserved, planes, bpp, length, offset = struct.unpack_from(
                "<BBBBHHII", raw, 6 + 16 * i)
            self.assertEqual((w, h, colors, reserved, planes, bpp),
                             (size % 256, size % 256, 0, 0, 1, 32))
            self.assertEqual(offset, end)
            end += length
            if size == 256:
                self.assertEqual(raw[offset:end], png(256))
            else:
                self.assertEqual(struct.unpack_from("<IiiHH", raw, offset),
                                 (40, size, 2 * size, 1, 32))
                self.assertEqual(raw[offset + 40:offset + 48],
                                 bytes((29, 13, 7, 0, 120, 60, 30, 255)))
                mask_at = offset + 40 + size * size * 4
                self.assertEqual(raw[mask_at], 128)
                self.assertEqual(length, 40 + size * size * 4 + size * ((size + 31) // 32) * 4)
        self.assertEqual(end, len(raw))

    def test_deterministic_and_no_overwrite(self):
        ico.write(self.root, self.out)
        before = self.out.read_bytes()
        self.assertEqual(before, ico.pack(self.root))
        with self.assertRaises(FileExistsError):
            ico.write(self.root, self.out)
        self.assertEqual(before, self.out.read_bytes())

    def test_bad_inputs_leave_no_output(self):
        p = self.root / "icon-16.png"
        valid = png(16)
        for bad in (png(24), png(16, transparent=True), png(16, filter_byte=5),
                    png(16, extra=b"x"), valid[:-1], valid[:-5] + b"xxxxx"):
            with self.subTest(bad=len(bad)):
                p.write_bytes(bad)
                with self.assertRaises(ValueError):
                    ico.write(self.root, self.out)
                self.assertFalse(self.out.exists())
        p.unlink()
        with self.assertRaises(ValueError):
            ico.write(self.root, self.out)

    @unittest.skipUnless(os.name == "nt", "Windows compiler acceptance only")
    def test_dotnet_framework_fixture_accepts_icon(self):
        ico.write(self.root, self.out)
        compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
        source = self.root / "Sample.cs"
        source.write_text("public class Sample { public static int Main() { return 0; } }")
        exe = self.root / "Sample.exe"
        subprocess.run([str(compiler), "/nologo", "/target:exe",
                        "/win32icon:" + str(self.out), "/out:" + str(exe), str(source)],
                       check=True, timeout=60, capture_output=True)
        self.assertTrue(exe.is_file())
        subprocess.run([str(exe)], check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()

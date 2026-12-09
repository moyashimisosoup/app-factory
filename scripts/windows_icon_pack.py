"""Evaluation-only Windows ICO packer for seven reviewed RGBA PNGs.
No image rendering, external dependencies, network, signing or deployment.
"""
import argparse
import binascii
from pathlib import Path
import struct
import zlib

SIZES = (16, 24, 32, 48, 64, 128, 256)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_PNG = 2 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else b if pb <= pc else c


def rgba_png(data, size):
    """Accept only a simple non-interlaced 8-bit RGBA PNG; bound decoded bytes."""
    require(len(data) <= MAX_PNG and data.startswith(PNG_SIGNATURE), "Invalid PNG")
    offset = 8
    header = ended = False
    idat = bytearray()
    idat_closed = False
    while offset < len(data):
        require(offset + 12 <= len(data), "Truncated PNG chunk")
        length, kind = struct.unpack_from(">I4s", data, offset)
        end = offset + 12 + length
        require(end <= len(data), "Truncated PNG payload")
        payload = data[offset + 8:end - 4]
        crc = struct.unpack_from(">I", data, end - 4)[0]
        require(binascii.crc32(kind + payload) & 0xffffffff == crc, "PNG CRC mismatch")
        if not header:
            require(kind == b"IHDR" and length == 13, "Missing IHDR")
            require(struct.unpack(">IIBBBBB", payload) == (size, size, 8, 6, 0, 0, 0),
                    "Expected exact square non-interlaced RGBA8 PNG")
            header = True
        elif kind == b"IDAT":
            require(not idat_closed, "Non-consecutive IDAT")
            idat.extend(payload)
        elif kind == b"IEND":
            require(length == 0 and end == len(data), "Invalid IEND")
            ended = True
            break
        else:
            require(kind in (b"sRGB", b"gAMA", b"pHYs", b"cHRM"),
                    "Unsupported PNG metadata or chunk")
            if idat:
                idat_closed = True
        offset = end
    require(ended and idat, "Incomplete PNG")
    stride = size * 4
    expected = (stride + 1) * size
    d = zlib.decompressobj()
    try:
        raw = d.decompress(bytes(idat), expected + 1)
    except zlib.error as exc:
        raise ValueError("Invalid PNG compressed pixels") from exc
    require(len(raw) == expected and d.eof and not d.unused_data and not d.unconsumed_tail,
            "Invalid PNG decoded size")
    rows = []
    prev = bytearray(stride)
    for y in range(size):
        start = y * (stride + 1)
        f = raw[start]
        require(f <= 4, "Invalid PNG filter")
        row = bytearray(raw[start + 1:start + 1 + stride])
        for i in range(stride):
            a = row[i - 4] if i >= 4 else 0
            b = prev[i]
            c = prev[i - 4] if i >= 4 else 0
            prediction = (0, a, b, (a + b) // 2, paeth(a, b, c))[f]
            row[i] = (row[i] + prediction) & 255
        rows.append(bytes(row))
        prev = row
    require(any(row[i] for row in rows for i in range(3, stride, 4)), "Fully transparent icon")
    return rows


def dib(rows, size):
    """32-bit BGRA XOR bitmap and padded 1-bit AND mask, bottom-up."""
    xor, mask = bytearray(), bytearray()
    mask_stride = ((size + 31) // 32) * 4
    for row in reversed(rows):
        m = bytearray(mask_stride)
        for x in range(size):
            r, g, b, a = row[x * 4:x * 4 + 4]
            xor.extend((b, g, r, a))
            if a == 0:
                m[x // 8] |= 0x80 >> (x % 8)
        mask.extend(m)
    header = struct.pack("<IiiHHIIiiII", 40, size, 2 * size, 1, 32, 0,
                         len(xor), 0, 0, 0, 0)
    return header + xor + mask


def pack(png_directory):
    payloads = []
    for size in SIZES:
        path = Path(png_directory) / ("icon-" + str(size) + ".png")
        require(path.is_file() and not path.is_symlink(), "Missing or linked PNG: " + path.name)
        with path.open("rb") as f:
            data = f.read(MAX_PNG + 1)
        rows = rgba_png(data, size)
        payloads.append(data if size == 256 else dib(rows, size))
    header = struct.pack("<HHH", 0, 1, len(SIZES))
    directory = bytearray()
    offset = len(header) + 16 * len(SIZES)
    for size, payload in zip(SIZES, payloads):
        dimension = size % 256
        directory.extend(struct.pack("<BBBBHHII", dimension, dimension, 0, 0,
                                     1, 32, len(payload), offset))
        offset += len(payload)
    return header + directory + b"".join(payloads)


def write(png_directory, output):
    output = Path(output)
    require(output.suffix.lower() == ".ico", "Output must be .ico")
    content = pack(png_directory)
    with output.open("xb") as f:
        f.write(content)
    return output


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("png_directory", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    try:
        write(a.png_directory, a.output)
    except (OSError, ValueError) as exc:
        p.exit(2, str(exc) + "\n")

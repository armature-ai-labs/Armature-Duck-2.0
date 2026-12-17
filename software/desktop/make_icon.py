"""Generate icon-source.png (1024x1024): dark rounded tile with an orange Armature ring. Stdlib only."""
import math
import struct
import zlib

N = 1024
BG = (18, 18, 20)
ACCENT = (224, 112, 58)


def inside_rounded(x, y, r=200, pad=40):
    lo, hi = pad, N - pad
    if not (lo <= x < hi and lo <= y < hi):
        return False
    cx = min(max(x, lo + r), hi - r)
    cy = min(max(y, lo + r), hi - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def pixel(x, y):
    if not inside_rounded(x, y):
        return (0, 0, 0, 0)
    dx, dy = x - N / 2, y - N / 2
    d = math.hypot(dx, dy)
    ang = math.degrees(math.atan2(dy, dx)) % 45
    if 95 <= d <= 150:  # hub ring
        return (*ACCENT, 255)
    if 200 <= d <= 330 and (ang < 7 or ang > 38):  # spokes
        return (*ACCENT, 255)
    if 360 <= d <= 400:  # outer ring
        return (*ACCENT, 255)
    return (*BG, 255)


rows = b"".join(b"\x00" + b"".join(struct.pack("4B", *pixel(x, y)) for x in range(N)) for y in range(N))


def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", N, N, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")
open("icon-source.png", "wb").write(png)
print("wrote icon-source.png")

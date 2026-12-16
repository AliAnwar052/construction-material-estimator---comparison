"""Images. The PNGs in splash/images are generated here (pure Python) if they are missing."""
import struct
import tkinter as tk
import zlib

from backend.utils import IMAGES_DIR


def _write_png(path, width, height, pixel, alpha=False):
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            raw.extend(pixel(x, y))

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", width, height, 8, 6 if alpha else 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    path.write_bytes(png)


def _background(x, y):
    t = y / 500
    r, g, b = int(18 + 10 * t), int(30 + 40 * t), int(60 + 60 * t)
    row, offset = y // 25, (25 if (y // 25) % 2 else 0)
    if y % 25 < 2 or (x + offset) % 50 < 2:
        return r + 14, g + 14, b + 14
    return r, g, b


def _logo(x, y):
    dx, dy = x - 80, y - 80
    dist2 = dx * dx + dy * dy
    if dist2 > 76 * 76:
        return 0, 0, 0, 0
    if dist2 > 70 * 70:
        return 255, 255, 255, 255
    row, offset = y // 20, (20 if (y // 20) % 2 else 0)
    if y % 20 < 3 or (x + offset) % 40 < 3:
        return 255, 240, 220, 255
    return 230, 126, 34, 255


def ensure_images() -> None:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    if not (IMAGES_DIR / "splash_background.png").exists():
        _write_png(IMAGES_DIR / "splash_background.png", 800, 500, _background)
    if not (IMAGES_DIR / "logo.png").exists():
        _write_png(IMAGES_DIR / "logo.png", 160, 160, _logo, alpha=True)


class AssetLoader:
    """Loads images once and keeps a reference so Tk does not garbage-collect them."""

    def __init__(self):
        ensure_images()
        self._cache = {}

    def get(self, filename, subsample=1):
        key = (filename, subsample)
        if key not in self._cache:
            try:
                image = tk.PhotoImage(file=str(IMAGES_DIR / filename))
                self._cache[key] = image.subsample(subsample) if subsample > 1 else image
            except tk.TclError:
                self._cache[key] = None
        return self._cache[key]

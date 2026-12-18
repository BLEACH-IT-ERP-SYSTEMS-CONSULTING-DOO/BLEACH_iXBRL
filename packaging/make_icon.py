"""Generiši multi-size BLEACH iXBRL .ico od nule (bez ImageMagick).
Rucno pakuje PNG kompresovane slike u ICO direktorijum.
"""

import io
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).parent / "bleach_ixbrl.ico"
BG = (0, 51, 102, 255)
WHITE = (255, 255, 255, 255)
SIZES = [16, 32, 48, 64, 128, 256]


def make_icon(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    margin = max(1, size // 16)
    radius = size // 6
    draw.rounded_rectangle([margin, margin, size - margin, size - margin], radius=radius, fill=BG)

    def load_font(sz):
        for face in ["arialbd.ttf", "arial.ttf", "segoeui.ttf", "tahoma.ttf"]:
            try:
                return ImageFont.truetype(face, sz)
            except Exception:
                continue
        return None

    top_font = load_font(max(size // 4, 8))
    bot_font = load_font(max(size // 5, 7))

    for text, y_frac, font in [("BLEACH", 1 / 4, top_font), ("iXBRL", 3 / 4, bot_font)]:
        bbox = draw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x = (size - tw) // 2 - bbox[0]
        y = size * y_frac - th // 2
        draw.text((x, y), text, fill=WHITE, font=font)

    return img


def build_ico(images: list[tuple[int, Image.Image]]) -> bytes:
    """Sastavi multi-size ICO fajl od PNG kompresovanih slika."""
    count = len(images)
    # Header
    ico = bytearray()
    ico += struct.pack("<HHH", 0, 1, count)

    # Direktorijum: svaki entry je 16 bajtova
    offset = 6 + 16 * count
    png_chunks = []
    for size, img in images:
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        data = buf.getvalue()
        png_chunks.append(data)
        # width/height: 0 znaci 256 u ICO formatu
        w = 0 if size == 256 else size
        h = 0 if size == 256 else size
        ico += struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(data), offset)
        offset += len(data)

    # Data
    for data in png_chunks:
        ico += data

    return bytes(ico)


imgs = [(s, make_icon(s)) for s in SIZES]
OUT.write_bytes(build_ico(imgs))

print(f"Saved: {OUT}")
print(f"Sizes: {SIZES}")

# Verify
with open(OUT, "rb") as f:
    f.read(4)
    count = struct.unpack("<H", f.read(2))[0]
    print(f"ICO entries: {count}")
    actual_sizes = []
    for _ in range(count):
        w, h = struct.unpack("<BB", f.read(2))
        actual_sizes.append((256 if w == 0 else w, 256 if h == 0 else h))
        f.read(14)
    print(f"Actual sizes: {actual_sizes}")

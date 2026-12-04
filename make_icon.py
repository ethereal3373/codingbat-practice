"""
make_icon.py - draws the app icon and saves it as static/icon.ico.

You only need to run this again if you want to change the icon:
    python make_icon.py

The icon is a blue rounded square with a white  >_  (a code prompt).
It is drawn pixel by pixel with plain Python (no image library needed):
for every pixel we check how much of it is covered by each shape.
"""

import struct
import zlib
from pathlib import Path

OUTPUT = Path(__file__).parent / "static" / "icon.ico"
SIZES = [16, 24, 32, 48, 64, 256]       # Windows picks the best size for each place
BLUE = (47, 111, 219)
WHITE = (255, 255, 255)
SAMPLES = 4                             # 4x4 samples per pixel = smooth edges

# Shapes, in coordinates from 0 to 1 (0,0 = top left).
STROKE = 0.085                          # thickness of the white lines
LINES = [
    ((0.27, 0.31), (0.47, 0.50)),       # >  upper half
    ((0.47, 0.50), (0.27, 0.69)),       # >  lower half
    ((0.55, 0.69), (0.75, 0.69)),       # _
]


def inside_rounded_square(x, y, margin=0.04, radius=0.2):
    """True if the point (x, y) is inside the rounded blue square."""
    left, right = margin + radius, 1 - margin - radius
    nearest_x = min(max(x, left), right)
    nearest_y = min(max(y, left), right)
    if not (margin <= x <= 1 - margin and margin <= y <= 1 - margin):
        return False
    return (x - nearest_x) ** 2 + (y - nearest_y) ** 2 <= radius ** 2


def near_line(x, y, start, end, half_width):
    """True if (x, y) is within half_width of the line from start to end."""
    (x1, y1), (x2, y2) = start, end
    dx, dy = x2 - x1, y2 - y1
    t = ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)
    t = min(max(t, 0), 1)
    px, py = x1 + t * dx, y1 + t * dy
    return (x - px) ** 2 + (y - py) ** 2 <= half_width ** 2


def draw(size):
    """Return the icon as rows of RGBA bytes."""
    rows = []
    for row in range(size):
        pixels = bytearray()
        for column in range(size):
            square = white = 0
            for sy in range(SAMPLES):
                for sx in range(SAMPLES):
                    x = (column + (sx + 0.5) / SAMPLES) / size
                    y = (row + (sy + 0.5) / SAMPLES) / size
                    if inside_rounded_square(x, y):
                        square += 1
                        if any(near_line(x, y, a, b, STROKE / 2) for a, b in LINES):
                            white += 1
            total = SAMPLES * SAMPLES
            alpha = square / total
            if square:
                mix = white / square            # how much of the colored part is white
                color = [round(b * (1 - mix) + w * mix) for b, w in zip(BLUE, WHITE)]
            else:
                color = [0, 0, 0]
            pixels += bytes(color + [round(alpha * 255)])
        rows.append(bytes(pixels))
    return rows


def png_bytes(size, rows):
    """Pack the pixel rows into a PNG file (in memory)."""
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data +
                struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))
    raw = b"".join(b"\x00" + row for row in rows)     # 0 = no filter on each row
    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)   # 8-bit RGBA
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    images = [png_bytes(size, draw(size)) for size in SIZES]

    # ICO file: a small header, one 16-byte entry per image, then the images.
    ico = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    for size, image in zip(SIZES, images):
        side = 0 if size >= 256 else size             # 0 means 256 in ICO files
        ico += struct.pack("<BBBBHHII", side, side, 0, 0, 1, 32, len(image), offset)
        offset += len(image)
    ico += b"".join(images)

    OUTPUT.write_bytes(ico)
    print(f"Saved {OUTPUT} ({len(ico)} bytes)")


if __name__ == "__main__":
    main()

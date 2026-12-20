import struct
import zlib


def make_png(size, draw):
    rows = []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            r, g, b, a = draw(x, y)
            row += bytes((r, g, b, a))
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        c += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
        return c

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def point_in_poly(px, py, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > py) != (yj > py):
            xint = (xj - xi) * (py - yi) / (yj - yi) + xi
            if px < xint:
                inside = not inside
        j = i
    return inside


# Zeekr-ish colors
NAVY = (14, 42, 71, 255)
YELLOW = (255, 200, 0, 255)

# lightning bolt polygon (normalized 0..1)
BOLT = [
    (0.52, 0.02), (0.30, 0.02), (0.16, 0.46), (0.42, 0.46),
    (0.28, 0.98), (0.74, 0.42), (0.46, 0.42), (0.66, 0.02),
]


def draw(size, corner):
    def _d(x, y):
        nx, ny = (x + 0.5) / size, (y + 0.5) / size
        # rounded-corner background
        m = int(size * 0.06)
        if (x < m and y < m and (m - x) ** 2 + (m - y) ** 2 > m * m) or \
           (x >= size - m and y < m and (m - (size - 1 - x)) ** 2 + (m - y) ** 2 > m * m) or \
           (x < m and y >= size - m and (m - x) ** 2 + (m - (size - 1 - y)) ** 2 > m * m) or \
           (x >= size - m and y >= size - m and (m - (size - 1 - x)) ** 2 + (m - (size - 1 - y)) ** 2 > m * m):
            return (0, 0, 0, 0)
        if point_in_poly(nx, ny, BOLT):
            return YELLOW
        return NAVY
    return _d


for name, size in (("icon.png", 256), ("logo.png", 512)):
    data = make_png(size, draw(size, size // 16))
    with open(f"custom_components/zeekr/{name}", "wb") as f:
        f.write(data)
    print(name, "written", len(data), "bytes")

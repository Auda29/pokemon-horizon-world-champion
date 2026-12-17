"""Original indexed metatile art for the M4 Johto scenery."""

from dataclasses import dataclass

from .tilesets import Metatile, TileRef


def palette(*colors):
    return ((0, 0, 0), *(tuple(bytes.fromhex(color)) for color in colors))


class Canvas:
    """Small, clipped indexed canvas for metatiles and multi-tile silhouettes."""

    def __init__(self, width=16, height=16, color=0):
        self.width, self.height = width, height
        self.pixels = [bytearray([color]) * width for _ in range(height)]

    def rect(self, x, y, w, h, color):
        left, right = max(0, x), min(self.width, x + w)
        if right > left:
            for row in self.pixels[max(y, 0):max(0, y + h)]:
                row[left:right] = bytes([color]) * (right - left)

    def line(self, x, y, x2, y2, color):
        steps = max(abs(x2 - x), abs(y2 - y), 1)
        for step in range(steps + 1):
            self.rect(x + (x2 - x) * step // steps, y + (y2 - y) * step // steps, 1, 1, color)

    def oval(self, x, y, rx, ry, color):
        for dy in range(-ry, ry + 1):
            for dx in range(-rx, rx + 1):
                if (dx * ry) ** 2 + (dy * rx) ** 2 <= (rx * ry) ** 2:
                    self.rect(x + dx, y + dy, 1, 1, color)

    def cell(self, x=0, y=0):
        return b''.join(bytes(row[x * 16:x * 16 + 16])
                        for row in self.pixels[y * 16:y * 16 + 16])


@dataclass(frozen=True)
class Art:
    pixels: bytes
    role: str


class IndexedArt:
    def __init__(self, pair, colors, *, secondary_only=False):
        self.pair = pair
        self.secondary_only = secondary_only
        self.colors = colors + ((0, 0, 0),) * (16 - len(colors))
        self.cells = {}

    def cell(self, pixels, behavior=0):
        key = pixels, behavior
        if key not in self.cells:
            pieces = tuple(b''.join(pixels[(y + row) * 16 + x:(y + row) * 16 + x + 8]
                                   for row in range(8))
                           for y in (0, 8) for x in (0, 8))
            # Reserve space for native metatiles imported by later connected maps.
            primary = self.pair.primary
            bank = self.pair.secondary
            if not self.secondary_only and len(primary.tiles) < 350 and len(primary.cells) < 350:
                bank = primary
            refs = tuple(bank.tile(piece, self.colors) if any(piece) else TileRef(0, 0)
                         for piece in pieces)
            self.cells[key] = self.pair.register(Metatile(refs + (TileRef(0, 0),) * 4,
                                                          behavior, layer_type=1))
        return self.cells[key]

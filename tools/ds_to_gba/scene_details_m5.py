"""M5 summit, shoreline and ceremony details in the existing 4bpp map banks."""

from struct import iter_unpack

from .johto_polish_m5 import words, write_words
from .native_assembly import _tile_variants, replace_metatile_id
from .pilot import append, write_json
from .sinnoh_polish_m5 import COVERED, MASK, read
from .tilesets import BLANK_TILE, TILES_PER_BANK, _tile_png
from .visual_cohesion_m5 import read_hns_sheet

SECONDARY = {
    "gTileset_SinnohMortiCave": "morti_cave",
    "gTileset_SinnohMortiPetalburg": "morti_petalburg",
    "gTileset_SinnohMortiValor": "morti_valor",
    "gTileset_EliteFour": "elite_four",
    "gTileset_CableClub": "cable_club",
}

# Entry zero is transparent. Retain the regional ground underneath the inlay.
STONE = ((0, 0, 0), (52, 43, 62), (76, 62, 75), (102, 80, 83), (134, 108, 99),
         (170, 144, 121), (204, 176, 142), (239, 216, 173), (255, 242, 205),
         (149, 98, 56), (209, 147, 63), (252, 205, 103),
         (31, 74, 91), (30, 144, 163), (94, 227, 231), (202, 255, 247))
GOLD = ((0, 0, 0), (42, 42, 77), (56, 59, 107), (69, 74, 130), (102, 113, 165),
        (150, 164, 201), (192, 209, 224), (233, 239, 239), (255, 255, 239),
        (121, 79, 55), (177, 115, 50), (225, 160, 51), (255, 212, 90), (255, 241, 161),
        (58, 130, 151), (103, 180, 191))
WATER = ((0, 0, 0), (81, 145, 190), (101, 156, 205), (144, 197, 224), (170, 216, 236),
         (200, 237, 247), (235, 254, 255)) + ((0, 0, 0),) * 9


def metatiles(directory):
    return list(iter_unpack("<8H", (directory / "metatiles.bin").read_bytes()))


class Scene:
    """Make a map-local copy, preserving IDs needed by the native map and its animations."""

    def __init__(self, tree, layout, name, palette, *, reserved=(), scripted=(), callback="NULL"):
        from PIL import Image, ImageDraw

        self.tree, self.layout, self.name = tree, layout, name
        self.width, self.height = layout["width"], layout["height"]
        self.path = tree / layout["blockdata_filepath"]
        self.original = words(self.path)
        self.layer = Image.new("L", (16*self.width, 16*self.height))
        self.draw = ImageDraw.Draw(self.layer)
        self.callback = callback
        self.palette = palette
        self.base = "data/tilesets/secondary/" + SECONDARY[layout["secondary_tileset"]]
        bank = tree / self.base
        primary = tree / "data/tilesets/primary" / {
            "gTileset_Building": "building", "gTileset_SinnohMortiGeneral": "morti_general",
        }[layout["primary_tileset"]]
        base = metatiles(primary)
        padding = TILES_PER_BANK - len(base)
        self.cells = base + [(0,)*8] * padding + metatiles(bank)
        self.attributes = (words(primary / "metatile_attributes.bin") + [0] * padding
                           + words(bank / "metatile_attributes.bin"))
        if padding < 0 or len(self.cells) != len(self.attributes) or len(self.original) != self.width * self.height:
            raise ValueError(f"{name}: unexpected native bank or layout dimensions")
        if name == "WorldHall":
            # The Cable Club ice behavior both slides and reflects. The raised
            # carpet is regular floor, including the professors' standing spots.
            self.attributes = [a & ~255 if a & 255 == 0x20 else a for a in self.attributes]
        used = {b & MASK for b in self.original + words(tree / layout["border_filepath"])}
        # Also retain metatiles installed by field scripts after entry. Their
        # pixels and palettes are just as live as the ones in the layout.
        used.update(scripted)
        if not used or not 0 <= min(used) <= max(used) < len(self.cells):
            raise ValueError(f"{name}: missing native metatile")
        refs = {ref for n in used for ref in self.cells[n]}
        keep = {ref & MASK for ref in refs} | {TILES_PER_BANK + i for i in reserved}
        self.slot = next((i for i in range(12, 5, -1) if all(r >> 12 != i for r in refs)), None)
        if self.slot is None or len(palette) != 16:
            raise ValueError(f"{name}: expected one free 16-color secondary palette")
        native = read_hns_sheet((bank / "tiles.png").read_bytes())
        self.tiles = [native[i] if TILES_PER_BANK+i in keep and i < len(native) else BLANK_TILE
                      for i in range(TILES_PER_BANK)]
        self.free = (i for i in range(TILES_PER_BANK) if TILES_PER_BANK+i not in keep)
        self.available = (i for i in range(TILES_PER_BANK, MASK+1) if i not in used)
        self.blocks = {i: (self.cells[i], self.attributes[i]) for i in used if i >= TILES_PER_BANK}
        self.art, self.stamps = {}, {}

    def number(self, x, y):
        return self.original[y * self.width + x] & MASK

    def tile(self, pixels, slot):
        if pixels not in self.art:
            i = next(self.free, None)
            if i is None:
                raise ValueError(f"{self.name}: exhausted tile budget")
            self.tiles[i] = pixels
            for variant, h, v in _tile_variants(pixels):
                self.art.setdefault(variant, v << 11 | h << 10 | (TILES_PER_BANK + i))
        return (slot << 12) | self.art[pixels]

    def backdrop(self, lo, hi):
        if not hi & MASK:
            return lo
        if not lo & MASK or lo == hi:
            return hi
        if (lo ^ hi) & 0xF000 or not (lo & hi & TILES_PER_BANK):
            raise ValueError(f"{self.name}: cannot flatten two different tile banks or palettes")
        # A few sections of wall use both BG planes with one palette. Bake
        # their visible indices into a single tile before adding the inlay.
        def pixels(ref):
            return tuple(_tile_variants(self.tiles[(ref & MASK) - TILES_PER_BANK]))[(ref >> 10) & 3][0]
        return self.tile(bytes(b or a for a, b in zip(pixels(lo), pixels(hi))), hi >> 12)

    def stamp(self, x, y, number):
        refs = list(self.cells[number])
        for i in range(4):
            u, v = 16*x + 8*(i % 2), 16*y + 8*(i // 2)
            pixels = self.layer.crop((u, v, u+8, v+8)).tobytes()
            if not any(pixels):
                continue
            if max(pixels) >= 16:
                raise ValueError(f"{self.name}: non-4bpp ink")
            # An opaque quadrant replaces both layers. Otherwise preserve
            # the entire original quadrant behind the new transparent ink.
            if 0 not in pixels:
                refs[i], refs[i+4] = self.tile(pixels, self.slot), 0
            else:
                refs[i], refs[i+4] = self.backdrop(refs[i], refs[i+4]), self.tile(pixels, self.slot)
        key = tuple(refs), (self.attributes[number] & 0xFFF) | COVERED
        if key not in self.stamps:
            new = next(self.available, None)
            if new is None:
                raise ValueError(f"{self.name}: exhausted metatile budget")
            self.blocks[new] = key
            self.stamps[key] = new
        return self.stamps[key]

    def finish(self):
        blocks = list(self.original)
        changed = 0
        for i, block in enumerate(blocks):
            y, x = divmod(i, self.width)
            if not self.layer.crop((16*x, 16*y, 16*x+16, 16*y+16)).getbbox():
                continue
            new = self.stamp(x, y, block & MASK)
            blocks[i] = replace_metatile_id(block, new)
            if ((block ^ blocks[i]) & ~MASK or
                    (self.attributes[block & MASK] ^ self.blocks[new][1]) & 0xFFF):
                raise ValueError(f"{self.name}: changed navigation at {(x, y)}")
            changed += 1
        write_words(self.path, blocks)
        self.publish()
        return dict(changed_cells=changed, metatiles=len(self.stamps), tiles=len({r & MASK for r in self.art.values()}))

    def publish(self):
        name = "Horizon" + self.name
        path = "data/tilesets/secondary/" + name
        target = self.tree / path
        target.mkdir()
        (target / "tiles.png").write_bytes(_tile_png(tuple(self.tiles), self.palette))
        cells = [self.blocks.get(i, ((0,)*8, 0)) for i in range(TILES_PER_BANK, max(self.blocks)+1)]
        write_words(target / "metatiles.bin", [ref for refs, _ in cells for ref in refs])
        write_words(target / "metatile_attributes.bin", [attr for _, attr in cells])
        palettes = [f'    [{i}] = INCGFX_U16("{self.base}/palettes/{i:02}.pal", ".gbapal"),'
                    for i in range(6, 13) if i != self.slot]
        colors = [r//8 | (g//8 << 5) | (b//8 << 10) for r, g, b in self.palette]
        palettes.append(f"    [{self.slot}] = {{" + ", ".join(map(str, colors)) + "},")
        decl = self.tree / "src/data/tilesets"
        append(decl / "graphics.h",
               f'const u32 gTilesetTiles_{name}[] = INCGFX_U32("{path}/tiles.png", ".4bpp.fastSmol");\n'
               f'const u16 gTilesetPalettes_{name}[][16] =\n{{\n' + "\n".join(palettes) + "\n};")
        append(decl / "metatiles.h",
               f'const u16 gMetatiles_{name}[] = INCBIN_U16("{path}/metatiles.bin");\n'
               f'const u16 gMetatileAttributes_{name}[] = INCBIN_U16("{path}/metatile_attributes.bin");')
        append(decl / "headers.h", f"""const struct Tileset gTileset_{name} =
{{
    .isCompressed = TRUE,
    .isSecondary = TRUE,
    .tiles = gTilesetTiles_{name},
    .palettes = gTilesetPalettes_{name},
    .metatiles = gMetatiles_{name},
    .metatileAttributes = gMetatileAttributes_{name},
    .callback = {self.callback},
}};""")
        self.layout["secondary_tileset"] = "gTileset_" + name


def diamond(d, x, y, w, h, color, outline=None):
    d.polygon(((x, y-h), (x+w, y), (x, y+h), (x-w, y)), fill=color, outline=outline)


def column(d, x, base, height, broken, accent):
    """Fluted stone with a flared foot and a broken or stepped capital."""
    y = base - height
    d.ellipse((x-15, base-5, x+15, base), 2)
    d.rectangle((x-14, base-11, x+13, base-3), 3, 1)
    d.rectangle((x-14, base-11, x+13, base-8), 6, 2)
    d.line((x-12, base-10, x+10, base-10), 8)
    d.rectangle((x-11, base-15, x+10, base-12), 5, 2)
    d.rectangle((x-9, y+7, x+8, base-16), 5, 2)
    for dx, color in ((-8, 7), (-7, 6), (-5, 3), (-4, 6), (-2, 4), (0, 7),
                      (2, 3), (3, 6), (5, 4), (7, 3)):
        d.line((x+dx, y+8, x+dx, base-17), color)
    d.line((x-9, base-18, x+8, base-18), 4)
    for h in range(base-34, y+12, -23):
        d.line((x-8, h, x+7, h), 3)
        d.line((x-7, h+1, x+4, h+1), 6)
    if broken:
        d.polygon(((x-9, y+12), (x-9, y+1), (x-5, y), (x-3, y+3), (x, y+2),
                   (x+2, y+7), (x+8, y+6), (x+8, y+12), (x+3, y+9), (x-1, y+11)), 5, 2)
        d.line((x-8, y+2, x-6, y+2, x-3, y+5, x, y+4, x+2, y+8, x+7, y+7), 8)
        d.line((x-3, y+10, x+1, y+14, x-2, y+20, x, y+23), 2)
    else:
        d.rectangle((x-11, y+4, x+10, y+10), 4, 2)
        d.rectangle((x-14, y, x+13, y+6), 6, 1)
        d.line((x-13, y+1, x+12, y+1), 8)
        d.line((x-12, y+5, x+11, y+5), 4)
        diamond(d, x, y+6, 4, 5, accent, 2)
        d.point((x-1, y+5), 8)
    d.line((x-11, base-14, x+10, base-14), accent)


def summit(scene, distorted):
    """The altar, portal and commanders lie on the same axis at x=14."""
    d = scene.draw
    for y in range(5, 34):
        for x in range(6, 23):
            if scene.number(x, y) not in (0x201, 0x3FF):
                continue
            u, v = 16*x, 16*y
            # Warm limestone flags with worn joints and occasional chips.
            d.rectangle((u, v, u+15, v+15), 5)
            if y % 2:
                d.line((u, v, u+15, v), 4)
                d.line((u+2, v+1, u+10, v+1), 6)
            if (x+y//2) % 2:
                d.line((u, v, u, v+15), 4)
                d.line((u+1, v+2, u+1, v+11), 6)
            if (3*x + y) % 5 == 0:
                d.line((u+9, v+7, u+12, v+7), 4)
                d.line((u+8, v+8, u+10, v+8), 6)
                d.point((u+6, v+10), 4)
            if x in (10, 18):
                d.rectangle((u+4, v, u+11, v+15), 4)
                d.line((u+5, v, u+5, v+15), 6)
                d.line((u+9, v, u+9, v+15), 3)
                if y % 3 == 0:
                    diamond(d, u+7, v+7, 5, 7, 7, 3)
                    diamond(d, u+7, v+7, 2, 4, 13 if distorted else 9)
    cx, cy = 14*16+8, 15*16+8
    for r, color in ((54, 3), (52, 7), (50, 4), (46, 3), (44, 6), (42, 4), (40, 5),
                     (30, 4), (28, 7), (26, 4), (24, 5)):
        k, h = r//2, r*3//4
        d.polygon(((cx-k, cy-h), (cx+k, cy-h), (cx+r, cy-h//2), (cx+r, cy+h//2),
                   (cx+k, cy+h), (cx-k, cy+h), (cx-r, cy+h//2), (cx-r, cy-h//2)), color)
    for dx, dy in ((0, -36), (-48, 0), (48, 0), (0, 36)):
        diamond(d, cx+dx, cy+dy, 7, 7, 6, 3)
        diamond(d, cx+dx, cy+dy, 4, 4, 14 if distorted else 11, 2)
    # A thin split in the rock widens around the actual step-on warp.
    if distorted:
        for side in (-1, 1):
            points = [(cx+side*u, cy+v) for u, v in
                      ((2, 2), (19, 7), (31, 5), (46, 15), (59, 12), (74, 20), (89, 15), (115, 28))]
            for width, color in ((8, 2), (6, 12), (4, 13), (2, 14), (1, 15)):
                d.line(points, color, width=width)
            branch = [points[3], (cx+side*41, cy+24), (cx+side*54, cy+32), (cx+side*55, cy+42)]
            d.line(branch, 2, width=3)
            d.line(branch[:-1], 14)
        for rx, ry, color in ((18, 30, 2), (16, 28, 12), (14, 25, 13), (12, 23, 14),
                              (10, 20, 15), (8, 17, 12), (6, 14, 1)):
            diamond(d, cx, cy, rx, ry, color)
        d.line((cx, cy-11, cx-2, cy, cx+1, cy+3, cx, cy+9), 14)
        for dx, dy in ((-25, -9), (30, 16), (-32, 13), (17, -17), (25, -6), (-21, 21)):
            diamond(d, cx+dx, cy+dy, 1, 2, 15)
    else:
        diamond(d, cx, cy, 15, 13, 6, 3)
        diamond(d, cx, cy, 10, 8, 10, 9)
        diamond(d, cx, cy, 6, 5, 7, 3)
    for center, foot, height, broken in (
            (8, 8, 60, False), (21, 8, 53, True), (9, 12, 44, True), (20, 12, 52, False),
            (8, 19, 64, False), (21, 19, 53, True), (9, 27, 105, True), (20, 27, 109, False),
            (11, 34, 56, False), (18, 34, 47, True)):
        column(d, center*16, foot*16-1, height, broken, 14 if distorted else 11)


def shoreline(scene, water):
    """Use transparent ripples so the original water plane stays animated."""
    d = scene.draw

    def ripple(x, y, phase):
        if phase % 3 == 0:
            d.line((x+1, y+1, x+5, y+1), 1)
            d.line((x+2, y, x+7, y), 4)
            d.point((x+8, y-1), 3)
            d.point((x+10, y-1), 5)
        else:
            d.line((x, y, x+2, y, x+3, y+1, x+7, y+1), 1)
            d.line((x+2, y-1, x+3, y, x+7, y, x+8, y-1), 3)
            d.line((x+3, y, x+4, y), 4)
            if phase in (1, 7):
                d.line((x+8, y-1, x+11, y-1), 4)
                d.line((x+9, y-2, x+9, y), 5)
                d.point((x+9, y-1), 6)

    for y in range(scene.height):
        for x in range(scene.width):
            if scene.number(x, y) != water:
                continue
            u, v = x*16, y*16
            shore = [i for i, (a, b) in enumerate(((x, y-1), (x+1, y), (x, y+1), (x-1, y)))
                     if 0 <= a < scene.width and 0 <= b < scene.height and scene.number(a, b) != water]
            phase = (3*x + 5*y + (x // 2)*(y // 2)) % 11
            if shore:
                side = shore[0]
                mx, my = ((phase % 4, 2), (4, 3+phase), (phase % 4, 13), (0, 13-phase))[side]
                ripple(u+mx, v+my, phase)
                if phase in (2, 5, 6):
                    d.line((u+3, v+4, u+6, v+4), 3)
                    d.point((u+8, v+3), 4)
            elif (x*17 + y*11) % 13 in (0, 3):
                ripple(u+2, v+3+phase, phase)
            elif phase == 2:
                d.line((u+6, v+5, u+9, v+5), 3)
                d.point((u+5, v+6), 2)


def stadium(scene, hall):
    d = scene.draw
    # Inlaid brass on the existing polished floor. The two rooms repeat
    # the same compass points around a stadium seal of different proportions.
    cx, cy = 120, 120 if hall else 112
    rx, ry = (72, 39) if hall else (55, 30)
    for r, color in ((0, 1), (1, 10), (2, 13), (3, 12), (4, 10), (5, 2),
                     (6, 3), (7, 3), (8, 3), (9, 1), (10, 12), (11, 13), (12, 9)):
        d.ellipse((cx-rx+r, cy-ry+r, cx+rx-r, cy+ry-r), outline=color)
    for side in (-1, 1):
        for x in range(24, 58, 12):
            dx = x if hall else x*3//4
            dy = round((ry-7) * (1-(dx/(rx-7))**2)**0.5)
            for sy in (-1, 1):
                diamond(d, cx+side*dx, cy+sy*dy, 2, 1, 13)
        x = cx+side*(rx-6)
        diamond(d, x, cy, 10, 10, 12, 1)
        diamond(d, x, cy, 6, 7, 3, 13)
        diamond(d, x, cy, 3, 4, 8, 2)
        d.line((cx + side*12, cy-2, cx + side*(rx-13), cy-2), 9)
        d.line((cx + side*12, cy-1, cx + side*(rx-13), cy-1), 13)
        d.line((cx + side*12, cy, cx + side*(rx-13), cy), 11)
        d.line((cx + side*12, cy+1, cx + side*(rx-13), cy+1), 2)
    for r, color in ((13, 1), (12, 12), (10, 3), (7, 13), (5, 11)):
        d.ellipse((cx-r, cy-r*2//3, cx+r, cy+r*2//3), fill=color)
    if hall:
        for x in (38, 201):
            d.rectangle((x-3, 50, x+3, 190), 2, 4)
            d.line((x, 50, x, 190), 12)
            for y in range(62, 187, 30):
                diamond(d, x, y, 5, 7, 10, 1)
                diamond(d, x, y, 3, 5, 3, 13)
        # Gold standards frame the existing machine and the clear central aisle.
        for x in (21, 218):
            d.rectangle((x-7, 32, x+7, 76), 1)
            d.rectangle((x-6, 35, x+6, 72), 4, 2)
            d.rectangle((x-3, 37, x+3, 70), 3)
            d.line((x-5, 37, x-5, 71), 6)
            d.line((x+4, 37, x+4, 71), 2)
            for y in (32, 69):
                d.rectangle((x-10, y, x+10, y+7), 10, 1)
                d.rectangle((x-9, y+1, x+9, y+4), 12)
                d.line((x-8, y+1, x+7, y+1), 13)
            diamond(d, x, 48, 6, 9, 12, 1)
            diamond(d, x, 48, 4, 6, 14, 8)
            d.line((x-1, 46, x-1, 48), 8)
        # Extend the gold runner down to the exit.
        for x in (94, 146):
            d.rectangle((x-2, 157, x+2, 191), 3, 2)
            d.line((x, 157, x, 191), 12)
    else:
        # Tiered seats sit on the sloping walls, clear of Red, his sidestep
        # and both sets of stairs. The balcony edge follows the room profile.
        for side in (-1, 1):
            # Recess the banks into the same dark surround as the balcony.
            d.polygon([(cx + side*x, y) for x, y in
                       ((24, 21), (77, 21), (94, 51), (94, 64), (41, 64), (24, 35))], 1)
            d.line((cx+side*25, 22, cx+side*76, 22, cx+side*92, 51), 5)
            for row in range(3):
                y = 24 + row*13
                for seat in range(4):
                    x = cx + side*(32 + seat*13 + row*7)
                    d.rectangle((x-6, y, x+6, y+13), 1)
                    d.rectangle((x-5, y+1, x+5, y+10), 3, 2)
                    d.line((x-4, y+2, x+4, y+2), 5)
                    d.line((x-4, y+7, x+4, y+7), 1)
                    d.rectangle((x-5, y+8, x+5, y+10), 4, 2)
                    d.line((x-4, y+8, x+4, y+8), 5)
                    d.line((x-6, y+11, x+6, y+11), 10)
                    d.point((x-5, y+5), 12)
            x = cx + side*47
            for offset, color in enumerate((1, 13, 12, 10, 1)):
                d.line((x-side*6, 62+offset, x+side*42, 62+offset,
                        x+side*57, 77+offset), color)
            for px in (x, x+side*39):
                d.rectangle((px-4, 39, px+4, 68), 2, 1)
                d.line((px-2, 42, px-2, 65), 5)
                for y in (39, 62):
                    d.rectangle((px-6, y, px+6, y+5), 11, 1)
                    d.line((px-5, y+1, px+5, y+1), 13)
                diamond(d, px, 51, 4, 6, 12, 1)
                diamond(d, px, 51, 2, 3, 8)
    # All steps and the recording machine are preserved, including their
    # upper-layer edge tiles. No section of the ring extends onto a wall.
    floor = 0x2F6 if hall else 0x313
    for y in range(5, scene.height):
        for x in range(scene.width):
            if hall and scene.number(x, y) in (0x2F9, 0x2FA, 0x2FB):
                # The recorder occupies four 8px upper tiles in this row.
                # Run the brass ring underneath its feet on the exposed carpet.
                d.rectangle((104, 80, 135, 87), 0)
            elif scene.number(x, y) != floor:
                d.rectangle((16*x, 16*y, 16*x+15, 16*y+15), 0)


def install(tree):
    path = tree / "data/layouts/layouts.json"
    manifest = read(path)
    entries = {row["id"]: row for row in manifest["layouts"]}
    report = {}

    def scene(room, key, palette, **kwargs):
        layout = entries[read(tree / "data/maps" / room / "map.json")["layout"]]
        return Scene(tree, layout, key, palette, **kwargs)

    for distorted in (False, True):
        m = scene("Sinnoh_SPEAR_PILLAR" + ("_DISTORTED" if distorted else ""),
                  "Rift" if distorted else "Summit", STONE,
                  reserved=range(416, 420), callback="InitTilesetAnim_Cave")
        summit(m, distorted)
        report[m.name] = m.finish()
    for room, key, water in (("LakeVerity", "Verity", 0xA1), ("NewmoonIsland_Forest", "Newmoon", 0xD1)):
        m = scene("Sinnoh_" + room, key, WATER)
        shoreline(m, water)
        report[m.name] = m.finish()
    for hall in (False, True):
        if hall:
            m = scene("HorizonWorldStadium_HallOfChampions", "WorldHall", GOLD)
        else:
            # HorizonWorldStadium_GrandFinal_OpenDoor installs
            # METATILE_EliteFour_OpenDoorChampion_{Frame,Opening} after Red.
            m = scene("HorizonWorldStadium_GrandFinal", "WorldFinal", GOLD,
                      reserved=(480, 481, 482, 483, 504), scripted=(0x346, 0x347),
                      callback="InitTilesetAnim_EliteFour")
        stadium(m, hall)
        report[m.name] = m.finish()
    write_json(path, manifest)
    return report

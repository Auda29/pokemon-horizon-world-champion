"""M5 art corrections for the audited Johto entrances and map boundaries."""

from collections import deque
from functools import cache
import json
from struct import iter_unpack, pack

from .johto import map_id
from .johto_fidelity_m5 import dress_fidelity
from .johto_landmarks_m5 import COLLISION, SUPPLEMENTAL, dress_landmarks, seam_cells
from .johto_native_slice import ANIMATED, compile_unique
from .m55e_convergence_m5 import incomplete_canopies, join_coastal_pairs, johto_terrain, shrub
from .native_assembly import DonorCell, NativeBank, NativeLayout, _tile_variants, replace_metatile_id
from .tilesets import BLANK_TILE, PRIMARY_PALETTES, TILES_PER_BANK, _tile_png

# Coordinates are local to the already-staged maps. Each entry is one sighting
# in the audit. Separate groups on a map are separate physical gateways.
GATES = (
    ("GoldenrodCity", ((70, 5, "N"),)),
    ("Route29", ((50, 5, "N"),)),
    ("Route31", ((6, 13, "W"),)),
    ("VioletCity", ((63, 45, "E"), (6, 22, "W"))),
    ("Route34", ((20, 65, "S"),)),
    ("Route35", ((6, 60, "S"), (10, 10, "N"))),
    ("Route36", ((22, 13, "W"), (95, 22, "E"))),
    ("Route38", ((63, 6, "E"),)),
    ("Route42", ((6, 15, "W"),)),
    ("Route43", ((12, 60, "S"), (25, 47, "N"), (25, 38, "S"))),
    ("Route46", ((18, 60, "S"),)),
    ("AzaleaTown", ((8, 14, "W"),)),
    ("EcruteakCity", ((6, 38, "W"), (63, 47, "E"))),
    ("MahoganyTown", ((12, 5, "N"),)),
    ("IlexForest", ((15, 80, "E"), (12, 17, "N"))),
    ("NationalPark", ((40, 78, "S"), (75, 31, "E"))),
)

# Consecutive anchors with the same destination share one stair or ladder.
# The lighthouse exterior uses a doorway rather than another stair flight.
VERTICAL = (
    ("BurnedTower_1F", (((22, 15), (22, 16)),)),
    ("BurnedTower_B1F", (((23, 15), (23, 16)),)),
    ("OlivineLighthouse_1F", (((2, 3),),)),
    ("OlivineLighthouse_2F", (((5, 3),), ((13, 5), (13, 6)))),
    ("OlivineLighthouse_3F", (((13, 6), (13, 7)), ((10, 6), (10, 7)),
                             ((6, 6), (6, 7)), ((8, 18),))),
    ("OlivineLighthouse_4F", (((10, 6), (10, 7)), ((6, 6), (6, 7)), ((3, 4), (3, 5)))),
    ("OlivineLighthouse_5F", (((4, 4), (4, 5)), ((10, 9), (10, 10)))),
    ("OlivineLighthouse_6F", (((9, 9), (9, 10)),)),
    ("RadioTower_1F", (((23, 5),),)),
    ("RadioTower_2F", (((23, 5),), ((3, 5),))),
    ("RadioTower_3F", (((3, 5),), ((12, 5),), ((19, 5),))),
    ("RadioTower_4F", (((12, 5),), ((3, 5),), ((19, 5),), ((23, 5),))),
    ("RadioTower_5F", (((3, 5),), ((19, 5),), ((13, 2),))),
    ("RocketHQ_B1F", (((51, 4),), ((10, 29),))),
    ("RocketHQ_B2F", (((10, 29),), ((51, 29),), ((10, 10),), ((10, 4),), ((51, 4),))),
    ("RocketHQ_B3F", (((51, 29),), ((10, 10),), ((10, 4),), ((51, 4),))),
)
EXITS = (
    ("VioletCity_Gym", (15, 28)),
    ("AzaleaTown_Gym", (7, 11)),
    ("AzaleaTown_GymArena", (9, 37)),
    ("OlivineCity_Gym", (6, 27)),
    ("CianwoodCity_Gym", (13, 19)),
    ("BlackthornCity_Gym", (13, 87)),
    ("DragonsDen_Shrine", (6, 19)),
    ("GoldenrodCity_FlowerShop", (5, 9)),
    ("VictoryRoad_Gatehouse", (9, 5)),
)
ROOMS = (
    "NewBarkTown_PlayersHouse_1F", "Route34_DayCare", "Route30_MrPokemonsHouse",
    "Route30_BerryHouse", "GoldenrodCity_MagnetTrainStation", "AzaleaTown_KurtsHouse",
)
PERIMETERS = (
    "GoldenrodCity", "OlivineCity", "CianwoodCity", "Route32", "Route34", "Route36",
    "Route39", "Route40", "Route41", "Route43", "Route45", "Route27", "Route26",
    "OlivineLighthouse_Exterior", "NationalPark", "Route29", "Route30", "Route33",
    "Route35", "Route37", "Route38", "Route44", "Route46", "AzaleaTown", "LakeOfRage",
)
COASTS = {
    "GoldenrodCity", "OlivineCity", "CianwoodCity", "Route32", "Route34",
    "Route40", "Route41", "Route27", "Route26", "OlivineLighthouse_Exterior",
}
EXTRA_COASTS = {"NewBarkTown", "CherrygroveCity"}
DOORS = (
    ("NewBarkTown", ((7, 21), (16, 8))),
    ("CherrygroveCity", ((35, 15), (55, 21))),
    ("Route30", ((24, 6), (11, 67))),
    ("Route27", ((36, 12), (51, 10))),
)
SEAMS = (
    ("Route34", ((3, 0),), "GoldenrodCity", ((67, 63),)),
    ("Route43", ((15, 63),), "MahoganyTown", ((15, 0),)),
    ("BlackthornCity", ((0, 33), (0, 34), (0, 35)), "Route44", ((95, 1), (95, 2), (95, 3))),
    ("Route40", ((31, 14),), "OlivineCity", ((0, 46),)),
)

MASK = 0x3FF
SOLID = 0x400
COVERED = 0x1000
OUTDOOR = "RUSTBORO_CITY"
HOUSE = "LITTLEROOT_TOWN_BRENDANS_HOUSE_1F"
CAVE = "GRANITE_CAVE_1F"


def words(path):
    return [word for word, in iter_unpack("<H", path.read_bytes())]


def write_words(path, values):
    path.write_bytes(pack(f"<{len(values)}H", *values))


def neighbors(x, y):
    return ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))


def floor_component(width, blocks, starts):
    """Return all open cells reachable from any actual room entrance."""
    def open_at(point):
        x, y = point
        return 0 <= x < width and 0 <= y < len(blocks) // width and not blocks[y * width + x] & COLLISION

    seen = {point for point in starts if open_at(point)}
    pending = deque(seen)
    while pending:
        for point in neighbors(*pending.popleft()):
            if point not in seen and open_at(point):
                seen.add(point)
                pending.append(point)
    return seen


class Map:
    def __init__(self, tree, entry, evidence, assets):
        self.entry = entry
        self.evidence = evidence
        name = entry["name"].removesuffix("_Layout")
        self.event_path = tree / "data/maps" / name / "map.json"
        self.events = json.loads(self.event_path.read_text())
        self.warps = {(w["x"], w["y"]): w for w in self.events["warp_events"]}
        self.occupied = {(e["x"], e["y"]) for key in ("object_events", "coord_events", "bg_events")
                         for e in self.events.get(key, ())} | self.warps.keys()
        self.events_dirty = False
        self.width, self.height = entry["width"], entry["height"]
        self.path = tree / entry["blockdata_filepath"]
        self.border_path = tree / entry["border_filepath"]
        self.blocks = words(self.path)
        self.original = tuple(self.blocks)
        self.border = words(self.border_path)
        self.primary, self.secondary = (
            assets[entry[f"{role}_tileset"]] for role in ("primary", "secondary")
        )

    def index(self, point):
        x, y = point
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise ValueError(f"{self.path}: invalid point {point}")
        return y * self.width + x

    def metatile(self, point):
        return self.blocks[self.index(point)] & MASK

    def put(self, point, number):
        i = self.index(point)
        self.blocks[i] = replace_metatile_id(self.blocks[i], number)

    def attr(self, number):
        bank = self.primary if number < TILES_PER_BANK else self.secondary
        return bank.attributes[number % TILES_PER_BANK]

    def require_warp(self, point):
        warp = self.warps.get(point)
        if warp is None or self.blocks[self.index(point)] & COLLISION:
            raise ValueError(f"{self.path}: expected an open warp at {point}")
        return warp


class Bank:
    """Edit a generated Emerald bank in place, keeping all allocated indices stable."""
    def __init__(self, source):
        data = NativeBank.read(source, frlg=False)
        self.source = source
        self.tiles = list(data.pixels)
        self.palettes = data.palettes
        self.cells = list(iter_unpack("<8H", source.with_name("metatiles.bin").read_bytes()))
        self.attributes = words(source.with_name("metatile_attributes.bin"))
        self.initial_size = len(self.cells)
        self.dirty = False

    def save(self):
        if not self.dirty:
            return
        self.source.write_bytes(_tile_png(tuple(self.tiles), self.palettes[min(self.palettes)]))
        write_words(self.source.with_name("metatiles.bin"), [ref for cell in self.cells for ref in cell])
        write_words(self.source.with_name("metatile_attributes.bin"), self.attributes)


def palette_match(pixels, palettes):
    """Fit one 4bpp tile. Index zero is always transparent."""
    unique = set(pixels) - {(0, 0, 0, 0)}
    best = None
    for number, palette in sorted(palettes.items()):
        mapping = {}
        for color in unique:
            distance, index = min((sum((a - b) ** 2 for a, b in zip(color[:3], rgb)), i)
                                  for i, rgb in enumerate(palette) if i)
            mapping[color] = index, distance
        error = sum(mapping[pixel][1] for pixel in pixels if pixel[3])
        if best is None or error < best[0]:
            best = error, number, bytes(mapping[pixel][0] if pixel[3] else 0 for pixel in pixels)
    return best[1:]


class Allocation:
    """Allocate either one local bank or matching slots in every outdoor primary."""
    def __init__(self, banks, tile_start, users, reserved=()):
        self.banks = banks
        self.tile_start = tile_start
        self.palettes = banks[0].palettes
        if any(bank.palettes != self.palettes for bank in banks):
            raise ValueError("Johto shared banks have different palettes")
        referenced = {ref & MASK for bank in users for cell in bank.cells for ref in cell}
        self.free = iter(i for i in range(TILES_PER_BANK)
                         if i not in reserved and i + tile_start not in referenced
                         and all(bank.tiles[i] == BLANK_TILE for bank in banks))
        self.tiles = {pixels: i for i, pixels in enumerate(banks[0].tiles)
                      if i not in reserved and all(bank.tiles[i] == pixels for bank in banks)}
        self.cells = {}
        self.picture_tiles = {}
        self.next_cell = max(len(bank.cells) for bank in banks)

    def tile(self, pixels):
        if pixels not in self.tiles:
            i = next(self.free, None)
            if i is None:
                raise ValueError(f"{self.banks[0].source}: no free Johto tile slots")
            for bank in self.banks:
                bank.tiles[i] = pixels
            self.tiles[pixels] = i
        return self.tiles[pixels] + self.tile_start

    def tile_ref(self, pixels, reuse_flips):
        if reuse_flips:
            for variant, hflip, vflip in _tile_variants(pixels):
                if variant in self.tiles:
                    return (self.tiles[variant] + self.tile_start) | (hflip << 10) | (vflip << 11)
        return self.tile(pixels)

    def metatile(self, refs, attribute):
        key = refs, attribute
        if key in self.cells:
            return self.cells[key]
        i = self.next_cell
        if i >= TILES_PER_BANK:
            raise ValueError(f"{self.banks[0].source}: too many Johto metatiles")
        self.next_cell += 1
        for bank in self.banks:
            padding = i - len(bank.cells)
            bank.cells.extend([(0,) * 8] * padding)
            bank.attributes.extend([COVERED] * padding)
            bank.cells.append(refs)
            bank.attributes.append(attribute)
            bank.dirty = True
        self.cells[key] = i + self.tile_start
        return self.cells[key]

    def picture(self, image, attribute, underlay=None, *, reuse_flips=False):
        refs = []
        for x, y in ((0, 0), (8, 0), (0, 8), (8, 8)):
            pixels = tuple(image.crop((x, y, x + 8, y + 8)).getdata())
            if any(pixel[3] for pixel in pixels):
                key = pixels, reuse_flips
                if key not in self.picture_tiles:
                    palette, bits = palette_match(pixels, self.palettes)
                    self.picture_tiles[key] = self.tile_ref(bits, reuse_flips) | palette << 12
                refs.append(self.picture_tiles[key])
            else:
                refs.append(0)
        layers = tuple(refs) + (0,) * 4 if underlay is None else underlay + tuple(refs)
        return self.metatile(layers, (attribute & 0xFFF) | COVERED)


def render_native(image_api, layout, number):
    """Read the rendered 16x16 native cell, with transparent pixels intact."""
    refs = layout.metatile(number).tiles
    return render_layers(image_api, ((layout.tile(ref)[1:], ref.hflip, ref.vflip) for ref in refs))


def render_layers(image_api, layers):
    image = image_api.new("RGBA", (16, 16))
    for i, ((bits, palette), hflip, vflip) in enumerate(layers):
        for y in range(8):
            for x in range(8):
                ink = bits[(7 - y if vflip else y) * 8 + (7 - x if hflip else x)]
                if ink:
                    image.putpixel((x + i % 2 * 8, y + i % 4 // 2 * 8), (*palette[ink], 255))
    return image


def floor_number(map_, point):
    """Warp art can occupy a landing. Prefer the actual neighboring room floor."""
    x, y = point
    for p in ((x, y + 1), (x, y - 1), (x - 1, y), (x + 1, y)):
        if (0 <= p[0] < map_.width and 0 <= p[1] < map_.height and p not in map_.warps
                and not map_.blocks[map_.index(p)] & COLLISION):
            return map_.metatile(p)
    return map_.metatile(point)


def floor_rank(warp):
    dest = warp.rsplit("_", 1)[-1]
    if dest == "DECK":
        return 6
    if dest == "MART":
        return 0
    if dest.endswith("F") and dest[:-1].lstrip("B").isdigit():
        return int(dest[:-1].replace("B", "-"))
    raise ValueError(f"Unknown Johto stair floor in {warp}")


def install_border_rendering(tree, layout_ids, forest, sea):
    """Select an authored coastal border course only for undefined camera cells."""
    path = tree / "src/fieldmap.c"
    anchor = "u32 MapGridGetMetatileIdAt(s32 x, s32 y)\n"
    body = path.read_text()
    if body.count(anchor) != 1:
        raise ValueError("Johto coastal border hook no longer matches fieldmap.c")
    cases = "".join(f"    case {layout_id}:\n" for layout_id in sorted(layout_ids))
    hook = """#ifdef HORIZON_M5_WORLD
static u16 GetJohtoCoastalBorder(s32 x, s32 y, u16 fallback)
{
    const struct MapLayout *layout = gMapHeader.mapLayout;
    const u16 *courses = layout->border + 4;
    s32 width = layout->width;
    s32 height = layout->height;

    switch (gMapHeader.mapLayoutId)
    {
""" + cases + """        break;
    default:
        return fallback;
    }

    x -= MAP_OFFSET;
    y -= MAP_OFFSET;
    if (y < 0 || y >= height)
    {
        s32 column = min(max(x, 0), width - 1);
        u16 cell = courses[2 * ((y < 0 ? 0 : width) + column) + (y & 1)] & MAPGRID_METATILE_ID_MASK;
        // Clamp the terrain sample at the corner, but continue the tree pattern.
        if ((x < 0 || x >= width) && cell != JOHTO_SEA_COURSE)
        {
            static const u16 forest[] = { JOHTO_FOREST_COURSES };
            return forest[2 * (y & 1) + (x & 1)];
        }
        return cell;
    }
    else
    {
        s32 row = min(max(y, 0), height - 1);
        return courses[2 * (2 * width + (x < 0 ? 0 : height) + row) + (x & 1)] & MAPGRID_METATILE_ID_MASK;
    }
}
#endif

"""
    hook = hook.replace("JOHTO_SEA_COURSE", str(sea))
    hook = hook.replace("JOHTO_FOREST_COURSES", ", ".join(str(cell) for cell in forest))
    start = body.index(anchor)
    old = """    if (block == MAPGRID_UNDEFINED)
        return GetBorderBlockAt(x, y) & MAPGRID_METATILE_ID_MASK;
"""
    new = """#ifdef HORIZON_M5_WORLD
    if (block == MAPGRID_UNDEFINED || !AreCoordsWithinMapGridBounds(x, y))
        return GetJohtoCoastalBorder(x, y, GetBorderBlockAt(x, y) & MAPGRID_METATILE_ID_MASK);
#else
""" + old + """#endif
"""
    if body[start:].count(old) != 1:
        raise ValueError("Johto coastal border fallback changed")
    path.write_text(body[:start] + hook + body[start:].replace(old, new, 1))


def gate_art(image, image_draw, art, direction):
    """Assemble a double-width masonry arch with open approaches under its lintel."""
    stone = art("SLATEPORT_CITY", 0x245)
    roof = art("ROUTE110", 0x28B)
    passage = image.new("RGBA", (32, 16))
    for x in (0, 16):
        passage.paste(art(OUTDOOR, 0x2BB), (x, 0))
    lintel = image.new("RGBA", passage.size)
    for x in (0, 16):
        lintel.paste(roof, (x, 0))
    mask = image.new("L", passage.size)
    image_draw.Draw(mask).polygon(((0, 7), (3, 3), (11, 0), (20, 0), (28, 3),
                                  (31, 7), (31, 9), (24, 9), (20, 5), (11, 5),
                                  (7, 9), (0, 9)), fill=255)
    passage.paste(lintel, mask=mask)
    passage.paste(stone.crop((3, 1, 8, 10)), (1, 7))
    passage.paste(stone.crop((8, 1, 13, 10)), (26, 7))
    if direction in "WE":
        passage = passage.transpose(image.Transpose.ROTATE_90 if direction == "W"
                                    else image.Transpose.ROTATE_270)
    return passage


def complete_tree_footprints(candidates):
    """Keep only grid-aligned 2×2 footprints entirely within eligible terrain."""
    for x, y in sorted(candidates):
        if x % 2 or y % 2:
            continue
        square = ((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1))
        if all(point in candidates for point in square):
            yield from square


def breakwater_rock(image, image_draw, variant):
    rock = image.new("RGBA", (16, 16))
    d = image_draw.Draw(rock)
    crest = 5 + variant
    d.line((1, 13, 5, 15, 11, 15, 15, 12), fill="#a5ceef")
    d.polygon(((0, 10), (2, crest), (7, 1), (12, 3), (15, 9), (13, 12), (5, 14)),
              fill="#5a6373", outline="#31394a")
    d.polygon(((2, 9), (4, crest), (7, 3), (11, 4), (13, 8), (8, 10)),
              fill="#949ca5")
    d.line((4, crest, 7, 3, 10, 4), fill="#d6d6c6")
    if variant % 2:
        rock = rock.transpose(image.Transpose.FLIP_LEFT_RIGHT)
    return rock


def convert(tree, heartgold=None):
    from PIL import Image, ImageDraw

    def read(path):
        return json.loads((tree / path).read_text())

    evidence = {m["name"]: m for m in read("m4-johto-conversion-maps.json")}
    evidence.update({name: dict(name=name, seam_metatiles=None) for name in SUPPLEMENTAL})
    layouts = {d["name"].removeprefix("Johto_").removeprefix("Kanto_").removesuffix("_Layout"): d
               for d in read("data/layouts/layouts.json")["layouts"]
               if d["name"].startswith("Johto_") or d["name"] == "Kanto_Route28_Link_Layout"}
    symbols = {d[f"{role}_tileset"] for d in layouts.values() for role in ("primary", "secondary")}
    banks = {}
    for symbol in sorted(symbols):
        role = "primary" if symbol.endswith("Primary") else "secondary"
        directory = symbol.removeprefix("gTileset_Johto").removesuffix(role.title()).lower()
        path = tree / "data/tilesets" / role / f"johto_{directory}" / "tiles.png"
        banks[symbol] = Bank(path)
    maps = {name: Map(tree, layouts[name], data, banks) for name, data in evidence.items()}
    outdoor = [m for m in maps.values() if m.evidence["seam_metatiles"]]
    outdoor_primary = list(dict.fromkeys(m.primary for m in outdoor))
    shared = Allocation(outdoor_primary, 0, [*outdoor_primary, *(m.secondary for m in outdoor)],
                        reserved=ANIMATED)
    findings = {}

    @cache
    def native(name):
        return NativeLayout.read(tree, "LAYOUT_" + name)

    @cache
    def original(name):
        return NativeLayout.read(tree, layouts[name]["id"])

    @cache
    def art(name, number):
        return render_native(Image, native(name), number)

    @cache
    def local(bank):
        # The Pacifidlog callback uses these secondary ranges in two outdoor banks.
        reserved = range(464, TILES_PER_BANK) if any(
            m.secondary is bank and (m.evidence["native_assembly"] or {}).get(
                "secondary_animation_callback") == "InitTilesetAnim_Pacifidlog" for m in outdoor
        ) else ()
        return Allocation([bank], TILES_PER_BANK, [bank], reserved)

    def put_picture(m, point, image, *, common=False, water=False, behavior=None, reuse_flips=False):
        allocator = shared if common else local(m.secondary)
        underlay = m.primary.cells[sea][:4] if water else None
        attribute = m.attr(m.metatile(point))
        if behavior is not None:
            attribute = (attribute & ~0xFF) | behavior
        number = allocator.picture(image, attribute, underlay, reuse_flips=reuse_flips)
        m.put(point, number)

    @cache
    def render_staged(m, number):
        def layer(ref):
            tile, palette = ref & MASK, ref >> 12
            pixels = m.primary if tile < TILES_PER_BANK else m.secondary
            colors = m.primary if palette < PRIMARY_PALETTES else m.secondary
            return (pixels.tiles[tile % TILES_PER_BANK], colors.palettes[palette]), ref & 0x400, ref & 0x800

        bank = m.primary if number < TILES_PER_BANK else m.secondary
        return render_layers(Image, map(layer, bank.cells[number % TILES_PER_BANK]))

    def report(number, name, points=(), **details):
        m = maps[name]
        findings[f"J-{number:03}"] = dict(
            map=name, cells=[dict(x=x, y=y, before=m.original[m.index((x, y))],
                                 after=m.blocks[m.index((x, y))]) for x, y in points], **details)

    for number, (name, gates) in enumerate(GATES, 1):
        m = maps[name]
        points = []
        for x, y, direction in gates:
            image = gate_art(Image, ImageDraw, art, direction)
            second = (x + 1, y) if direction in "NS" else (x, y + 1)
            for i, point in enumerate(((x, y), second)):
                if "GATEHOUSE" not in m.require_warp(point)["dest_map"]:
                    raise ValueError(f"{name} {point}: expected a gatehouse warp")
                left, top = (16 * i, 0) if direction in "NS" else (0, 16 * i)
                put_picture(m, point, image.crop((left, top, left + 16, top + 16)), common=True)
                points.append(point)
            if (name, x, y) == ("IlexForest", 12, 17):
                # The southern row is a second set of triggers under the same arch.
                for i, point in enumerate(((12, 18), (13, 18))):
                    m.require_warp(point)
                    landing = art(OUTDOOR, 0x2BB).copy()
                    inset = image.crop((16 * i, 8, 16 * (i + 1), 16))
                    landing.paste(inset, (0, 0))
                    put_picture(m, point, landing, common=True)
                    points.append(point)
        report(number, name, points)

    # Native house stairwell and cave ladders use different silhouettes for the
    # open shaft and the ascent. The paired anchor extends the same opening.
    vertical = list(VERTICAL) + [("SproutTower_3F", (((15, 27),),))]
    for number, (name, flights) in enumerate(vertical, 17):
        m = maps[name]
        for points in flights:
            dests = {m.require_warp(point)["dest_map"] for point in points}
            dest, = dests
            if dest.endswith("_EXTERIOR"):
                source, cell = "SILPH_CO_1F", 0x258
            else:
                up = floor_rank(dest) > floor_rank(name)
                if name.startswith("BurnedTower"):
                    source, cell = CAVE, 0x23D if up else 0x23F
                else:
                    source, cell = HOUSE, 0x211 if up else 0x214
            flight = art(source, cell)
            if (source, cell) == (HOUSE, 0x214):
                flight = flight.copy()
                treads = art(HOUSE, 0x211).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                flight.paste(treads.crop((2, 1, 14, 8)), (2, 4))
            if len(points) == 2:
                # Keep the native top and bottom, with the center course carrying
                # its rails/rungs through the join between both trigger cells.
                top = flight.crop((0, 0, 16, 8))
                center = flight.crop((0, 6, 16, 10))
                bottom = flight.crop((0, 8, 16, 16))
                flight = Image.new("RGBA", (16, 32))
                flight.paste(top, (0, 0))
                for y in range(8, 24, 4):
                    flight.paste(center, (0, y))
                flight.paste(bottom, (0, 24))
            for i, point in enumerate(points):
                put_picture(m, point, flight.crop((0, i * 16, 16, (i + 1) * 16)))
        if number <= 32:
            report(number, name, [point for flight in flights for point in flight])

    # Fit the native two-panel runner to one trigger cell and retain its rim.
    runner = Image.new("RGBA", (32, 16))
    runner.paste(art(HOUSE, 0x202), (0, 0))
    runner.paste(art(HOUSE, 0x203), (16, 0))
    mat = runner.resize((14, 9), Image.Resampling.NEAREST)
    for number, (name, point) in enumerate(EXITS, 33):
        m = maps[name]
        m.require_warp(point)
        image = render_native(Image, original(name), floor_number(m, point))
        image.alpha_composite(mat, (1, 5))
        put_picture(m, point, image)
        report(number, name, [point])

    for number, name in enumerate(ROOMS, 42):
        m = maps[name]
        occupied = floor_component(m.width, m.original, m.warps)
        void = m.border[0] & MASK
        padding = []
        for i, block in enumerate(m.original):
            point = i % m.width, i // m.width
            if point not in occupied and not block & COLLISION:
                if point in m.occupied:
                    raise ValueError(f"{name}: room padding contains an event at {point}")
                m.blocks[i] = replace_metatile_id(block | SOLID, void)
                padding.append(point)
        if not occupied or not padding:
            raise ValueError(f"{name}: room padding geometry changed")
        report(number, name, padding_count=len(padding), void=void)

    native_outdoor = native(OUTDOOR)
    courses = (0x1D4, 0x1D5, 0x1DC, 0x1DD, 0x170)
    compiled, _ = compile_unique([
        DonorCell(native_outdoor, cell, False, 0, ANIMATED if cell == 0x170 else {},
                  preserve_palette_indices=cell == 0x170)
        for cell in courses
    ], tree=tree)
    forest, sea = compiled.cell_ids[:4], compiled.cell_ids[4]
    shared_cells = tuple(iter_unpack("<8H", compiled.primary.files["metatiles.bin"]))
    for bank in outdoor_primary:
        for i in (*forest, sea):
            if bank.cells[i] != shared_cells[i]:
                raise ValueError(f"{bank.source}: missing the shared Johto border course {i}")

    def edge_courses(m):
        """Continue water and vegetation according to the terrain at each edge."""
        def wet_at_edge(x, y, north_south):
            wet = m.evidence["semantics"][m.index((x, y))] in (3, 4)
            edge = ([(i, y) for i in range(max(0, x - 2), min(m.width, x + 3))] if north_south
                    else [(x, i) for i in range(max(0, y - 2), min(m.height, y + 3))])
            dry = sum(m.evidence["semantics"][m.index(p)] not in (3, 4) for p in edge)
            return wet or dry < len(edge) - 1 or m.evidence["name"] == "OlivineLighthouse_Exterior"

        for y in (0, m.height - 1):
            for x, wet in enumerate(join_coastal_pairs([wet_at_edge(x, y, True) for x in range(m.width)])):
                yield from (sea, sea) if wet else (forest[x & 1], forest[2 + (x & 1)])
        for x in (0, m.width - 1):
            for y, wet in enumerate(join_coastal_pairs([wet_at_edge(x, y, False) for y in range(m.height)])):
                y_phase = (y & 1) * 2
                yield from (sea, sea) if wet else (forest[y_phase], forest[y_phase + 1])

    coasts = COASTS | EXTRA_COASTS
    for number, name in enumerate((*PERIMETERS, *sorted(EXTRA_COASTS)), 48):
        m = maps[name]
        # Replace only the redundant outer cliff course already underlying the
        # forest. Terrain changes and connection geometry remain intact.
        cliff = m.border[0] & MASK
        candidates = set()
        roles = m.evidence["art_roles"]
        for i, block in enumerate(m.original):
            x, y = i % m.width, i // m.width
            if (min(x, y, m.width - 1 - x, m.height - 1 - y) < 2
                    and block & COLLISION and (x, y) not in m.occupied
                    and (block & MASK == cliff or roles[i] == "cliff" and m.attr(block & MASK) & 0xFFF == 0)):
                candidates.add((x, y))
        fringe = list(complete_tree_footprints(candidates))
        for x, y in fringe:
            block = m.metatile((x, y))
            number_at_edge = forest[(y & 1) * 2 + (x & 1)]
            if m.attr(block) != m.attr(number_at_edge):
                number_at_edge = shared.metatile(m.primary.cells[number_at_edge], m.attr(block))
            m.put((x, y), number_at_edge)
        fallback = (sea,) * 4 if name in coasts else forest
        border = [replace_metatile_id(block, cell) for block, cell in zip(m.border, fallback, strict=True)]
        if name in coasts:
            border.extend(0x3400 | cell for cell in edge_courses(m))
        m.border = border
        if number <= 72:
            report(number, name, fringe, border=border[:4], coastal_courses=len(border) - 4)

    for number, (name, points) in enumerate(DOORS, 111):
        m = maps[name]
        changed = []
        for x, y in points:
            m.require_warp((x, y))
            door, window = (x - 1, y - 1), (x, y - 1)
            door_id, window_id = m.metatile(door), m.metatile(window)
            if door_id == window_id or not all(m.blocks[m.index(p)] & COLLISION for p in (door, window)):
                raise ValueError(f"{name}: expected offset cottage facade at {(x, y)}")
            m.put(door, window_id)
            m.put(window, door_id)
            # Carry the actual door sill down into the active entrance square.
            sill = render_native(Image, original(name), door_id).crop((1, 12, 15, 16))
            image = render_native(Image, original(name), m.metatile((x, y)))
            image.alpha_composite(sill, (1, 0))
            put_picture(m, (x, y), image)
            changed.extend((door, window, (x, y)))
        report(number, name, changed)

    gym = maps["OlivineCity"]
    gym.require_warp((13, 14))
    facade = []
    for y in range(10, 15):
        # Drop a duplicate roof bay so the centered door and sign fit the footprint.
        for x, donor_x in enumerate((2, 4, 5, 6, 7), 11):
            point = x, y
            if point != (13, 14) and not gym.blocks[gym.index(point)] & COLLISION:
                raise ValueError(f"Olivine Gym facade would overlap a path at {point}")
            cell = native("LAVARIDGE_TOWN").block_at(donor_x, y + 1) & MASK
            put_picture(gym, point, art("LAVARIDGE_TOWN", cell))
            facade.append(point)
    report(115, "OlivineCity", facade)

    # Same material across both banks. Put a cap or rail on the already-solid
    # side only, so the existing crossing corridors keep their full width.
    fence = art("SLATEPORT_CITY", 0x245)
    rail = art("SLATEPORT_CITY", 0x234)
    for number, (left, open_points, right, blocked_points) in enumerate(SEAMS, 118):
        a, b = maps[left], maps[right]
        for open_point, blocked_point in zip(open_points, blocked_points, strict=True):
            if a.blocks[a.index(open_point)] & COLLISION or not b.blocks[b.index(blocked_point)] & COLLISION:
                raise ValueError(f"Johto J-{number}: the seam collision changed")
            if number == 121:
                ground = art("SLATEPORT_CITY", 0x233)
                obstacle = rail
            elif number == 118:
                ground = art(OUTDOOR, 0x2BB)
                obstacle = fence
            else:
                ground = art(OUTDOOR, 0x121 if number == 120 else 1)
                obstacle = rail if number == 120 else fence
            put_picture(a, open_point, ground, common=True)
            put_picture(b, blocked_point, obstacle, common=True)
        details = {}
        if number == 121:
            # The solid peninsula behind the quay is visible across the seam.
            # Use a wooded crest above the retaining course along the water.
            for y in range(42, 47):
                for x in range(1, 7):
                    point = x, y
                    block = b.blocks[b.index(point)]
                    if not block & COLLISION or point in b.occupied or block & MASK != 0x076:
                        continue
                    if y == 46:
                        put_picture(b, point, fence, common=True)
                    elif x == 4:
                        # End the wooded course at the quay wall beside the paving.
                        put_picture(b, point, rail, common=True)
                    else:
                        course = forest[(y & 1) * 2 + (x & 1)]
                        b.put(point, shared.metatile(b.primary.cells[course], b.attr(block & MASK)))
            shoreline = []
            rocks = [breakwater_rock(Image, ImageDraw, variant) for variant in range(3)]
            for y in range(47, 52):
                for x in (4, 5):
                    point = x, y
                    i = b.index(point)
                    block = b.blocks[i]
                    if not block & COLLISION or point in b.occupied or block & MASK != 0x076:
                        raise ValueError(f"Olivine shoreline geometry changed at {point}")
                    put_picture(b, point, rocks[(x + 2 * y) % len(rocks)], common=True, water=True)
                    shoreline.append(dict(x=x, y=y, before=b.original[i], after=b.blocks[i]))
            details["shoreline_cells"] = shoreline
        report(number, left, open_points, opposite=right, opposite_cells=[
            dict(x=x, y=y, before=b.original[b.index((x, y))], after=b.blocks[b.index((x, y))])
            for x, y in blocked_points
        ], **details)

    dress_landmarks(maps, original, render_native, put_picture, report, art)
    convergence = johto_terrain(maps, outdoor, original, put_picture, art, seam_cells, Image, ImageDraw)

    # Emerald fills eight columns on the east side of the backup map. The
    # legacy shared strip is seven cells deep. Preserve any eighth-column art
    # exactly by relocating its local primary references into the shared bank.
    by_constant = {map_id(name): m for name, m in maps.items()}
    east_margin_cells = 0
    for m in outdoor:
        for connection in m.evidence["connections"]:
            if connection["direction"] != "right":
                continue
            other, offset = by_constant[connection["map"]], connection["offset"]
            if other.primary is m.primary or other.width < 8:
                continue
            prefix_limit = other.evidence["seam_metatiles"]["_prefix_limit"]
            for y in range(max(0, -7 - offset), min(other.height, m.height + 7 - offset)):
                point = 7, y
                original_id = other.metatile(point)
                if original_id < prefix_limit or original_id in shared.cells.values():
                    continue
                if original_id >= TILES_PER_BANK:
                    raise ValueError(f"{other.path}: secondary art in east margin at {point}")
                refs = []
                for ref in other.primary.cells[original_id]:
                    tile = ref & MASK
                    if tile >= TILES_PER_BANK or ref >> 12 >= 6:
                        raise ValueError(f"{other.path}: nonportable primary art at {point}")
                    portable = tile if tile in ANIMATED or tile == 0 else shared.tile(other.primary.tiles[tile])
                    refs.append((ref & ~MASK) | portable)
                other.put(point, shared.metatile(tuple(refs), other.attr(original_id)))
                east_margin_cells += 1

    fidelity = dress_fidelity(maps, Image, ImageDraw, render_staged, put_picture, heartgold=heartgold)

    # Replace surviving quadrants of any pre-existing or architecture-clipped
    # 2x2 tree crown with a native 1x1 solid shrub while preserving complete
    # alternative crowns (edge-shaded and Ecruteak autumn/green overlaps).
    standard_canopy = (0x118, 0x123, 0x12E, 0x139)

    @cache
    def canopy_shrub(name):
        return shrub(render_native(Image, original(name), 0x7B).copy(), ImageDraw.Draw)

    by_id = {m.events["id"]: m for m in maps.values()}
    clipped_canopies = 0
    for m in outdoor:
        name = m.evidence["name"]
        alternatives = (
            (0x1A6, 0x202) if name == "EcruteakCity" else (0x1A6,),
            (0x1A7,),
            (0x1A9, 0x204) if name == "EcruteakCity" else (0x1A9,),
            (0x1A8,),
        )
        protected = seam_cells(m, by_id)
        for point in tuple(incomplete_canopies(m.width, m.height, tuple(m.blocks), standard_canopy, alternatives)):
            if point not in m.occupied and m.blocks[m.index(point)] & COLLISION:
                put_picture(m, point, canopy_shrub(name), common=point in protected)
                clipped_canopies += 1
        remaining = list(incomplete_canopies(m.width, m.height, tuple(m.blocks), standard_canopy, alternatives))
        if remaining:
            raise ValueError(f"{name}: incomplete 2x2 canopy remains at {remaining[0]}")
    convergence["clipped_canopies"] = clipped_canopies

    expected = {*range(1, 109), *range(111, 122)}
    if set(findings) != {f"J-{n:03}" for n in expected}:
        raise ValueError("Johto polish finding coverage changed")
    for bank in banks.values():
        bank.save()
    for m in maps.values():
        if m.events_dirty:
            m.event_path.write_text(json.dumps(m.events, indent=2) + "\n")
        if m.blocks != list(m.original):
            write_words(m.path, m.blocks)
        if m.evidence["name"] in (*PERIMETERS, *EXTRA_COASTS, *SUPPLEMENTAL):
            write_words(m.border_path, m.border)
    install_border_rendering(tree, [layouts[name]["id"] for name in coasts], forest, sea)
    return dict(findings=findings, convergence=convergence, fidelity=fidelity, map_count=len(maps),
                supplemental_stairs=["SproutTower_3F"],
                supplemental_coasts=sorted(EXTRA_COASTS),
                east_margin_cells=east_margin_cells,
                metatiles_added={symbol: len(bank.cells) - bank.initial_size
                                 for symbol, bank in banks.items() if bank.dirty})

"""Last-pass, graphics-only substitutions on six M5 routes."""
import json
from struct import iter_unpack, pack, unpack_from

from PIL import Image


# Each entry specifies the original metatile, motif and exact local coordinates.
# A pair of adjacent crown halves is one tree. Avoid events, including the
# Route 17 cyclist at (4, 116) and the Route 29 catching demo at (61, 16).
ROUTES = {
    "Johto_Route29": ("hns_johto_general", "hns_new_bark_town", (
        (0x014, "sun", ((24, 9), (44, 9))),
        (0x015, "sun", ((25, 9), (45, 9))),
    )),
    "Johto_Route30": ("hns_johto_general", "hns_cherrygrove_city", (
        (0x014, "blossom", ((16, 9), (38, 31))),
        (0x015, "blossom", ((39, 31),)),
    )),
    "Route5_Frlg": ("johto_kantogeneral", "johto_kanto29", (
        (0x010, "shade", ((10, 3), (10, 25))),
        (0x011, "shade", ((11, 3), (11, 25))),
        (0x010, "light", ((36, 23), (38, 23))),
        (0x0AF, "sand", ((16, 13), (16, 14), (31, 5), (31, 6), (31, 7))),
    )),
    "Route17_Frlg": ("johto_kantogeneral", "johto_kanto27", (
        (0x2CB, "reflector", ((3, 28), (3, 72), (3, 114))),
        (0x2CC, "seam", ((4, 28), (4, 72), (4, 114))),
        (0x2CD, "seam", ((5, 72),)),
    )),
    "Sinnoh_Route201": ("morti_general", "morti_petalburg", (
        (0x121, "warm", ((34, 15), (35, 15), (51, 15), (52, 15), (53, 15))),
    )),
    "Sinnoh_ROUTE_202": ("morti_general", "morti_petalburg", (
        (0x121, "grit", ((8, 20), (9, 20), (23, 27), (24, 27))),
        (0x1D6, "pine", ((16, 2), (6, 30))),
        (0x1D7, "pine", ((17, 2), (7, 30))),
    )),
}


def decorate(tile, motif):
    """Use the source palette, except for Cherrygrove's pink flower overlay."""
    if motif in ("shade", "light", "pine"):
        ramp = {"shade": {1: 2, 2: 3}, "light": {2: 1, 3: 2},
                "pine": {1: 2, 2: 3, 3: 4}}[motif]
        tile.putdata([ramp.get(v, v) for v in tile.getdata()])
    elif motif == "sun":
        for point in ((3, 2), (4, 2), (2, 3), (6, 5), (5, 6), (6, 6)):
            tile.putpixel(point, 9)
    elif motif == "blossom":
        tile.putdata([{1: 3, 2: 4, 3: 8, 4: 9}.get(v, v) for v in tile.getdata()])
        for point in ((2, 1), (3, 2), (5, 4), (6, 5), (4, 5), (5, 6)):
            tile.putpixel(point, 2)
        tile.putpixel((5, 5), 5)
    elif motif in ("sand", "warm", "grit"):
        light, dark = {"sand": (6, 12), "warm": (11, 13), "grit": (3, 5)}[motif]
        for x, y in ((1, 2), (2, 2), (5, 5), (6, 4)):
            tile.putpixel((x, y), light)
            tile.putpixel((x, y + 1), dark)
    elif motif == "reflector":
        tile.paste(9, (0, 2, 2, 6))
        tile.paste(1, (0, 2, 2, 4))
    elif motif == "seam":
        tile.paste(6, (0, 7, 8, 8))
    else:
        raise ValueError(motif)


def words(path):
    return [v for v, in iter_unpack("<H", path.read_bytes())]


def tile_box(index):
    x, y = index % 16 * 8, index // 16 * 8
    return x, y, x + 8, y + 8


def install(tree):
    layouts = tree / "data/layouts/layouts.json"
    manifest = layouts.read_bytes()
    entries = json.loads(manifest)["layouts"]
    report = {}
    for name, (primary, secondary, accents) in ROUTES.items():
        layout = next(e for e in entries if e["blockdata_filepath"] == f"data/layouts/{name}/map.bin")
        header = tree / "data/maps" / name / "map.json"
        border = tree / layout["border_filepath"]
        before = header.read_bytes(), border.read_bytes()
        events = {(e["x"], e["y"]) for k, group in json.loads(before[0]).items()
                  if k.endswith("_events") for e in group}
        users = [e for e in entries if e["secondary_tileset"] == layout["secondary_tileset"]]
        if any(e["primary_tileset"] not in (layout["primary_tileset"], "gTileset_HnsJohto_NorthEast") for e in users):
            raise ValueError(f"{name}: secondary bank paired with unexpected primary")
        used = {v & 1023 for e in users for k in ("blockdata_filepath", "border_filepath")
                for v in words(tree / e[k])}
        frlg = layout.get("layout_version") == "frlg"
        base, stride = (640, 4) if frlg else (512, 2)
        banks = (tree / "data/tilesets/primary" / primary, tree / "data/tilesets/secondary" / secondary)
        sheets = [Image.open(d / "tiles.png") for d in banks]
        metas = [bytearray((d / "metatiles.bin").read_bytes()) for d in banks]
        attrs = [bytearray((d / "metatile_attributes.bin").read_bytes()) for d in banks]
        # All five secondary banks have no animation uploads (Petalburg's
        # initializer sets its callback to NULL). Reserve every referenced tile,
        # even those used only by metatiles absent from the current maps.
        reserved = {v & 1023 for d in banks for v in words(d / "metatiles.bin")}
        if any(e["primary_tileset"] == "gTileset_HnsJohto_NorthEast" for e in users):
            reserved.update(v & 1023 for v in words(tree / "data/tilesets/primary/hns_johto_north_east/metatiles.bin"))
        sheet = sheets[1]
        if sheet.width != 128 or sheet.height * 2 > 1024 - base or sheet.mode != "P":
            raise ValueError(f"{name}: unexpected secondary tile sheet")
        free = [i for i in range(sheet.height * 2) if base+i not in reserved
                and not sheet.crop(tile_box(i)).getbbox()]
        path = tree / layout["blockdata_filepath"]
        original = words(path)
        edited = original.copy()
        changed = set()
        clones = {}

        def raw(number):
            bank = int(number >= base)
            offset = (number - bank * base) * stride
            return bytes(attrs[bank][offset:offset+stride])

        for source, motif, points in accents:
            bank = int(source >= base)
            attribute = raw(source)
            expected = 0x8C8 if name == "Route17_Frlg" else 0x800 if name == "Route5_Frlg" else 0
            if source == 13 or attribute != expected.to_bytes(stride, "little"):
                raise ValueError(f"{name}: unexpected attribute on {source:#x}")
            refs = list(unpack_from("<8H", metas[bank], 16 * (source - bank * base)))
            targets = {"sun": (23,), "blossom": (23,), "shade": (45, 49), "light": (45,),
                       "sand": (216,), "reflector": (704,), "seam": (690,),
                       "warm": (264,), "grit": (264,), "pine": (9, 25)}[motif]
            for i, ref in enumerate(refs):
                tile = ref & 1023
                if tile not in targets or (motif == "seam" and i >= 2):
                    continue
                key = motif, tile
                if key not in clones:
                    pixels = sheets[int(tile >= base)].crop(tile_box(tile if tile < base else tile-base))
                    decorate(pixels, motif)
                    index = free.pop()
                    sheet.paste(pixels, tile_box(index))
                    clones[key] = base + index
                refs[i] = (ref & 0xC00) | (0xC000 if motif == "blossom" else ref & 0xF000) | clones[key]
            if pack("<8H", *refs) == metas[bank][16*(source-bank*base):16*(source-bank*base+1)]:
                raise ValueError(f"{name}: motif no longer matches")
            # MortiPetalburg is full. Reuse only all-zero holes outside every
            # layout and border, never a populated but currently invisible tile.
            count = len(metas[1]) // 16
            slot = count
            if count == 1024 - base:
                slot = next(i for i in range(count-1, -1, -1) if base+i not in used
                            and not any(metas[1][16*i:16*i+16]) and not any(raw(base+i)))
            if slot + base >= 1024 or slot + base in used:
                raise ValueError(f"{name}: unsafe secondary metatile slot")
            metas[1][16*slot:16*slot+16] = pack("<8H", *refs)
            attrs[1][stride*slot:stride*(slot+1)] = attribute
            used.add(base + slot)
            for x, y in points:
                pos = y * layout["width"] + x
                if (x, y) in events or edited[pos] & 1023 != source or pos in changed:
                    raise ValueError(f"{name}: unexpected source or event at {(x, y)}")
                edited[pos] = (original[pos] & 0xFC00) | (base + slot)
                changed.add(pos)
        sheet.save(banks[1] / "tiles.png", bits=4)
        (banks[1] / "metatiles.bin").write_bytes(metas[1])
        (banks[1] / "metatile_attributes.bin").write_bytes(attrs[1])
        path.write_bytes(pack(f"<{len(edited)}H", *edited))

        # Equality of the directed movement inputs at every cell preserves
        # reachability from every entrance, including surf and one-way edges.
        attrs[1] = (banks[1] / "metatile_attributes.bin").read_bytes()
        if before != (header.read_bytes(), border.read_bytes()) or manifest != layouts.read_bytes():
            raise ValueError(f"{name}: header, events, connections or border changed")
        if len(original) != layout["width"] * layout["height"]:
            raise ValueError(f"{name}: invalid dimensions")
        for pos, (old, new) in enumerate(zip(original, words(path), strict=True)):
            if ((old ^ new) & 0xFC00 or raw(old & 1023) != raw(new & 1023)
                    or (old != new) != (pos in changed)):
                raise ValueError(f"{name}: movement change at {pos}")
        report[name] = dict(cells=len(changed), tiles=len(clones), metatiles=len(accents))
    return report

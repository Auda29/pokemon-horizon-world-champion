"""Generate M5 doorway sheets and pack FireRed tread frames into the final banks."""

import json
import re
from struct import iter_unpack, pack, unpack_from


# Inclusive jambs and lintel/sill excluded from the moving panel. Each entry
# describes the aperture in the *packed* closed metatile, not a donor tile ID.
# Values are (left, top, right-exclusive, bottom-exclusive).
SLIDING = {
    "JohtoKanto": {0x50, 0x10F, 0x20B, 0x23A, 0x258, 0x26D},
    "Hns": {0x62, 0x15B, 0x2DD, 0x2FF, 0x32B, 0x333},
    "SinnohMorti": {0x41, 0x61, 0x1CD, 0x1DB, 0x21D, 0x22B, 0x25C, 0x285, 0x32D},
}
APERTURES = {
    "JohtoKanto": {
        0x50: (1, 1, 15, 14), 0x10F: (1, 1, 15, 14), 0x20B: (0, 0, 16, 14),
        0x227: (3, 0, 13, 16), 0x23A: (1, 0, 15, 14), 0x258: (0, 0, 16, 14),
        0x26D: (1, 0, 15, 14),
    },
    "Hns": {
        0x62: (1, 1, 15, 14), 0x15B: (1, 1, 15, 14), 0x2DD: (0, 0, 16, 3),
        0x2FF: (1, 1, 15, 14), 0x32B: (1, 1, 15, 14), 0x333: (1, 1, 15, 14),
    },
    "SinnohMorti": {
        0x41: (1, 1, 15, 14), 0x61: (1, 1, 15, 14), 0x1CD: (1, 1, 15, 14),
        0x1DB: (1, 1, 15, 14), 0x21D: (1, 0, 15, 13), 0x22B: (1, 1, 15, 14),
        0x25C: (1, 1, 15, 14), 0x285: (0, 1, 16, 14), 0x32D: (1, 1, 15, 13),
    },
}


def tile_pixels(image, ref, base):
    """Expand a screen entry, baking both GBA flip bits into the pixels."""
    from PIL import Image
    index = (ref & 1023) - base
    x, y = index % 16 * 8, index // 16 * 8
    if index < 0 or y >= image.height or image.width != 128:
        raise ValueError(f"Unloaded tile {ref:#x} in bank {base}")
    tile = image.crop((x, y, x + 8, y + 8))
    if ref & 1024:
        tile = tile.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if ref & 2048:
        tile = tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    return tile.tobytes()


def scratch(used):
    # Reserve every referenced tile, including unplaced variants and borders.
    # The only primary-bank gap we need (Goldenrod) is above all primary DMA.
    for start in range(1016, 511, -1):
        if used.isdisjoint(range(start, start + 8)):
            return start
    raise ValueError("No eight free BG tiles for door animation")


def door_frames(tiles, bounds, sliding, shadow, shutter=False):
    """Animate both layers. The engine draws the original metatile at time zero."""
    left, top, right, bottom = bounds
    width = right - left
    frames = bytearray()
    for phase in (1, 2, 3):
        pixels = bytearray()
        for i, tile in enumerate(tiles):
            for j, value in enumerate(tile):
                x = i % 2 * 8 + j % 8
                y = i % 4 // 2 * 8 + j // 8
                if left <= x < right and top <= y < bottom:
                    sx, sy = x, y
                    if shutter:
                        sy += (bottom - top) * phase // 3
                        gap = sy >= bottom
                    elif sliding:
                        step = width * phase // 6
                        gap = 8 - step <= x < 8 + step
                        sx += step if x < 8 else -step
                    else:
                        # Right hinge. Compress the panel toward its fixed edge.
                        edge = left + width * phase // 3
                        gap = x < edge
                        if not gap:
                            sx = left + (x - edge) * width // (right - edge)
                    if gap:
                        value = shadow[i]
                    else:
                        source = i // 4 * 4 + sy // 8 * 2 + sx // 8
                        value = tiles[source][sy % 8 * 8 + sx % 8]
                pixels.append(value)
        frames.extend(a | b << 4 for a, b in zip(pixels[::2], pixels[1::2]))
    if len(set(bytes(frames[i:i+256]) for i in range(0, 768, 256))) != 3:
        raise ValueError("Static door animation")
    return bytes(frames)


def doorway_shadow(banks, limit, palettes):
    """Match the blue-grey recess used by the donor doors, never the lawn underneath."""
    choices = {}
    for pal in sorted(set(palettes)):
        path = banks[pal >= (7 if limit == 640 else 6)].parent / f"palettes/{pal:02d}.pal"
        colors = path.read_text().splitlines()[3:19]
        def distance(index):
            rgb = map(int, colors[index].split())
            return sum((c - target)**2 for c, target in zip(rgb, (58, 64, 92)))
        index = min(range(1, 16), key=distance)
        choices[pal] = distance(index), index
    shadow = [0]*8
    for i in range(4):
        layer = min((i, i+4), key=lambda j: choices[palettes[j]][0])
        shadow[layer] = choices[palettes[layer]][1]
    return shadow


def install_doors(tree):
    from PIL import Image
    layouts = {l["id"]: l for l in json.loads((tree / "data/layouts/layouts.json").read_text())["layouts"]}
    groups = json.loads((tree / "data/maps/map_groups.json").read_text())
    declarations = (tree / "src/data/tilesets/metatiles.h").read_text()
    paths = {"gTileset_" + name: tree / path for name, path in re.findall(
        r'gMetatiles_(\w+)\[\] = INCBIN_U16\("([^"]+)"\)', declarations)}
    entries = {}
    for group in groups["group_order"]:
        for name in groups[group]:
            if not (name.endswith("_Frlg") or name.startswith(("Kanto_", "Johto_", "Sinnoh_"))):
                continue
            room = json.loads((tree / "data/maps" / name / "map.json").read_text())
            layout = layouts[room["layout"]]
            primary, secondary = layout["primary_tileset"], layout["secondary_tileset"]
            family = next((f for f in SLIDING if primary.startswith("gTileset_" + f)), None)
            if not family:
                continue
            limit, stride = (640, 4) if layout.get("layout_version") == "frlg" else (512, 2)
            cells = (tree / layout["blockdata_filepath"]).read_bytes()
            for warp in room["warp_events"]:
                pos = (warp["y"] * layout["width"] + warp["x"]) * 2
                mt = unpack_from("<H", cells, pos)[0] & 1023
                bank = primary if mt < limit else secondary
                if bank.startswith("gTileset_HorizonM92"):
                    continue  # Trail and Silver only override terrain, never doors.
                attrs = paths[bank].with_name("metatile_attributes.bin").read_bytes()
                if attrs[mt % limit * stride] != 0x69:
                    continue
                if secondary == "gTileset_JohtoKanto15Secondary" and mt == 0x250:
                    continue  # Unlinked Sevii/Indigo cable rooms.
                # Morti's extra right-hand warp is on the adjacent window.
                dx = -1 if secondary == "gTileset_SinnohMortiValor" and mt == 0x282 else 0
                panel = unpack_from("<H", cells, pos + dx * 2)[0] & 1023
                if dx and panel != 0x22B:
                    raise ValueError(f"Missing adjacent Valor door in {name}")
                entries[primary, secondary, mt] = family, limit, dx, panel

    sheets, rows = {}, []
    for (primary, secondary, mt), (family, limit, dx, panel) in sorted(entries.items()):
        banks = paths[primary], paths[secondary]
        used = {r & 1023 for path in banks for r, in iter_unpack("<H", path.read_bytes())}
        if secondary == "gTileset_SinnohMortiMauville":
            used.update(range(1020, 1024))  # Windworks rotor
        slot = scratch(used)
        refs = unpack_from("<8H", banks[panel >= limit].read_bytes(), panel % limit * 16)
        palettes = [r >> 12 for r in refs]
        tiles = []
        for ref in refs:
            high = (ref & 1023) >= limit
            with Image.open(banks[high].with_name("tiles.png")) as image:
                tiles.append(tile_pixels(image, ref, limit if high else 0))
        shadow = doorway_shadow(banks, limit, palettes)
        sliding = panel in SLIDING[family] or (secondary == "gTileset_JohtoKanto39Secondary" and panel == 0x260)
        bounds = APERTURES[family].get(panel, (1, 1, 15, 14) if sliding else (1, 1, 14, 14))
        sheet = door_frames(tiles, bounds, sliding, shadow, panel == 0x2DD)
        index = sheets.setdefault(sheet, len(sheets))
        sound = "SLIDING" if sliding else "NORMAL"
        rows.append(f"    {{ .metatileNum = {mt:#x}, .tileset = &{primary}, .secondary = &{secondary},\n"
                    f"      .sound = DOOR_SOUND_{sound}, .size = DOOR_SIZE_1x1, .scratch = {slot}, .dx = {dx},\n"
                    f"      .tiles = sHorizonDoorSheets + {index * 768}, .palettes = (const u8[])"
                    f"{{{', '.join(map(str, palettes))}}} }},")
    (tree / "graphics/door_anims/horizon.bin").write_bytes(b"".join(sheets))
    (tree / "include/horizon_m5_doors.inc").write_text("\n".join(rows) + "\n")
    return dict(registrations=len(entries), sheets=len(sheets))


# Packed idle, FireRed idle, transition 1, transition 2. First four sections
# belong to the bottom flight, the remaining three to the upper landing.
TREADS = (
    (0x247, 0x2D0, 0x30A, 0x308), (0x248, 0x2D1, 0x30B, 0x309),
    (0x24C, 0x2D8, 0x312, 0x310), (0x24D, 0x2D9, 0x313, 0x311),
    (0x254, 0x2E3, 0x316, 0x314), (0x255, 0x2E4, 0x317, 0x315),
    (0x258, 0x2EB, 0x31E, 0x31C),
)


def install_treads(tree):
    from PIL import Image
    root = tree / "data/tilesets/secondary"
    donor, target = root / "pokemon_center_frlg", root / "johto_kanto15"
    source = (donor / "metatiles.bin").read_bytes()
    meta, attr = target / "metatiles.bin", target / "metatile_attributes.bin"
    data, attrs = bytearray(meta.read_bytes()), bytearray(attr.read_bytes())
    with Image.open(target / "tiles.png") as original:
        image = original.copy()
    primary = root.parent / "primary/johto_kanto15/metatiles.bin"
    used = {v & 1023 for v, in iter_unpack("<H", primary.read_bytes() + data)}
    free = iter(t for t in range(512, min(1016, 512 + image.width * image.height // 64)) if t not in used)
    rows, packed = [], {}
    with Image.open(donor / "tiles.png") as src:
        for idle, normal, first, second in TREADS:
            refs = unpack_from("<8H", data, (idle - 512) * 16)
            frames = [idle]
            for phase in (normal, first, second):
                fg = unpack_from("<4H", source, (phase - 640) * 16 + 8)
                new = list(refs[:4])
                for old, ref in zip(refs[4:], fg):
                    pixels = tile_pixels(src, ref, 640) if ref else bytes(64)
                    if phase == normal:
                        if pixels != (tile_pixels(image, old, 512) if old else bytes(64)):
                            raise ValueError(f"FireRed escalator mismatch at {idle:#x}")
                        continue
                    if not any(pixels):
                        new.append(0)
                        continue
                    if pixels not in packed:
                        t = packed[pixels] = next(free)
                        image.paste(Image.frombytes("P", (8, 8), pixels), (t % 16 * 8, (t - 512) // 16 * 8))
                    new.append(0xB000 | packed[pixels])
                if phase != normal:
                    frames.append(512 + len(data) // 16)
                    data.extend(pack("<8H", *new))
                    attrs.extend(attrs[(idle-512)*2:(idle-511)*2])
            rows.append("    {" + ", ".join(map(hex, frames)) + "},")
    if len(data) > 512 * 16 or len(data) != len(attrs) * 8:
        raise ValueError("Packed escalator exceeds bank")
    image.save(target / "tiles.png", bits=4)
    meta.write_bytes(data)
    attr.write_bytes(attrs)
    (tree / "include/horizon_m5_treads.inc").write_text("\n".join(rows) + "\n")

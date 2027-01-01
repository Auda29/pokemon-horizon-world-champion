"""M5 region charts. Decode the locked GBA sources only inside the private build."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
from struct import pack
import tempfile

from . import johto_hns_m5 as hns, sinnoh_morti_m5 as morti
from .pilot import write_json

WIDTH, HEIGHT = 28, 15
BASE, COLORS = 112, 48
ART = Path("graphics/pokenav/region_map")
DATA = Path("src/data/region_map")
LAYOUTS = {"johto": "johto_fly_layout.h", "sinnoh": "sinnoh_fly_layout.h",
           "kanto": "region_map_layout_kanto.h", "hoenn": "region_map_layout.h"}
# Additional locations on the donor charts, including the playable observatory
# at the north of Pastoria. The Safari game itself is not a Horizon destination.
EXTRA = {
    "johto": {"BELLCHIME_TRAIL": (11, 1), "RADIO_TOWER": (7, 8), "ROCKET_HQ": (15, 3),
              "OLIVINE_HARBOR": (6, 5)},
    "sinnoh": {"SNOWPOINT_TEMPLE": (10, 1), "SPEAR_PILLAR": (10, 5), "DISTORTION_WORLD": (11, 5),
               "SOLACEON_RUINS": (15, 8), "LOST_TOWER": (15, 9), "TURNBACK_CAVE": (18, 8),
               "SPRING_PATH": (18, 10), "OLD_CHATEAU": (5, 5), "VALLEY_WINDWORKS": (6, 8),
               "RAVAGED_PATH": (4, 9), "OREBURGH_GATE": (6, 11), "OREBURGH_MINE": (7, 13),
               "GREAT_MARSH_GATE": (14, 12)},
    "kanto": {"JOHTO_MT_SILVER": (0, 8), "KANTO_VICTORY_ROAD": (2, 4), "VIRIDIAN_FOREST": (4, 6),
              "MT_MOON": (9, 3), "CERULEAN_CAVE": (13, 2), "POWER_PLANT": (19, 5),
              "ROCK_TUNNEL": (19, 3), "DIGLETTS_CAVE": (15, 8), "SEAFOAM_ISLANDS": (8, 14),
              "S_S_ANNE": (14, 10)},
    "hoenn": {"SKY_PILLAR": (20, 9), "HORIZON_WORLD_STADIUM": (26, 13),
              "GRANITE_CAVE": (1, 13), "PETALBURG_WOODS": (0, 8), "RUSTURF_TUNNEL": (3, 5),
              "METEOR_FALLS": (1, 2), "FIERY_PATH": (6, 3), "JAGGED_PASS": (5, 2),
              "MT_PYRE": (16, 5), "SHOAL_CAVE": (24, 4), "SEAFLOOR_CAVERN": (24, 9),
              "ABANDONED_SHIP": (6, 14), "SEALED_CHAMBER": (10, 11), "NEW_MAUVILLE": (9, 7),
              "SCORCHED_SLAB": (14, 1), "VICTORY_ROAD": (26, 8), "CAVE_OF_ORIGIN": (21, 6),
              "ISLAND_CAVE": (0, 12), "DESERT_RUINS": (9, 3), "ANCIENT_TOMB": (14, 2)},
}

# Section keys differ between the HNS/Morti charts and the released ROM.
ALIASES = {"VICTORY_ROAD_HNS": "VICTORY_ROAD", "MT_STARK": "STARK_MOUNTAIN"}
OMIT = {"johto": {"TRAINER_HILL", "SAFARI_ZONE_GATE", "EMBEDDED_TOWER", "ROUTE_48", "ROUTE_47", "CLIFF_CAVE"},
        "sinnoh": {"NEWMOON_ISLAND", "BATTLE_FRONTIER", "FLOWER_PARADISE", "SEABREAK_PATH",
                   "MANIAC_TUNNEL", "TRAINER_HILL", "GREAT_MARSH", "PAL_PARK"}}
# Town gems and the painted lakes already have their own distinct artwork.
SITES = {
    "johto": "BURNED_TOWER TIN_TOWER MT_MORTAR ICE_PATH DRAGONS_DEN SPROUT_TOWER OLIVINE_LIGHTHOUSE "
             "NATIONAL_PARK DARK_CAVE RUINS_OF_ALPH VICTORY_ROAD TOHJO_FALLS WHIRL_ISLANDS UNION_CAVE "
             "SLOWPOKE_WELL ILEX_FOREST ROUTE_32",
    "sinnoh": "STARK_MOUNTAIN FULLMOON_ISLAND IRON_ISLAND ETERNA_FOREST FLOAROMA_MEADOW FUEGO_IRONWORKS "
              "VICTORY_ROAD WAYWARD_CAVE TROPHY_GARDEN POKEMON_MANSION MT_CORONET",
    "kanto": "ROUTE_4_POKECENTER ROUTE_10_POKECENTER",
    "hoenn": "SOUTHERN_ISLAND BATTLE_FRONTIER",
}


def center(cell):
    x, y = cell
    return 12 + 8*x, 20 + 8*y


def parse_grid(text):
    rows = [re.findall(r"MAPSEC_(\w+)", row) for row in text.splitlines() if "MAPSEC_" in row]
    if len(rows) != HEIGHT or any(len(row) != WIDTH for row in rows):
        raise ValueError("Expected 28 × 15 region map cells")
    return {(x, y): name for y, row in enumerate(rows) for x, name in enumerate(row) if name != "NONE"}


def read_art(folder, stem):
    """Both affine donors use 64-byte rows and 8bpp tile indices based at 112.
    Their JASC files start at the first *local* bank, even Morti's 256-entry file.
    """
    from PIL import Image
    path = folder / stem
    with Image.open(path.with_suffix(".png")) as sheet:
        tilemap = path.with_suffix(".bin").read_bytes()
        header, version, count, *rows = path.with_suffix(".pal").read_text().splitlines()
        if (header, version, int(count), sheet.mode, len(tilemap)) != ("JASC-PAL", "0100", len(rows), "P", 4096):
            raise ValueError(f"Unexpected {stem} affine source")
        colors = [tuple(map(int, row.split())) for row in rows[:COLORS]]
        canvas = Image.new("P", (240, 144))
        stride = sheet.width // 8
        for y in range(18):
            for x in range(30):
                tile = tilemap[64*y+x]
                left, top = tile % stride * 8, tile // stride * 8
                canvas.paste(sheet.crop((left, top, left+8, top+8)), (8*x, 8*y))
        palette = sheet.getpalette()
        for index in set(canvas.tobytes()):
            if not BASE <= index < BASE + len(colors) or tuple(palette[3*index:3*index+3]) != colors[index-BASE]:
                raise ValueError(f"Unmapped {stem} donor palette index {index}")
    canvas.putpalette([v for c in colors for v in c] + [0]*(768 - 3*len(colors)))
    return canvas.point([max(0, i-BASE) for i in range(256)])


def donor(region):
    johto = region == "johto"
    stem = "map_johto" if johto else "map"
    layout = DATA / ("region_map_layout_johto.h" if johto else "region_map_layout.h")
    sections = DATA / "region_map_sections.json"
    files = [str(layout), str(sections), *(str(ART / (stem + ext)) for ext in (".png", ".pal", ".bin"))]
    with tempfile.TemporaryDirectory(prefix="m5-chart-") as work:
        if johto:
            tree = hns.extract_hns_archive(hns._locate_hns_donor_repo(hns._REPO_ROOT), hns.HNS_COMMIT, Path(work), files)
        else:
            tree = morti.extract_morti_archive(morti._locate_morti_donor_repo(morti._REPO_ROOT), morti.MORTI_COMMIT, Path(work), files)
        grid = parse_grid((tree / layout).read_text())
        known = {s["id"][7:] for rows in json.loads((tree / sections).read_text()).values() for s in rows}
        if set(grid.values()) - known:
            raise ValueError(f"Unknown donor sections: {set(grid.values()) - known}")
        grid = {p: ALIASES.get(n, n) for p, n in grid.items() if n not in OMIT[region]}
        image = read_art(tree / ART, stem)
    return image, grid


def chart_cells(region, grid):
    grid = dict(grid)
    for name, point in EXTRA[region].items():
        if point in grid and not (grid[point].startswith("ROUTE_") or grid[point] == "MT_CORONET"):
            raise ValueError(f"{region} {name} would obscure {grid[point]}")
        grid[point] = name
    cells = defaultdict(list)
    for p, name in sorted(grid.items(), key=lambda item: item[0][::-1]):
        cells[name].append(p)
    # The Route 32 Center is at the southern end. Coronet's main crossing
    # sits below Spear Pillar. Retain the rest of each route for cursor travel.
    for name, anchor in (("ROUTE_32", (12, 10)), ("MT_CORONET", (10, 6))):
        if name in cells:
            cells[name].remove(anchor)
            cells[name].insert(0, anchor)
    return dict(cells)


def dimensions(points):
    """The native scale calculation needs a solid rectangle. Irregular routes
    keep every cursor cell, with their first uninterrupted run as the anchor.
    """
    x, y = points[0]
    width = height = 1
    while (x+width, y) in points:
        width += 1
    while all((u, y+height) in points for u in range(x, x+width)):
        height += 1
    return x, y, width, height


def draw_sites(image, region, cells):
    from PIL import ImageDraw
    draw = ImageDraw.Draw(image)
    if region == "johto":
        # Simplify two contour fragments above the frame to make room for islands.
        draw.rectangle((64, 0, 79, 7), fill=11)
        draw.rectangle((80, 0, 87, 7), fill=13)
        # Reclaim the Safari spur west of Cianwood. Sample the neighboring
        # elevation bands, leaving the donor's coastal outline untouched.
        for y in range(88, 112):
            for x in range(16, 40):
                c = image.getpixel((x, y))
                if c not in (1, 2, 11, 12, 13, 14):
                    image.putpixel((x, y), 12 if x < 32 else 13)
        draw.polygon(((20, 98), (26, 90), (33, 89), (28, 98)), fill=11)
        draw.polygon(((37, 106), (39, 104), (39, 111), (34, 111)), fill=20)
        # Reuse the donor waterway for the short crossing to the islands.
        image.paste(image.crop((48, 96, 56, 104)), (56, 104))
    elif region == "sinnoh":
        # The western speck straddles the boundary of Fullmoon's cell.
        # Erase only the eastern island. The pinned map has no Seabreak tiles.
        draw.rectangle((28, 33, 45, 43), fill=8)
        draw.rounded_rectangle((24, 32, 31, 39), radius=3, fill=15)
        draw.rounded_rectangle((25, 33, 30, 38), radius=2, fill=6)
        draw.rectangle((64, 128, 71, 135), fill=6)
        draw.rectangle((64, 129, 65, 134), fill=3)
    elif region == "kanto":
        # The FRLG Sevii switch never opens in the four-region browser.
        for y in range(116, 132):
            draw.line((172, y, 188, y), fill=image.getpixel((190, y)))
        draw.rectangle((8, 80, 23, 87), fill=17)
        # Keep Rock Tunnel and the Power Plant on the coast.
        draw.polygon(((162, 37), (166, 42), (166, 58), (168, 64), (164, 73), (160, 67)), fill=26)
        draw.polygon(((163, 43), (164, 52), (162, 64), (158, 66), (159, 58)), fill=22)
    # A small inset lozenge distinguishes sights from the large town gems.
    palette = image.getpalette()
    palette[96:108] = [32, 57, 98, 70, 120, 173, 255, 253, 222, 255, 204, 74]
    image.putpalette(palette)
    sites = set(SITES[region].split()) | set(EXTRA[region])
    for name in sorted(sites):
        x, y = center(cells[name][0])
        if name in ("WHIRL_ISLANDS", "HORIZON_WORLD_STADIUM"):
            draw.rounded_rectangle((x-4, y-4, x+3, y+3), radius=3, fill=14)
            draw.rounded_rectangle((x-3, y-3, x+2, y+2), radius=2, fill=11)
        for j, row in enumerate(("......", "..00..", ".0220.", ".0330.", "..00..", "......")):
            for i, pixel in enumerate(row):
                if pixel != ".":
                    image.putpixel((x-3+i, y-3+j), 32+int(pixel))
    return sorted(sites)


def affine_assets(image, stride=32):
    from PIL import Image
    used = sorted(set(image.tobytes()))
    if len(used) > COLORS:
        raise ValueError("Regional Town Map exceeds its 48 reserved BG colors")
    palette = image.getpalette()
    colors = [tuple(palette[3*i:3*i+3]) for i in used]
    table = bytes.maketrans(bytes(used), bytes(range(BASE, BASE + len(used))))
    tiles = {image.crop((232, 136, 240, 144)).tobytes(): 0}
    tilemap = bytearray(stride**2)
    for y in range(image.height // 8):
        for x in range(image.width // 8):
            tile = image.crop((x*8, y*8, x*8+8, y*8+8)).tobytes()
            index = tiles.setdefault(tile, len(tiles))
            if index >= 256:
                raise ValueError("Regional Town Map exceeds 256 unique affine tiles")
            tilemap[y*stride+x] = index
    sheet = Image.frombytes("P", (8, len(tiles)*8), b"".join(tiles).translate(table))
    palette = [0]*(3*BASE) + [v for color in colors for v in color]
    sheet.putpalette(palette + [0]*(768-len(palette)))
    return sheet, bytes(tilemap), colors


def write_art(tree, region, image, cells):
    markers = draw_sites(image, region, cells)
    local = region in OMIT
    sheet, tilemap, colors = affine_assets(image, 32 if local else 64)
    stem = "map" if region == "hoenn" else "map_" + region
    folder = tree / ART
    sheet.save(folder / (stem + ".png"), optimize=False)
    (folder / (stem + ".bin")).write_bytes(tilemap)
    # The Pokédex is a text background with halfword screen entries.
    dex = pack(f"<{len(tilemap)}H", *tilemap)
    if local:
        (folder / (stem + "_dex.bin")).write_bytes(dex)
    padded = colors + [(0, 0, 0)] * (COLORS - len(colors))
    (folder / (stem + ".pal")).write_text("JASC-PAL\n0100\n48\n" + "".join("%d %d %d\n" % c for c in padded))
    native = b"".join(pack("<H", r >> 3 | (g >> 3) << 5 | (b >> 3) << 10) for r, g, b in padded)
    return dict(tiles=sheet.height // 8, palette_colors=len(colors), palette_base=BASE,
                map_size=[32 if local else 64]*2, markers=markers,
                pixels_sha256=sha256(sheet.tobytes()).hexdigest(), tilemap_sha256=sha256(tilemap).hexdigest(),
                dex_tilemap_sha256=sha256(dex).hexdigest(), palette_sha256=sha256(native).hexdigest())


def add_sections(tree, sections):
    """Split two multi-floor landmarks out of their former route/city labels."""
    from .world_championship_m5 import replace_once
    new = (
        ("GREAT_MARSH_GATE", "GREAT MARSH GATE", "PASTORIA_CITY_OBSERVATORY_GATE", 2, "PASTORIA_CITY"),
        ("LOST_TOWER", "LOST TOWER", "ROUTE_209_LOST_TOWER", 5, "ROUTE_209"),
    )
    for key, name, stem, floors, old in new:
        section = "MAPSEC_SINNOH_" + key
        sections.append(dict(id=section, region="REGION_SINNOH", name=name))
        for floor in range(1, floors+1):
            path = tree / "data/maps" / f"Sinnoh_{stem}_{floor}F/map.json"
            data = json.loads(path.read_text())
            if data["region_map_section"] != "MAPSEC_SINNOH_" + old:
                raise ValueError(f"{path}: unexpected parent section")
            data["region_map_section"] = section
            write_json(path, data)
    anchor = "    case MAPSEC_SINNOH_SNOWPOINT_TEMPLE:"
    replace_once(tree / "include/regions.h", anchor,
                 "".join(f"    case MAPSEC_SINNOH_{key}:\n" for key, *_ in new) + anchor)
    # Append after Lost Tower to preserve all released met locations. The
    # off-chart Sinjoh rooms share the cursor cell of their Alph access point.
    sinjoh = ("MAPSEC_JOHTO_SINJOH_RUINS", "MAPSEC_JOHTO_MYSTRI_STAGE")
    for key in sinjoh:
        sections.append(dict(id=key, region="REGION_JOHTO", name=key.removeprefix("MAPSEC_JOHTO_").replace("_", " ")))
    anchor = "    case MAPSEC_JOHTO_RUINS_OF_ALPH: return REGION_JOHTO;"
    replace_once(tree / "include/regions.h", anchor, "".join(f"    case {key}:\n" for key in sinjoh) + anchor)
    source = tree / "src/region_map.c"
    anchor = "    if (mapSecId == MAPSEC_JOHTO_RUINS_OF_ALPH) return REGION_MAP_JOHTO;"
    replace_once(source, anchor, anchor + "".join(f"\n    if (mapSecId == {key}) return REGION_MAP_JOHTO;" for key in sinjoh))
    anchor = "static const mapsec_u16_t sM5ParentSections[][2] =\n{"
    replace_once(source, anchor, anchor + "".join(f"\n    {{{key}, MAPSEC_JOHTO_RUINS_OF_ALPH}}," for key in sinjoh))
    for route in (4, 10):
        for floor in (1, 2):
            path = tree / "data/maps" / f"Route{route}_PokemonCenter_{floor}F_Frlg/map.json"
            data = json.loads(path.read_text())
            if data["region_map_section"] != f"MAPSEC_ROUTE_{route}":
                raise ValueError(f"{path}: unexpected Kanto Center section")
            data["region_map_section"] = f"MAPSEC_ROUTE_{route}_POKECENTER"
            write_json(path, data)
    # Reserve the released NONE value between the old and new named sections.
    template = tree / DATA / "region_map_sections.constants.json.txt"
    replace_once(template, '## for map_section in map_sections\n',
                 '## for map_section in map_sections\n{% if map_section.id == "MAPSEC_SINNOH_GREAT_MARSH_GATE" %}\n'
                 '    MAPSEC_NONE,\n{% endif %}\n')
    replace_once(template, "{% if length(map_sections) == 253 %}\n    MAPSEC_NONE = 0x100,\n"
                 "{% else %}\n    MAPSEC_NONE,\n{% endif %}\n", "")


def section_ids(sections):
    ids = {}
    index = 0
    for row in sections:
        if row["id"] == "MAPSEC_JOHTO_NEW_BARK_TOWN":
            index = 0x100
        if row["id"] == "MAPSEC_SINNOH_GREAT_MARSH_GATE":
            ids["MAPSEC_NONE"] = index
            index += 1
        ids[row["id"]] = index
        index += 1
    return ids


def write_layout(path, cells, names):
    grid = {p: names[key] for key, points in cells.items() for p in points}
    if any(not (0 <= x < WIDTH and 0 <= y < HEIGHT) for x, y in grid):
        raise ValueError(f"Outside the {path.name} cursor grid")
    declaration = path.read_text().splitlines()[0]
    path.write_text(declaration + "\n" + "".join(
        "    {" + ", ".join(grid.get((x, y), "MAPSEC_NONE") for x in range(WIDTH)) + "},\n"
        for y in range(HEIGHT)) + "};\n")


def install(tree):
    """Run after all M9 sections, with one final layout per chart for all consumers."""
    path = tree / DATA / "region_map_sections.json"
    data = json.loads(path.read_text())
    sections = data["map_sections"]
    add_sections(tree, sections)
    by_id = {row["id"]: row for row in sections}
    ids = section_ids(sections)
    if len(by_id) != len(sections) or ids["MAPSEC_NONE"] != 440:
        raise ValueError("M5 chart would change a released section ID")
    source = (tree / "src/region_map.c").read_text()
    parents = dict(re.findall(r"\{(MAPSEC_\w+), (MAPSEC_\w+)\}", source))
    flags = (tree / "include/constants/flags.h").read_text()
    flag_ids = {name: int(value, 0) for name, value in
                re.findall(r"^#define (FLAG_\w+)\s+(0x[0-9A-Fa-f]+|[0-9]+)\b", flags, re.M)}
    report, native = {}, {}
    for region, file in LAYOUTS.items():
        layout = tree / DATA / file
        if region in OMIT:
            image, grid = donor(region)
            prefix = "MAPSEC_" + region.upper() + "_"
        else:
            image = read_art(tree / ART, "map" if region == "hoenn" else "map_kanto")
            grid = parse_grid(layout.read_text())
            prefix = "MAPSEC_"
        cells = chart_cells(region, grid)
        names = {key: prefix + key for key in cells}
        # Shared border, two different projections. Keep the primary region's
        # coordinates for field and Dex lookups and only alias the cursor cell.
        if region == "johto":
            names["ROUTE_28"] = "MAPSEC_KANTO_ROUTE_28"
        if region == "sinnoh":
            # Keep the south cell first for field projection and its icon.
            north = (21, 6)
            if cells["POKEMON_LEAGUE"] != [(21, 7)] or any(north in v for v in cells.values()):
                raise ValueError("League north would cover another cursor cell")
            cells["POKEMON_LEAGUE"].append(north)
        write_layout(layout, cells, names)
        row = write_art(tree, region, image, cells)
        row.update(cells=cells, points={k: v[0] for k, v in cells.items()},
                   section_indices={k: ids[n] for k, n in names.items()}, dimensions={})
        for key, section in names.items():
            entry = by_id[section]
            # Keep native scaling on irregular stretches of Hoenn and Kanto.
            # When a landmark has taken the former route origin, re-anchor
            # that route to its first remaining contiguous run.
            shared = (region, key) in (("johto", "ROUTE_28"), ("kanto", "JOHTO_MT_SILVER"))
            origin = (entry.get("x"), entry.get("y"))
            if not shared and (region in OMIT or key in EXTRA[region] or origin not in cells[key]):
                x, y, w, h = dimensions(cells[key])
                entry.update(x=x, y=y, width=w, height=h)
            row["dimensions"][key] = list(dimensions(cells[key])) if shared else [
                entry["x"], entry["y"], entry.get("width", 1), entry.get("height", 1)]
        if region not in OMIT:
            native[region] = row
            continue
        direct = set(names.values())
        row["parents"] = {}
        for child, entry in by_id.items():
            if not child.startswith(prefix) or child in direct:
                continue
            parent = parents.get(child)
            if parent not in direct:
                raise ValueError(f"No {region} cursor cell for {child} (parent {parent})")
            x, y = by_id[parent]["x"], by_id[parent]["y"]
            entry.update(x=x, y=y, width=1, height=1)
            row["parents"][child] = dict(parent=parent, grid=[x, y], index=ids[child])
        fly = (tree / f"include/horizon_{region}_fly.h").read_text()
        row["fly_points"] = {section.removeprefix(prefix): dict(flag=flag_ids[flag], map=map_id)
                             for section, flag, map_id in re.findall(
                                 r"X\((MAPSEC_\w+), (FLAG_\w+), (MAP_\w+),", fly)}
        report[region] = row
    by_id["MAPSEC_HORIZON_HALL_OF_CHAMPIONS"].update(x=26, y=13, width=1, height=1)
    groups = json.loads((tree / "data/maps/map_groups.json").read_text())
    for region, row in report.items():
        row["bindings"] = {}
        for group in groups["group_order"]:
            for name in groups[group]:
                if name.startswith(region.title() + "_"):
                    header = json.loads((tree / "data/maps" / name / "map.json").read_text())
                    section = header["region_map_section"]
                    if not section.startswith("MAPSEC_" + region.upper() + "_"):
                        raise ValueError(f"{name} belongs to {section}")
                    row["bindings"][header["id"]] = section
    write_json(path, data)
    return report, native

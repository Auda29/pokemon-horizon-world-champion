"""M5.7 visual continuity across retained and converted maps."""

from functools import cache
from io import BytesIO
from struct import iter_unpack, pack

from .johto_polish_m5 import Bank, words, write_words
from .native_assembly import NativeLayout, replace_metatile_id
from .pilot import write_json
from .scenery_m5 import Scene, label
from .sinnoh_polish_m5 import (
    AMBER, COLLISION, CREAM, INK, MASK, STEEL, Artwork, PrimaryOverflow,
    SecondaryArt, StagedMap, read,
)

ROWAN_LAB = "Sinnoh_SandgemTown_RowansLab"
ROWAN_RESIDENT = "HorizonM3_Rowan"
ROWAN_DEBRIEF = "HorizonSinnoh_RowanDebrief"

ROUTE28_SECTION = "MAPSEC_KANTO_ROUTE_28"
ROUTE28_CELL = (1, 8)  # West of Route 22 at the foot of the Indigo approach.
ARRIVAL_BANNERS = (
    "Sinnoh_SENDOFF_SPRING",
    "Sinnoh_FLOAROMA_MEADOW",
    "Johto_UnionCave_1F",
    "Johto_IcePath_1F",
)
LAKE_LABELS = {
    "MAPSEC_SINNOH_LAKE_VERITY_LOW_WATER": "LAKE VERITY LOW",
    "MAPSEC_SINNOH_LAKE_ACUITY_LOW_WATER": "LAKE ACUITY LOW",
}


def map_path(tree, name):
    return tree / "data/maps" / name / "map.json"


def install_rowan(tree):
    path = map_path(tree, ROWAN_LAB)
    lab = read(path)
    resident, debrief = lab["object_events"]
    if resident["script"] != ROWAN_RESIDENT or debrief["script"] != ROWAN_DEBRIEF:
        raise ValueError("Sandgem Lab's Rowan templates changed")
    lab["object_events"] = [resident]
    write_json(path, lab)

    path = tree / "data/scripts/horizon_m3.inc"
    body = path.read_text()
    anchor = f"{ROWAN_RESIDENT}::\n\tlock\n\tfaceplayer\n"
    if body.count(anchor) != 1:
        raise ValueError("Missing resident Rowan interaction")
    # Dispatch before the optional World Champion greeting. The existing
    # greeting and prologue still run whenever StoryReady returns 0 or 2.
    body = body.replace(anchor, anchor + (
        "\t.ifdef HorizonM5Enabled\n"
        "\tsetvar VAR_0x8004, 199\n"
        "\tspecialvar VAR_RESULT, HorizonSinnoh_StoryReady\n"
        f"\tgoto_if_eq VAR_RESULT, 1, {ROWAN_DEBRIEF}\n"
        "\t.endif\n"
    ))
    path.write_text(body)

    path = tree / "data/scripts/horizon_sinnoh_campaign.inc"
    body = path.read_text()
    start = body.index(f"{ROWAN_DEBRIEF}::\n")
    end = body.index("\tend\n", start)
    interaction = body[start:end]
    if interaction.count("\tremoveobject VAR_LAST_TALKED\n") != 1:
        raise ValueError("Missing Rowan debrief actor removal")
    path.write_text(body[:start] + interaction.replace("\tremoveobject VAR_LAST_TALKED\n", "") + body[end:])


def install_popup_metadata(tree):
    route_path = map_path(tree, "Kanto_Route28_Link")
    route = read(route_path)
    route.update(region_map_section=ROUTE28_SECTION, map_type="MAP_TYPE_ROUTE", show_map_name=True,
                 allow_cycling=True, allow_escaping=False)
    write_json(route_path, route)
    for name in ARRIVAL_BANNERS:
        path = map_path(tree, name)
        data = read(path)
        data["show_map_name"] = True
        write_json(path, data)

    path = tree / "src/data/region_map/region_map_sections.json"
    data = read(path)
    sections = {section["id"]: section for section in data["map_sections"]}
    for section, label in LAKE_LABELS.items():
        sections[section]["name"] = label
    # Append to preserve all section IDs used by existing saves.
    x, y = ROUTE28_CELL
    data["map_sections"].append(dict(id=ROUTE28_SECTION, name="ROUTE 28", region="REGION_KANTO",
                                     x=x, y=y, width=1, height=1))
    write_json(path, data)

    # Town Map browsing and native Local Fly share this Kanto cursor layout.
    path = path.with_name("region_map_layout_kanto.h")
    lines = path.read_text().splitlines(keepends=True)
    row = y + 1  # The first line is the array declaration.
    cells = lines[row].strip().removeprefix("{").removesuffix("},").split(", ")
    if cells[x:x + 2] != ["MAPSEC_NONE", "MAPSEC_ROUTE_22"]:
        raise ValueError(f"Unexpected Kanto chart cells beside Route 22 at {ROUTE28_CELL}")
    cells[x] = ROUTE28_SECTION
    lines[row] = "    {" + ", ".join(cells) + "},\n"
    path.write_text("".join(lines))


def cable_club_cell(point, word):
    """Fit native Center 2F pieces to the retained service floor coordinates."""
    x, y = point
    if not (1 <= x <= 15 and 3 <= y <= 13):
        return 0x201
    if not word & COLLISION:
        return 0x202
    if y == 7 and x in (4, 8, 12):
        return 0x2E0  # Cable Club service counter
    if y == 5 and 2 <= x <= 13:
        return {3: 0x23F, 4: 0x25C, 7: 0x23F, 8: 0x25C,
                11: 0x23F, 12: 0x25C}.get(x, 0x20B)
    return {0x208: 0x20A, 0x209: 0x211, 0x20A: 0x212, 0x20B: 0x212,
            0x20E: 0x212}.get(word & MASK, 0x213)


def cable_club_stair(art, floor, left, top):
    """A two-tile stair with a continuous red handrail and an open foot."""
    stair = art.image.new("RGBA", (32, 32))
    for x, y in ((0, 0), (16, 0), (0, 16), (16, 16)):
        stair.paste(floor, (x, y))
    draw = art.draw(stair)
    draw.rectangle((0, 0, 27, 24), fill="#55566f", outline=INK)
    for y in range(2, 24, 4):
        draw.line((2, y, 25, y), fill="#bbc1cb")
        draw.line((2, y + 1, 25, y + 1), fill="#838998")
    for x in (0, 25):
        draw.rectangle((x, 0, x + 2, 24), fill="#343347")
        draw.line((x + 1, 0, x + 1, 22), fill="#d46857")
    draw.line((1, 24, 26, 24), fill="#e1c192")
    return {(left + x, top + y): stair.crop((16 * x, 16 * y, 16 * (x + 1), 16 * (y + 1)))
            for y in range(2) for x in range(2)}


def install_cable_clubs(tree, layouts):
    from .johto_hns_m5 import RETAINED_EMERALD_2F_MAPS, horizon_map_dir_name

    source = layouts["LAYOUT_POKEMON_CENTER_2F"]
    native = NativeLayout.read(tree, source["id"])
    primary, secondary = Bank(native.primary.source), Bank(native.secondary.source)
    editor = SecondaryArt(secondary, [primary])
    art = Artwork()
    stairs = cable_club_stair(art, art.render(primary, secondary, 0x202), 14, 9)
    report = {}
    for name in sorted(RETAINED_EMERALD_2F_MAPS):
        events = read(map_path(tree, horizon_map_dir_name(name)))
        entry = layouts[events["layout"]]
        old = NativeLayout.read(tree, entry["id"])
        width = entry["width"]
        stair, = events["warp_events"]
        if (stair["x"], stair["y"]) != (14, 10):
            raise ValueError(f"{name}: retained Center stair moved")

        def port(word, picture, point=None):
            art_bank = primary if picture < 512 else secondary
            attr_bank = old.primary if word & MASK < 512 else old.secondary
            # Keep all old gameplay attribute bits and use the native layer
            # arrangement so avatars still draw behind the service fixtures.
            attr_words = old_attributes[attr_bank.source]
            attr = attr_words[word & 511] & 0xFFF | art_bank.attributes[picture & 511] & 0xF000
            if point in stairs:
                return replace_metatile_id(word, editor.picture(stairs[point], attr))
            refs = art_bank.cells[picture & 511]
            return replace_metatile_id(word, editor.metatile(refs, attr))

        old_attributes = {bank.source: words(bank.source.with_name("metatile_attributes.bin"))
                          for bank in (old.primary, old.secondary)}
        blocks = []
        for i, word in enumerate(old.blocks):
            point = i % width, i // width
            blocks.append(port(word, cable_club_cell(point, word), point))
        write_words(tree / entry["blockdata_filepath"], blocks)
        border = tree / entry["border_filepath"]
        write_words(border, [port(word, 0x201) for word in words(border)])
        for role in ("primary_tileset", "secondary_tileset"):
            entry[role] = source[role]
        report[events["id"]] = dict(stair=[14, 10], metatiles=len(set(blocks)))
    editor.save()
    return report


LEAGUE_LIFTS = tuple("POKEMON_LEAGUE_ELEVATOR_TO_" + name + "_ROOM" for name in
                     ("AARON", "BERTHA", "FLINT", "LUCIAN", "CHAMPION"))
LEAGUE_HALL = "POKEMON_LEAGUE_HALLWAY_TO_HALL_OF_FAME"
HARBOR = "CANALAVE_HARBOR"
LEAGUE_PALETTE = (
    (0, 0, 0), (34, 42, 59), (51, 65, 87), (65, 85, 109), (78, 105, 127),
    (95, 128, 147), (117, 153, 165), (156, 189, 193), (199, 222, 216),
    (233, 239, 222), (154, 114, 68), (207, 165, 92), (250, 225, 156),
    (47, 114, 118), (77, 161, 152), (165, 228, 199),
)


@cache
def league_surface(art, kind, edges=0):
    from .m55e_convergence_m5 import EAST, NORTH, SOUTH, WEST

    (_, shadow, deep, wall, steel, plate, edge, silver, pale, light,
     brass, gold, lit, _, teal, mint) = LEAGUE_PALETTE
    image = art.image.new("RGBA", (16, 16), plate if kind == "deck" else wall)
    draw = art.draw(image)
    if kind == "frame":
        draw.rectangle((0, 0, 15, 15), fill=deep)
        draw.line((0, 3, 15, 3), fill=steel)
        draw.line((0, 11, 15, 11), fill=shadow, width=2)
        draw.line((0, 13, 15, 13), fill=edge)
        if edges & (EAST | WEST):
            x = 1 if edges & EAST else 13
            draw.rectangle((x, 0, x + 2, 15), fill=steel)
            draw.line((x, 0, x, 15), fill=silver)
    elif kind == "indicator":
        image = league_surface(art, "frame").copy()
        draw = art.draw(image)
        draw.rounded_rectangle((2, 2, 13, 12), radius=2, fill=shadow, outline=silver)
        draw.polygon(((4, 8), (7, 4), (8, 4), (11, 8)), fill=mint)
        draw.line((6, 10, 9, 10), fill=teal)
    elif kind == "threshold":
        for y in range(0, 16, 4):
            draw.line((0, y, 15, y), fill=shadow)
            draw.line((0, y + 1, 15, y + 1), fill=gold if y in (4, 8) else edge)
        draw.line((0, 0, 0, 15), fill=brass)
        draw.line((15, 0, 15, 15), fill=brass)
    elif kind == "hall":
        draw.rectangle((1, 1, 14, 14), fill=pale)
        draw.line((1, 1, 14, 1), fill=light)
        draw.line((0, 15, 15, 15), fill=silver)
        if edges:
            draw.rectangle((5, 0, 10, 15), fill=steel)
            draw.line((6, 0, 6, 15), fill=gold)
            draw.line((9, 0, 9, 15), fill=lit)
    else:
        draw.line((0, 15, 15, 15), fill=steel)
        draw.line((0, 0, 15, 0), fill=edge)
        for side, rail, rim in (
            (WEST, (1, 0, 1, 15), (3, 0, 3, 15)),
            (EAST, (14, 0, 14, 15), (12, 0, 12, 15)),
            (NORTH, (0, 1, 15, 1), (0, 3, 15, 3)),
            (SOUTH, (0, 14, 15, 14), (0, 12, 15, 12)),
        ):
            if edges & side:
                draw.line(rail, fill=shadow, width=2)
                draw.line(rim, fill=silver)
        draw.point((8, 2), fill=pale)
    return image


def dress_league(scene, hall):
    from .m55e_convergence_m5 import edge_mask

    m, art = scene.map, scene.art
    if LEAGUE_PALETTE not in m.art.generated_palettes.values():
        m.art.add_palette(LEAGUE_PALETTE)
    landings = set(m.warps)
    indicators = {(x, y - 1) for x, y in landings if y == min(p[1] for p in landings)}
    floor = {(i % m.width, i // m.width) for i, block in enumerate(scene.before) if not block & COLLISION}
    x_min, x_max = min(x for x, _ in floor), max(x for x, _ in floor)
    y_min, y_max = min(y for _, y in floor), max(y for _, y in floor)
    for y in range(y_min - 1, y_max + 2):
        for x in range(x_min - 1, x_max + 2):
            point = x, y
            closed_edges = edge_mask(point, lambda p: p not in floor)
            if point in landings:
                picture = league_surface(art, "threshold")
            elif point in indicators:
                picture = league_surface(art, "indicator")
            elif point in floor:
                picture = (league_surface(art, "hall", int(x == (x_min + x_max) // 2)) if hall
                           else league_surface(art, "deck", closed_edges))
            else:
                exposed = edge_mask(point, floor.__contains__)
                if not exposed:
                    continue
                picture = league_surface(art, "frame", exposed)
            scene.stamp(x, y, picture, skip_events=False)


def dress_harbor(scene):
    from .sinnoh_landmarks_m5 import bridge_threshold

    # A three-board gangway runs through the old north entrance and onto
    # the quay. The warp uses the same planks and two outside mooring posts.
    for y in (4, 5):
        for x in (10, 11, 12):
            picture = bridge_threshold(scene.art, False, -1, x == 10, x == 12)
            scene.stamp(x, y, picture, skip_events=False)


def dress_distortion(scene):
    from .sinnoh_landmarks_m5 import (
        DISTORTION_COLORS, dimensional_stone, floating_stage, redraw,
    )

    m, art = scene.map, scene.art
    if DISTORTION_COLORS not in m.art.generated_palettes.values():
        m.art.add_palette(DISTORTION_COLORS)
    floating_stage(scene)

    _, void, dark, shadow, _, stone, facet, light, lilac, _, teal, glow, cyan, white, _, violet = DISTORTION_COLORS

    def node(outer, inner):
        im = dimensional_stone(art, 0, 0).copy()
        draw = art.draw(im)
        draw.ellipse((1, 2, 14, 14), fill=shadow, outline=outer)
        draw.ellipse((3, 4, 12, 12), fill=void, outline=inner)
        draw.polygon(((7, 5), (10, 8), (7, 11), (4, 8)), fill=outer)
        draw.point((7, 7), fill=white)
        return im

    # These IDs are in the live C puzzle table. Redraw their art in place
    # so both the ROM layout and writes by the Strength puzzle agree.
    for number, picture in (
        (0x201, dimensional_stone(art, 0, 1, face=True)),
        (0x202, node(lilac, violet)),
        (0x203, node(glow, teal)),
        (0x206, node(cyan, teal)),
    ):
        redraw(m, art, number, picture)
    bridge = art.image.new("RGBA", (16, 16), dark)
    draw = art.draw(bridge)
    for x in (2, 12):
        draw.line((x, 0, x, 15), fill=cyan)
    for y in (1, 6, 11):
        draw.rectangle((4, y, 11, y + 3), fill=stone, outline=facet)
        draw.point((5, y + 1), fill=light)
    redraw(m, art, 0x204, bridge)
    # A different ring marks the paired gravity waterfall entry and exit.
    for (x, y), warp in m.warps.items():
        if warp["dest_map"] == m.id:
            scene.stamp(x, y, node(lilac, violet), skip_events=False)
        elif m.block((x, y)) & MASK != 0x206:
            scene.stamp(x, y, node(cyan, teal), skip_events=False)


def install_sinnoh_scenery(tree, layouts):
    from .sinnoh_campaign import DW

    banks = {}
    maps = {}
    users = {}
    for header in (*DW, *LEAGUE_LIFTS, LEAGUE_HALL, HARBOR):
        events = read(map_path(tree, "Sinnoh_" + header))
        entry = layouts[events["layout"]]
        native = NativeLayout.read(tree, entry["id"])
        for bank in (native.primary, native.secondary):
            if bank.source not in banks:
                banks[bank.source] = Bank(bank.source)
        primary, secondary = banks[native.primary.source], banks[native.secondary.source]
        users.setdefault(secondary, set()).add(primary)
        maps[header] = entry, events, primary, secondary
    overflow = PrimaryOverflow(dict.fromkeys(m[2] for m in maps.values()), banks.values())
    editors = {bank: SecondaryArt(bank, sorted(primaries, key=lambda source: source.source), overflow)
               for bank, primaries in users.items()}
    art = Artwork()
    report = {}
    for header, (entry, events, primary, secondary) in maps.items():
        m = StagedMap(tree, entry, events, dict(header=header, theme="Interior", outside=False),
                      primary, editors[secondary])
        scene = Scene(m, art)
        if header in DW:
            dress_distortion(scene)
        elif header == HARBOR:
            dress_harbor(scene)
        else:
            dress_league(scene, header == LEAGUE_HALL)
        if any((before ^ after) & ~MASK for before, after in zip(scene.before, m.blocks, strict=True)):
            raise ValueError(f"{header}: visual pass altered collision or elevation")
        write_words(m.path, m.blocks)
        report[m.id] = dict(changed_cells=sum(a != b for a, b in zip(scene.before, m.blocks)))
    for editor in editors.values():
        editor.save()
    for primary in overflow.banks:
        primary.save()
    return report


ROUTE_CUES = (
    ("Johto_VictoryRoad_Gatehouse", (18, 6), (18, 6), ((20, 9), (21, 9)),
     "22 / 23", ("Left lane: ROUTE 22.", "Right lane: ROUTE 23.")),
    ("Johto_IndigoPlateau", (9, 14), (6, 14), ((10, 19), (11, 19), (12, 19)),
     "23 / VR", ("Left lane: ROUTE 23.", "Right lanes: VICTORY ROAD 3F.")),
)


def lane_arrow(art, base, color, shift=0):
    image = base.copy()
    draw = art.draw(image)
    draw.polygon(((2 + shift, 8), (5 + shift, 8), (5 + shift, 2), (10 + shift, 2),
                  (10 + shift, 8), (13 + shift, 8), (8 + shift, 14), (7 + shift, 14)),
                 fill=color, outline=INK)
    draw.line((6 + shift, 4, 9 + shift, 4), fill=CREAM)
    return image


def read_hns_sheet(data):
    """Read HnS's 8-bit PNG container while retaining its 4-bit tile indices."""
    from PIL import Image

    with Image.open(BytesIO(data)) as image:
        width, height = image.size
        if image.mode != "P" or width % 8 or height % 8 or image.getextrema()[1] > 15:
            raise ValueError("Expected tile-aligned HnS graphics with 4-bit indices")
        return tuple(image.crop((x, y, x + 8, y + 8)).tobytes()
                     for y in range(0, height, 8) for x in range(0, width, 8))


def install_route_cues(tree, layouts):
    from .johto_polish_m5 import palette_match
    from .native_assembly import FRLG_PRIMARY_PALETTES, FRLG_PRIMARY_TILES
    from .tilesets import BLANK_PALETTE, BLANK_TILE

    art = Artwork()
    report = {}
    for name, sign, placard, lanes, legend, directions in ROUTE_CUES:
        path = map_path(tree, name)
        events = read(path)
        entry = layouts[events["layout"]]
        native = NativeLayout.read(tree, entry["id"], read_sheet=read_hns_sheet)
        if not native.frlg:
            raise ValueError(f"{name}: expected staged HnS assets")
        graphics = native.secondary.source
        attrs = graphics.with_name("metatile_attributes.bin")
        metatiles = graphics.with_name("metatiles.bin")
        primary_attrs = native.primary.source.with_name(attrs.name)
        attributes = [value for value, in iter_unpack("<I", attrs.read_bytes())]
        primary_attributes = tuple(value for value, in iter_unpack("<I", primary_attrs.read_bytes()))
        cells = list(iter_unpack("<8H", metatiles.read_bytes()))
        count = FRLG_PRIMARY_TILES
        tiles = list(native.secondary.pixels) + [BLANK_TILE] * (1024 - count - len(native.secondary.pixels))
        used = {ref.tile for bank in (native.primary, native.secondary)
                for cell in bank.metatiles for ref in cell.tiles}
        free = iter(i for i in range(len(tiles)) if i + count not in used)
        existing = {tile: i for i, tile in enumerate(tiles) if i + count in used and tile != BLANK_TILE}
        palettes = {i: palette for bank, slots in (
            (native.primary, range(FRLG_PRIMARY_PALETTES)), (native.secondary, range(FRLG_PRIMARY_PALETTES, 13))
        ) for i in slots if (palette := bank.palettes[i]) != BLANK_PALETTE}
        blocks = list(native.blocks)
        # Indigo's bank has a full table but serves only this layout. Its
        # unused metatiles can hold the markings without disturbing the road.
        used_cells = {word & MASK for word in (*blocks, *words(tree / entry["border_filepath"]))}
        bank_users = sum(row["secondary_tileset"] == entry["secondary_tileset"] for row in layouts.values())
        reusable = iter(i for i in range(len(cells))
                        if bank_users == 1 and count + i not in used_cells)

        def paint(point, image):
            x, y = point
            index = y * native.width + x
            old = native.blocks[index] & MASK
            attr = primary_attributes[old] if old < count else attributes[old - count]
            refs = []
            for dy, dx in ((0, 0), (0, 8), (8, 0), (8, 8)):
                pixels = tuple(image.crop((dx, dy, dx + 8, dy + 8)).getdata())
                if not any(pixel[3] for pixel in pixels):
                    refs.append(0)
                    continue
                palette, tile = palette_match(pixels, palettes)
                if tile not in existing:
                    slot = next(free, None)
                    if slot is None:
                        raise ValueError(f"{name}: no spare HnS tile for the route cues")
                    tiles[slot] = tile
                    existing[tile] = slot
                refs.append(palette << 12 | (count + existing[tile]))
            picture = (*refs, 0, 0, 0, 0)
            attribute = (attr & ~(3 << 29)) | (1 << 29)
            slot = len(cells)
            if slot < 1024 - count:
                cells.append(picture)
                attributes.append(attribute)
            else:
                slot = next(reusable, None)
                if slot is None:
                    raise ValueError(f"{name}: HnS route cues exceed the metatile budget")
                cells[slot], attributes[slot] = picture, attribute
            blocks[index] = replace_metatile_id(blocks[index], count + slot)

        # Place a route plaque on the wall before the split.
        x, y = placard
        board = label(art, legend)
        for i in range(3):
            point = x + i, y
            if not native.block_at(*point) & COLLISION:
                raise ValueError(f"{name}: route plaque would cover an opening")
            paint(point, board.crop((16 * i, 0, 16 * (i + 1), 16)))

        script = "HorizonM57_" + name.removeprefix("Johto_") + "_Directions"
        events["bg_events"].append(dict(type="sign", x=sign[0], y=sign[1], elevation=0,
                                        player_facing_dir="BG_EVENT_PLAYER_FACING_ANY", script=script))
        write_json(path, events)
        with path.with_name("scripts.inc").open("a") as out:
            out.write(f'\n{script}::\n\tmsgbox {script}_Text, MSGBOX_SIGN\n\tend\n'
                      f'{script}_Text:\n\t.string "{directions[0]}\\n"\n\t.string "{directions[1]}$"\n')

        with art.image.open(graphics) as original:
            preview = original.getpalette()
        sheet = art.image.new("P", (128, len(tiles) // 2))
        sheet.putpalette(preview)
        for i, tile in enumerate(tiles):
            sheet.paste(art.image.frombytes("P", (8, 8), tile), ((i % 16) * 8, (i // 16) * 8))
        sheet.save(graphics, bits=4)
        write_words(tree / entry["blockdata_filepath"], blocks)
        write_words(metatiles, [ref for cell in cells for ref in cell])
        attrs.write_bytes(pack(f"<{len(attributes)}I", *attributes))
        report[events["id"]] = dict(lanes=lanes, sign=sign)
    return report


def repair_johto_floors(tree, layouts):
    for name, changes in (
        ("Johto_IcePath_1F", [(13, 23, 0x32D9)]),
        ("Johto_Route34_DayCare", [(x, y, tile) for x in range(2, 5)
                                  for y, tile in ((9, 0x3287), (10, 0x0408))]),
    ):
        layout = layouts[read(map_path(tree, name))["layout"]]
        path = tree / layout["blockdata_filepath"]
        blocks = list(words(path))
        for x, y, tile in changes:
            blocks[y * layout["width"] + x] = tile
        write_words(path, blocks)


def convert(tree):
    install_rowan(tree)
    install_popup_metadata(tree)

    path = tree / "include/regions.h"
    text = path.read_text()
    anchor = "    case MAPSEC_JOHTO_MT_SILVER: return REGION_JOHTO;"
    if text.count(anchor) != 1:
        raise ValueError("Missing M5 region lookup")
    path.write_text(text.replace(anchor, f"    case {ROUTE28_SECTION}: return REGION_KANTO;\n" + anchor))

    path = tree / "data/layouts/layouts.json"
    manifest = read(path)
    layouts = {entry["id"]: entry for entry in manifest["layouts"]}
    repair_johto_floors(tree, layouts)
    report = dict(cable_clubs=install_cable_clubs(tree, layouts),
                  sinnoh=install_sinnoh_scenery(tree, layouts),
                  route_cues=install_route_cues(tree, layouts))
    write_json(path, manifest)
    return report

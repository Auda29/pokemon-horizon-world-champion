"""M5 Johto legends, append-only HnS dungeons and save-compatible Wing gates."""

from pathlib import Path
import math
import re
import shutil
import struct
import tempfile

from . import johto_hns_m5 as hns
from .johto_living_m5 import JohtoDialogue, Terrain, grid_tile, neighbors
from .johto_m92_expansion import register_flags, header, map_id
from .kanto_legendaries_m5 import Encounter
from .m3 import object_event
from .pilot import append, write_json
from .sinnoh_polish_m5 import read


class BeastEncounter(Encounter):
    @property
    def species(self):
        return "HO_OH" if self.name == "HoOh" else super().species

    @property
    def script(self):
        return "HorizonM93_" + self.name

    @property
    def object_flag(self):
        return f"FLAG_HORIZON_M93_HIDE_{self.species}"


BEAST_TIER = (28, 5, 50)
ENCOUNTERS = (
    BeastEncounter("Suicune", "Johto_CianwoodCity", (18, 20), "SPECIES(SUICUNE)", 0x1E1, 0x472,
                   "The spray settles.\nSUICUNE steps toward you.",
                   "SUICUNE leaves fresh tracks in the sand.\nTry returning to the overlook.", BEAST_TIER),
    BeastEncounter("Raikou", "Johto_Route42", (51, 20), "SPECIES(RAIKOU)", 0x1E2, 0x2D9,
                   "The hair on your arms rises.\nRAIKOU turns away from the lake.",
                   "RAIKOU disappears behind the ridge.\nTry returning to the alcove.", BEAST_TIER),
    BeastEncounter("Entei", "Johto_Route37", (14, 17), "SPECIES(ENTEI)", 0x1E3, 0x470,
                   "The grass bends in a rush of warm air.\nENTEI watches you from the glade.",
                   "ENTEI bounds into the trees.\nTry returning to the glade.", BEAST_TIER),
)
GUIDE_SCRIPT = "HorizonM93_Eusine"
GUIDE_POSITION = (16, 23)
GUIDE_FLAG = 0xF
AWAKENING = "HORIZON_M4_FLAG_BEASTS"
TRACKS = (
    "EUSINE: Look for SUICUNE on the\nnorth shore of Cianwood.\n"
    "RAIKOU was seen south of the\nmiddle cave on Route 42.\n"
    "ENTEI was seen west of the path\njust south of Ecruteak on Route 37."
)

# Save ABI: M9.2 ends at 0x4E32. Never insert into the released suffix.
MAPS = ("EcruteakCity_SageOffice2", "BellchimeTrail", *(f"TinTower_{i}F" for i in range(1, 10)),
        "TinTower_RoofDay", "WhirlIslands_1F", "WhirlIslands_B1F", "WhirlIslands_B1F_Inner",
        "WhirlIslands_B2F", "WhirlIslands_B3F", "WhirlIslands_Descent", "WhirlIslands_LugiaChamber")
FIRST_MAP = 0x4E33
TOUCHED = ("EcruteakCity", "Route41")
MAP_SECTION_POINTS = {"TIN_TOWER": (10, 1), "BELLCHIME_TRAIL": (11, 1), "WHIRL_ISLANDS": (6, 11)}
WINGS = {"Rainbow": 0x884, "Silver": 0x885}
BOX_GATE = "HORIZON_M4_FLAG_ROCKET_CLIMAX"
BOX_ENCOUNTERS = (
    BeastEncounter("HoOh", "Johto_TinTower_RoofDay", (10, 7), "SPECIES(HO_OH)", 0x479, 0x882,
                   "The bells fall silent.\nHO-OH spreads its rainbow wings.",
                   "HO-OH rises beyond the bells.\nReturn to the roof to meet it again.", (45, 6, 80)),
    BeastEncounter("Lugia", "Johto_WhirlIslands_LugiaChamber", (29, 18), "SPECIES(LUGIA)", 0x863, 0x883,
                   "A deep song stills the waterfall.\nLUGIA opens its silver wings.",
                   "LUGIA sinks into the mist.\nReturn to this chamber to meet again.", (45, 5, 70)),
)
PICKUPS = (("TinTower_4F", (10, 9), "MAX_POTION", 0x886),
           ("TinTower_8F", (9, 4), "FULL_RESTORE", 0x887),
           ("WhirlIslands_B1F", (29, 16), "RARE_CANDY", 0x8E3))
WILD_MAPS = tuple(n for n in MAPS if n.startswith(("TinTower_", "WhirlIslands_")) and n != "TinTower_RoofDay")
WHIRL_ENTRANCES = ((13, 37), (48, 38), (21, 64), (56, 76))
WHIRLPOOLS = ((13, 40), (48, 41), (24, 65), (58, 77))


def install_whirlpool_graphics(tree):
    """An original, generated water spiral; native field-action and sprite plumbing."""
    from .world_championship_m5 import overworld_palette_tags
    constants = tree / "include/constants/event_objects.h"
    tag = overworld_palette_tags(constants.read_text(), ("m93_whirlpool",))["m93_whirlpool"]
    path = "graphics/object_events/pics/m93_whirlpool.4bpp"
    palette = "graphics/object_events/palettes/m93_whirlpool.gbapal"
    raw = bytearray()
    for frame in range(8):
        def pixel(x, y):
            dx, dy = x - 7.5, y - 7.5
            radius = math.hypot(dx, dy)
            phase = (math.atan2(dy, dx) + radius * 1.7 - frame * math.pi / 4) % math.tau
            return 0 if radius > 7.5 else 1 + int(phase / math.tau * 3)

        for ty in (0, 8):
            for tx in (0, 8):
                for y in range(ty, ty + 8):
                    for x in range(tx, tx + 8, 2):
                        raw.append(pixel(x, y) | pixel(x + 1, y) << 4)
    (tree / path).write_bytes(raw)
    colors = ((0,0,0),(32,64,120),(64,128,184),(160,216,240)) + ((0,0,0),)*12
    (tree / palette).write_bytes(struct.pack("<16H",*(r//8 | (g//8)<<5 | (b//8)<<10 for r,g,b in colors)))
    body = constants.read_text().replace("    NUM_OBJ_EVENT_GFX,", "#ifdef HORIZON_M5_WORLD\n    OBJ_EVENT_GFX_HORIZON_M93_WHIRLPOOL,\n#endif\n    NUM_OBJ_EVENT_GFX,",1)
    body = body.replace("#define OBJ_EVENT_PAL_TAG_NONE",f"#ifdef HORIZON_M5_WORLD\n#define OBJ_EVENT_PAL_TAG_HORIZON_M93_WHIRLPOOL {tag:#x}\n#endif\n#define OBJ_EVENT_PAL_TAG_NONE",1)
    constants.write_text(body)
    objects = tree / "src/data/object_events"
    append(objects / "object_event_graphics.h", f'#ifdef HORIZON_M5_WORLD\nconst u32 gObjectEventPic_HorizonM93Whirlpool[] = INCBIN_U32("{path}");\nconst u16 gObjectEventPal_HorizonM93Whirlpool[] = INCBIN_U16("{palette}");\n#endif')
    frames = "".join(f"    overworld_frame(gObjectEventPic_HorizonM93Whirlpool, 2, 2, {i}),\n" for i in range(8))
    append(objects / "object_event_pic_tables.h", "#ifdef HORIZON_M5_WORLD\n"
           "static const struct SpriteFrameImage sPicTable_HorizonM93Whirlpool[] = {\n" + frames + "};\n#endif")
    anim = "".join(f"    ANIMCMD_FRAME({i}, 4),\n" for i in range(8))
    append(objects / "object_event_anims.h", "#ifdef HORIZON_M5_WORLD\n"
           "static const union AnimCmd sAnim_HorizonWhirlpool[] = {\n" + anim + "    ANIMCMD_JUMP(0),\n};\n"
           "static const union AnimCmd *const sAnimTable_HorizonM93Whirlpool[] = { sAnim_HorizonWhirlpool };\n#endif")
    info_path = objects / "object_event_graphics_info.h"
    template = re.search(r"const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_BreakableRock = \{.*?\n};",info_path.read_text(),re.S)[0]
    template = template.replace("BreakableRock","HorizonM93Whirlpool")
    template = template.replace(".paletteTag = OBJ_EVENT_PAL_TAG_NPC_1", ".paletteTag = OBJ_EVENT_PAL_TAG_HORIZON_M93_WHIRLPOOL")
    append(info_path,"#ifdef HORIZON_M5_WORLD\n"+template+"\n#endif")
    path = objects / "object_event_graphics_info_pointers.h"
    anchor = "const struct ObjectEventGraphicsInfo *const gObjectEventGraphicsInfoPointers[NUM_OBJ_EVENT_GFX] = {"
    path.write_text(path.read_text().replace(anchor,"#ifdef HORIZON_M5_WORLD\nextern const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_HorizonM93Whirlpool;\n#endif\n"+anchor+"\n#ifdef HORIZON_M5_WORLD\n    [OBJ_EVENT_GFX_HORIZON_M93_WHIRLPOOL] = &gObjectEventGraphicsInfo_HorizonM93Whirlpool,\n#endif",1))
    path = tree / "src/event_object_movement.c"
    anchor = "#ifdef BUGFIX\n    {NULL,"
    path.write_text(path.read_text().replace(anchor,"#ifdef HORIZON_M5_WORLD\n    {gObjectEventPal_HorizonM93Whirlpool, OBJ_EVENT_PAL_TAG_HORIZON_M93_WHIRLPOOL},\n#endif\n"+anchor,1))


def wing_flag(wing):
    return f"FLAG_HORIZON_M93_{wing.upper()}_WING"


def install_wild(tree):
    path = tree / "src/data/wild_encounters.json"
    data = read(path)
    rows = data["wild_encounter_groups"][0]["encounters"]
    for name in WILD_MAPS:
        tower = name.startswith("TinTower")
        land = ("RATTATA", "GASTLY", "HAUNTER", "MISDREAVUS") if tower else ("SEEL", "KRABBY", "GOLBAT")
        for time in ("Morning", "Day", "Evening", "Night"):
            def mons(count, roster):
                return [dict(min_level=20, max_level=35, species="SPECIES_" + roster[i % len(roster)]) for i in range(count)]
            row = dict(map=map_id(name), base_label=f"gM93{name}_{time}",
                       land_mons=dict(encounter_rate=10, mons=mons(12, land)))
            if not tower:
                row["water_mons"] = dict(encounter_rate=4, mons=mons(5, ("HORSEA", "SEADRA", "TENTACOOL", "TENTACRUEL", "SEEL")))
            rows.append(row)
    write_json(path, data)


def install_chart(tree):
    path = tree / "src/data/region_map/region_map_sections.json"
    sections = read(path)
    sections["map_sections"].extend(dict(id="MAPSEC_JOHTO_" + name, name=name.replace("_", " "), region="REGION_JOHTO",
                                       x=x, y=y, width=1, height=1) for name, (x, y) in MAP_SECTION_POINTS.items())
    write_json(path, sections)
    path = tree / "include/regions.h"
    anchor = "    switch (sectionId)\n    {"
    path.write_text(path.read_text().replace(anchor, anchor + "\n#ifdef HORIZON_M5_WORLD\n" + "\n".join(
        f"    case MAPSEC_JOHTO_{name}: return REGION_JOHTO;" for name in MAP_SECTION_POINTS) + "\n#endif", 1))
    path = tree / "src/region_map.c"
    body = path.read_text()
    anchor = "    if (mapSecId == MAPSEC_JOHTO_MT_SILVER) return REGION_MAP_JOHTO;"
    if body.count(anchor) != 1:
        raise ValueError("Missing Johto chart selector")
    body = body.replace(anchor, anchor + "\n" + "\n".join(
        f"    if (mapSecId == MAPSEC_JOHTO_{name}) return REGION_MAP_JOHTO;" for name in MAP_SECTION_POINTS))
    path.write_text(body)


def install_dungeons(tree, palette_budget):
    donor = hns._locate_hns_donor_repo(hns._REPO_ROOT)
    paths = ["data/layouts", "data/tilesets", "src/data/tilesets", "include/constants/metatile_behaviors.h"]
    paths += ["data/maps/" + name + "_hns" for name in (*MAPS, *TOUCHED)]
    with tempfile.TemporaryDirectory(prefix="horizon-m93-") as work:
        archived = hns.extract_hns_archive(donor, hns.HNS_COMMIT, Path(work), sorted(paths))
        return install_archived(tree, archived, palette_budget)


def install_archived(tree, donor, palette_budget):
    path = tree / "data/maps/map_groups.json"
    groups = read(path)
    if groups["group_order"][0x4E] != "gMapGroup_Johto2" or len(groups["gMapGroup_Johto2"]) != 51:
        raise ValueError("M9.3 must append after all 51 released and M9.2 Johto2 slots")
    install_chart(tree)
    layouts_path = tree / "data/layouts/layouts.json"
    layouts = read(layouts_path)
    donor_layouts = {row["id"]: row for row in read(donor / "data/layouts/layouts.json")["layouts"]}
    sources = {n: read(donor / "data/maps" / (n + "_hns") / "map.json") for n in (*MAPS, *TOUCHED)}
    wanted = {role: {donor_layouts[sources[n]["layout"]][role + "_tileset"] for n in MAPS} for role in ("primary", "secondary")}
    existing = (tree / "src/data/tilesets/headers.h").read_text()
    missing = {role + "_tilesets": {sym for sym in syms if "gTileset_" + hns.hns_symbol_stem(sym) not in existing}
               for role, syms in wanted.items()}
    tilesets = hns.stage_hns_tilesets(tree, donor, missing)
    maps = {n: read(tree / "data/maps" / header(n) / "map.json") for n in TOUCHED}
    for n in MAPS:
        layout = dict(donor_layouts[sources[n]["layout"]])
        directory = "data/layouts/" + header(n)
        (tree / directory).mkdir(parents=True, exist_ok=True)
        for field in ("blockdata", "border"):
            target = directory + "/" + ("map.bin" if field == "blockdata" else "border.bin")
            shutil.copyfile(donor / layout[field + "_filepath"], tree / target)
            layout[field + "_filepath"] = target
        layout.update(id="LAYOUT_" + map_id(n).removeprefix("MAP_"), name=header(n) + "_Layout", layout_version="frlg")
        for role in wanted:
            layout[role + "_tileset"] = "gTileset_" + hns.hns_symbol_stem(layout[role + "_tileset"])
        layouts["layouts"].append(layout)
        section = "BELLCHIME_TRAIL" if n == "BellchimeTrail" else "WHIRL_ISLANDS" if n.startswith("Whirl") else "TIN_TOWER"
        maps[n] = dict(id=map_id(n), name=header(n), layout=layout["id"], region="REGION_JOHTO",
                       region_map_section="MAPSEC_JOHTO_" + section, music="MUS_MT_PYRE" if section != "WHIRL_ISLANDS" else "MUS_SEALED_CHAMBER",
                       requires_flash=False, weather="WEATHER_NONE", map_type="MAP_TYPE_ROUTE" if n in ("BellchimeTrail", "TinTower_RoofDay") else "MAP_TYPE_UNDERGROUND",
                       allow_cycling=False, allow_escaping=n in WILD_MAPS, allow_running=True, show_map_name=True,
                       battle_scene="MAP_BATTLE_SCENE_NORMAL", connections=None, object_events=[], warp_events=[], coord_events=[], bg_events=[])
        groups["gMapGroup_Johto2"].append(header(n))
    write_json(path, groups)
    write_json(layouts_path, layouts)
    path = tree / "tools/mapjson/mapjson.cpp"
    body = path.read_text()
    match = re.search(r'(static const vector<string> kAllowed = \{)(.*?)(\n    \};)', body, re.S)
    if not match:
        raise ValueError("Missing HnS layout allow-list")
    allowed = sorted(set(re.findall(r'"([A-Z0-9_]+)"', match[2])) | {maps[n]["layout"] for n in MAPS})
    path.write_text(body[:match.start(2)] + "\n        " + ",\n        ".join('"' + x + '"' for x in allowed) + body[match.end(2):])
    # Keep donor slot identities, excluding its single out-of-bounds test warp.
    slots, pending = {}, []
    donor_names = {s["id"]: n for n, s in sources.items()}
    for n in (*MAPS, *TOUCHED):
        for i, warp in enumerate(sources[n]["warp_events"]):
            if n == "TinTower_8F" and warp["x"] < 0:
                continue
            target = donor_names.get(warp["dest_map"])
            if n == "EcruteakCity_SageOffice2" and i == 1:
                target = "EcruteakCity"
            if n == "EcruteakCity":
                # The donor's two roof coordinates are dormant test records.
                # The public north building door is its SageOffice1 entrance;
                # use that door directly for the retained barrier interior.
                if i != 3:
                    continue
                target = "EcruteakCity_SageOffice2"
            if not target or (n in TOUCHED and target in TOUCHED):
                if n in MAPS:
                    raise ValueError(f"Unmapped M9.3 doorway {n}:{i}")
                continue
            slots[n, i] = len(maps[n]["warp_events"])
            maps[n]["warp_events"].append(dict(warp))
            pending.append((n, i, target, 3 if n == "EcruteakCity_SageOffice2" and i == 1 else
                            1 if n == "EcruteakCity" else int(warp["dest_warp_id"])))
    for n, i, target, j in pending:
        maps[n]["warp_events"][slots[n, i]].update(dest_map=map_id(target), dest_warp_id=str(slots[target, j]))
    # Append to the shared region/frontier registry, preserving every old row.
    path = tree / "include/horizon_johto_maps.h"
    body = path.read_text()
    anchor = "    HORIZON_M92_JOHTO_MAP_LIST(X)\n"
    if body.count(anchor) != 1:
        raise ValueError("Missing M9.2 registry suffix")
    suffix = " \\\n".join(f"    X({map_id(n)}, {0x01020000 | (FIRST_MAP+i)}u)" for i, n in enumerate(MAPS))
    block = "#ifdef HORIZON_M5_WORLD\n#define HORIZON_M93_JOHTO_MAP_LIST(X) \\\n" + suffix + "\n#else\n#define HORIZON_M93_JOHTO_MAP_LIST(X)\n#endif\n"
    body = body.replace("#define HORIZON_JOHTO_MAP_LIST(X)", block + "#define HORIZON_JOHTO_MAP_LIST(X)", 1)
    path.write_text(body.replace(anchor, "    HORIZON_M92_JOHTO_MAP_LIST(X) \\\n    HORIZON_M93_JOHTO_MAP_LIST(X)\n"))
    for n, room in maps.items():
        directory = tree / "data/maps" / header(n)
        directory.mkdir(parents=True, exist_ok=True)
        write_json(directory / "map.json", room)
        if n in MAPS:
            (directory / "scripts.inc").write_text(header(n) + "_MapScripts::\n\t.byte 0\n")
    terrain = Terrain(tree)
    terrain.rooms.update({r["id"]: r for r in maps.values()})
    # Reopen only the five donor entrances which the released adapter sealed.
    geometry_changes = []
    for n in TOUCHED:
        layout = terrain.layouts[maps[n]["layout"]]
        raw = bytearray((tree / layout["blockdata_filepath"]).read_bytes())
        source = donor_layouts[sources[n]["layout"]]
        original = (donor / source["blockdata_filepath"]).read_bytes()
        for a, i, _, _ in pending:
            if a != n:
                continue
            warp = sources[n]["warp_events"][i]
            for x, y in ((warp["x"], warp["y"]), (warp["x"], warp["y"] - 1)):
                offset = 2 * (y * layout["width"] + x)
                raw[offset:offset+2] = original[offset:offset+2]
                geometry_changes.append(dict(map=maps[n]["id"], position=[x, y], reason="reopen native legendary entrance"))
        (tree / layout["blockdata_filepath"]).write_bytes(raw)
    terrain.grid.cache_clear()
    # Narrow each island landing to its single native Whirlpool approach.
    # Keep Surf room on both sides for D022 after template respawns,
    # plus a dry cave landing so every entrance permits a safe return.
    layout = terrain.layouts[maps["Route41"]["layout"]]
    path = tree / layout["blockdata_filepath"]
    raw = bytearray(path.read_bytes())
    grid = terrain.grid(maps["Route41"]["layout"])
    edits = {p: grid_tile(grid, (14, 37))[0] for p in ((12, 38), (14, 38), (12, 39), (14, 39), (47, 39), (47, 40), (20, 65))}
    edits.update({p: grid_tile(grid, (13, 40))[0] for p in ((13, 39), (48, 40), (48, 41), (48, 42), (23, 65), (24, 65), (57, 77))})
    # Match the beach to each channel. These are dry shore edges and
    # solid rock end caps. Keep the four water corridors at elevation one.
    edits.update({
        (12, 39): 0x0751, (14, 39): 0x0750, (13, 38): 0x311D,
        (47, 40): 0x0751, (48, 39): 0x311D, (47, 41): 0x3116, (49, 41): 0x3114,
        (47, 42): 0x311E, (49, 42): 0x311C,
        (20, 65): 0x0754, (22, 65): 0x3116,
        (56, 77): 0x3116,
    })
    for (x, y), block in edits.items():
        struct.pack_into("<H", raw, 2 * (y * layout["width"] + x), block)
        geometry_changes.append(dict(map=map_id("Route41"), position=[x, y], reason="single Whirlpool approach"))
    path.write_bytes(raw)
    terrain.grid.cache_clear()
    for n, points in {
        "WhirlIslands_B2F": ((60, 16),), "WhirlIslands_B3F": ((9, 16),),
        "WhirlIslands_Descent": ((30, 12), (57, 92)),
        "BellchimeTrail": (), "EcruteakCity_SageOffice2": (),
    }.items():
        layout = terrain.layouts[maps[n]["layout"]]
        path = tree / layout["blockdata_filepath"]
        w = layout["width"]
        blocks = list(terrain.grid(maps[n]["layout"])[2])
        changes = {}
        for x, y in points:
            if blocks[y*w+x] not in (0x304, 0x2B4):
                raise ValueError(f"{n}: ladder moved")
            changes[x, y] = blocks[y*w+x] | 0x400
        if n == "BellchimeTrail":
            # Pair the existing sentry posts with a second pair at the threshold.
            changes.update({(8, 34): 0x06D2, (8, 35): 0x06DA, (8, 39): 0x06DA})
            # Copy the southern lantern-cap metatile (0x2F5) onto Bellchime Trail's
            # exclusive (8, 38) warp tile (0x397) while preserving west-arrow warp 0x63.
            if [i for i, b in enumerate(blocks) if (b & 0x3FF) == 0x397] != [38 * w + 8]:
                raise ValueError("BellchimeTrail: 0x397 is no longer exclusive to (8, 38)")
            tdir = tree / "data/tilesets/secondary/hns_bellchime_trail"
            mt = bytearray((tdir / "metatiles.bin").read_bytes())
            mt[0x117 * 16:0x118 * 16] = mt[0x75 * 16:0x76 * 16]
            (tdir / "metatiles.bin").write_bytes(mt)
            attrs = bytearray((tdir / "metatile_attributes.bin").read_bytes())
            struct.pack_into("<I", attrs, 0x117 * 4, 0x00000063)
            (tdir / "metatile_attributes.bin").write_bytes(attrs)
        if n == "EcruteakCity_SageOffice2":
            for y in range(16):
                for x in (0, 8):
                    if blocks[y*w+x] & 0xC00:
                        changes[x, y] = 0x0400
        for (x, y), block in changes.items():
            blocks[y*w+x] = block
            geometry_changes.append(dict(map=maps[n]["id"], position=[x, y], reason="ladder or gate trim"))
        path.write_bytes(struct.pack(f"<{len(blocks)}H", *blocks))
    terrain.grid.cache_clear()
    dialogue = JohtoDialogue(tree)
    scripts, objects, pickups, entries = [], [], [], {}
    flags = {n: wing_flag(w) for w, n in WINGS.items()}
    flags.update({e.receipt: e.permanent_flag for e in BOX_ENCOUNTERS})
    flags.update({e.hide: e.object_flag for e in BOX_ENCOUNTERS})
    flags.update({n: f"FLAG_HORIZON_M93_ITEM_{n:X}" for _, _, _, n in PICKUPS})
    register_flags(tree, flags, names=flags, milestone="M9.3")

    def add(n, p, gfx, script, flag="0"):
        room = maps[n]
        block, _ = grid_tile(terrain.grid(room["layout"]), p)
        if block & 0xC00 or any((e["x"], e["y"]) == p for e in room["warp_events"] + room["object_events"]):
            raise ValueError(f"Obstructed M9.3 actor {n} {p}")
        obj = dict(object_event(*p, gfx, script), elevation=block >> 12, flag=flag)
        room["object_events"].append(obj)
        entry = dict(map=room["id"], position=p, local_id=len(room["object_events"]), **obj)
        objects.append(entry)
        return entry

    for n, p, item, flag in PICKUPS:
        label = f"HorizonM93_Item_{flag:X}"
        scripts.append(f"{label}::\n\tfinditem ITEM_{item}\n\tend\n")
        pickups.append(dict(add(n, p, "ITEM_BALL", label, flags[flag]), flag_id=flag, item=item))
    install_whirlpool_graphics(tree)
    whirlpools = [add("Route41",p,"HORIZON_M93_WHIRLPOOL","EventScript_Whirlpool") for p in WHIRLPOOLS]
    for enc in BOX_ENCOUNTERS:
        n = enc.header.removeprefix("Johto_")
        entries[enc.name] = dict(add(n, enc.position, enc.graphics, enc.script, enc.object_flag),
                                tier=enc.tier, permanent_flag=enc.receipt, object_flag=enc.hide, species=enc.species)
        scripts.append("\thorizon_legendary " + ", ".join(map(str, (enc.script, "SPECIES_" + enc.species, *enc.tier,
                                                              enc.permanent_flag, enc.object_flag, BOX_GATE))))
        dialogue.text(enc.script + "_Intro", enc.intro)
        dialogue.text(enc.script + "_Withdrawal", enc.withdrawal)
        add_transition(tree / "data/maps" / header(n) / "scripts.inc", header(n), (enc.script + "_OnEntry",))
    sage = add("EcruteakCity_SageOffice2", (6, 8), "GENTLEMAN", "HorizonM93_WingSage")
    dialogue.text("HorizonM93_WingsLocked", "SAGE: The Radio Tower is in danger.\nRestore its voice in Goldenrod first.")
    dialogue.text("HorizonM93_WingsAward", "SAGE: The bells ring once more.\nTake this RAINBOW WING.")
    dialogue.text("HorizonM93_RainbowDirections", "Follow the BELLCHIME TRAIL.\nHO-OH awaits atop TIN TOWER.\nWin the Indigo League, then return for the SILVER WING of the WHIRL ISLANDS.")
    dialogue.text("HorizonM93_SilverAward", "SAGE: Indigo Champion, listen.\nCan you hear the sea?\nThe SILVER WING is yours.\nLUGIA awaits at Lv. 45 to 70!")
    dialogue.text("HorizonM93_WingsDirections", "RAINBOW WING: Climb TIN TOWER\nbeyond the BELLCHIME TRAIL.\nSILVER WING: Surf Route 41.\nUse Whirlpool in the WHIRL ISLANDS.\nLUGIA awaits at Lv. 45 to 70!")
    for wing, task in (("Rainbow", "Restore Goldenrod's Radio Tower."),
                       ("Silver", "Restore the Radio Tower and win the Indigo League.")):
        dialogue.text(f"HorizonM93_{wing}LockedText", f"The {wing.upper()} WING is needed.\n{task}\nSpeak to the Sage north of Ecruteak.")
        scripts.append(f"HorizonM93_{wing}Locked::\n\tmsgbox HorizonM93_{wing}LockedText, MSGBOX_SIGN\n\tend\n")
    # These are permanent receipts, including Silver Wings earned before M17.2.
    # Check Indigo only when issuing a new Silver Wing, never at the warp.
    scripts.append(f"""HorizonM93_WingSage::
	lock
	faceplayer
	setvar VAR_0x8004, {BOX_GATE}
	specialvar VAR_RESULT, HorizonM2b_GetStoryFlag
	goto_if_eq VAR_RESULT, FALSE, HorizonM93_WingSageLocked
	goto_if_set {wing_flag('Rainbow')}, HorizonM93_WingSageSilver
	msgbox HorizonM93_WingsAward, MSGBOX_DEFAULT
	setflag {wing_flag('Rainbow')}
HorizonM93_WingSageSilver:
	goto_if_set {wing_flag('Silver')}, HorizonM93_WingSageDirections
	specialvar VAR_RESULT, HorizonM4_HasIndigoVictory
	goto_if_eq VAR_RESULT, FALSE, HorizonM93_WingSageIndigo
	msgbox HorizonM93_SilverAward, MSGBOX_DEFAULT
	setflag {wing_flag('Silver')}
HorizonM93_WingSageDirections:
	msgbox HorizonM93_WingsDirections, MSGBOX_DEFAULT
	release
	end
HorizonM93_WingSageIndigo:
	msgbox HorizonM93_RainbowDirections, MSGBOX_DEFAULT
	release
	end
HorizonM93_WingSageLocked:
	msgbox HorizonM93_WingsLocked, MSGBOX_DEFAULT
	release
	end
""")
    # A before-step warp gate cannot be bypassed around the Sage or via Surf.
    path = tree / "src/field_control_avatar.c"
    body = path.read_text()
    anchor = "    u16 currentMap = (location->mapGroup << 8) | (u8)location->mapNum;"
    start = body.index("static bool8 TryM2aBlockDestination(u16 destination)")
    at = body.index(anchor, start) + len(anchor)
    gate = "\n#ifdef HORIZON_M5_WORLD\n"
    for wing, destination in (("Rainbow", "TinTower_2F"), ("Silver", "WhirlIslands_LugiaChamber")):
        gate += (f"    extern const u8 HorizonM93_{wing}Locked[];\n"
                 f"    if (destination == {map_id(destination)} && !FlagGet({wing_flag(wing)}))\n    {{\n"
                 f"        ScriptContext_SetupScript(HorizonM93_{wing}Locked);\n        return TRUE;\n    }}\n")
    path.write_text(body[:at] + gate + "#endif\n" + body[at:])
    # The Director gives a concrete cue immediately after the story clear.
    path = tree / "data/scripts/horizon_m84b_johto.inc"
    body = path.read_text()
    anchor = "HorizonM84b_RadioDirectorFree::\n"
    if body.count(anchor) != 1:
        raise ValueError("Missing released Radio Director completion dialogue")
    body = body.replace(anchor, anchor + "\tmsgbox HorizonM93_DirectorWings, MSGBOX_DEFAULT\n")
    path.write_text(body)
    dialogue.text("HorizonM93_DirectorWings", "The Sage north of Ecruteak has heard\nof your help. Ask him about the wings.")
    for n, room in maps.items():
        write_json(tree / "data/maps" / header(n) / "map.json", room)
    install_wild(tree)
    append(tree / "data/scripts/horizon_m93_johto.inc", "\t.ifdef HorizonM5Enabled\n" + "\n".join(scripts + dialogue.scripts) + "\n\t.endif")
    append(tree / "data/event_scripts.s", "\t.ifdef HorizonM5Enabled\n" + "\n".join(
        f'\t.include "data/maps/{header(n)}/scripts.inc"' for n in MAPS) + "\n\t.endif")
    palettes = palette_budget(tree, {header(n): r for n, r in maps.items()})
    if max(palettes.values()) > 14:
        raise ValueError("M9.3 exceeds 14 OBJ palettes")
    return dict(map_count=len(MAPS), maps={map_id(n): FIRST_MAP+i for i, n in enumerate(MAPS)},
                touched=[map_id(n) for n in TOUCHED], hns_commit=hns.HNS_COMMIT, tilesets=tilesets,
                geometry_changes=geometry_changes, objects=objects, pickups=pickups, box_encounters=entries, sage=sage,
                flag_ids=list(flags), wing_flags=WINGS, whirlpools=whirlpools, wild_maps=[map_id(n) for n in WILD_MAPS],
                obj_palettes=palettes, text_labels=sorted(dialogue.texts), max_line_px=dialogue.max_width,
                warp_count=sum(len(maps[n]["warp_events"]) for n in MAPS) + len(pending) - sum(n in MAPS for n, *_ in pending))


def insert_tracking_dialogue(tree):
    path = tree / "data/scripts/horizon_m84b_johto.inc"
    body = path.read_text()
    for label in ("HorizonM84b_Text_EusineAwakening", "HorizonM4_Text_BeastsDone"):
        line = f"\tmsgbox {label}, MSGBOX_DEFAULT\n"
        if body.count(line) != 1:
            raise ValueError(f"Burned Tower dialogue binding changed for {label}")
        body = body.replace(line, line + "\tcall HorizonM93_Tracking\n", 1)
    path.write_text(body)


def add_transition(path, header, calls, *, milestone="M93"):
    body = path.read_text()
    anchor = f"{header}_MapScripts::\n"
    if body.count(anchor) != 1:
        raise ValueError(f"Missing transition table for {header}")
    transition = f"{header}_{milestone}Transition"
    start = body.index(anchor) + len(anchor)
    end = body.index("\t.byte 0", start)
    old = re.search(r"^\tmap_script MAP_SCRIPT_ON_TRANSITION, (\w+)\n", body[start:end], re.M)
    if old:
        # Preserve the original script's end and map-script context by jumping to it.
        body = body[:start + old.start(1)] + transition + body[start + old.end(1):]
        tail = f"\tgoto {old[1]}\n"
    else:
        body = body[:end] + f"\tmap_script MAP_SCRIPT_ON_TRANSITION, {transition}\n" + body[end:]
        tail = "\tend\n"
    # Cold Continue calls InitMapFromSavedGame -> RunOnLoadMapScript before
    # InitObjectEventsLocal -> TrySpawnObjectEvents. Transition alone is skipped.
    # This installer only runs for HORIZON_M5_WORLD; preserve any existing load hook.
    load = f"{header}_{milestone}Load"
    end = body.index("\t.byte 0", start)
    old_load = re.search(r"^\tmap_script MAP_SCRIPT_ON_LOAD, (\w+)\n", body[start:end], re.M)
    if old_load:
        body = body[:start + old_load.start(1)] + load + body[start + old_load.end(1):]
        load_tail = f"\tgoto {old_load[1]}\n"
    else:
        body = body[:end] + f"\tmap_script MAP_SCRIPT_ON_LOAD, {load}\n" + body[end:]
        load_tail = "\tend\n"
    invoke = "".join(f"\tcall {label}\n" for label in calls)
    path.write_text(body + f"\n{load}::\n" + invoke + load_tail + f"\n{transition}::\n" + invoke + tail)


def install(tree, palette_budget):
    receipt_names = {enc.receipt: enc.permanent_flag for enc in ENCOUNTERS}
    hide_names = {enc.hide: enc.object_flag for enc in ENCOUNTERS}
    flags = receipt_names | hide_names
    register_flags(tree, (*flags, GUIDE_FLAG), names=flags, milestone="M9.3")
    terrain = Terrain(tree)
    dialogue = JohtoDialogue(tree)
    scripts, rooms, entries, before_counts = [], {}, {}, {}
    guide = None

    for enc in ENCOUNTERS:
        room = rooms[enc.header] = next(room for room in terrain.rooms.values() if room["name"] == enc.header)
        floor = terrain.floor(room)
        before_counts[room["id"]] = len(room["object_events"])
        actors = [(enc.position, enc.graphics, enc.script, enc.object_flag)]
        calls = [enc.script + "_OnEntry"]
        if enc.name == "Suicune":
            actors.append((GUIDE_POSITION, "HORIZON_EUSINE", GUIDE_SCRIPT, f"FLAG_TEMP_{GUIDE_FLAG:X}"))
            calls.append(GUIDE_SCRIPT + "_OnEntry")
        occupied = {row[0] for row in actors}
        reachable, loss = floor.travel.compare(occupied)
        if (loss or any(p in floor.reserved or p not in floor.land
                        or not (neighbors(p) - occupied) & reachable for p in occupied)):
            raise ValueError(f"{enc.header}: Beast placement obstructs an existing route or has no approach: {loss}")

        for position, graphics, script, flag in actors:
            actor = object_event(*position, graphics, script)
            block, _ = grid_tile(floor.travel.grid, position)
            room["object_events"].append(dict(actor, elevation=block >> 12, flag=flag))
            entry = dict(map=room["id"], script=script, position=position,
                         local_id=len(room["object_events"]), graphics_id=actor["graphics_id"])
            if script == GUIDE_SCRIPT:
                guide = dict(entry, object_flag=GUIDE_FLAG)
            else:
                entries[enc.name] = dict(entry, species=enc.species, tier=enc.tier,
                                         permanent_flag=enc.receipt, object_flag=enc.hide)

        directory = tree / "data/maps" / enc.header
        write_json(directory / "map.json", room)
        add_transition(directory / "scripts.inc", enc.header, calls)
        args = (enc.script, "SPECIES_" + enc.species, *enc.tier, enc.permanent_flag, enc.object_flag, AWAKENING)
        scripts.append("\thorizon_legendary " + ", ".join(map(str, args)))
        dialogue.text(enc.script + "_Intro", enc.intro)
        dialogue.text(enc.script + "_Withdrawal", enc.withdrawal)

    dialogue.text("HorizonM93_TrackingText", TRACKS)
    tracks = ("Look for SUICUNE on the\nnorth shore of Cianwood.",
              "RAIKOU was seen south of the\nmiddle cave on Route 42.",
              "ENTEI was seen west of the path\njust south of Ecruteak on Route 37.")
    tracking = ["HorizonM93_Tracking::", *(f"\tgoto_if_set {enc.permanent_flag}, HorizonM93_TrackingRemaining" for enc in ENCOUNTERS),
                "\tmsgbox HorizonM93_TrackingText, MSGBOX_DEFAULT", "\treturn", "", "HorizonM93_TrackingRemaining::"]
    for enc, text in zip(ENCOUNTERS, tracks):
        label = f"HorizonM93_Tracking{enc.name}"
        dialogue.text(label + "Text", text)
        tracking.extend((f"\tcall_if_unset {enc.permanent_flag}, {label}",))
    tracking.extend(("\treturn", ""))
    for enc in ENCOUNTERS:
        label = f"HorizonM93_Tracking{enc.name}"
        tracking.extend((label + "::", f"\tmsgbox {label}Text, MSGBOX_DEFAULT", "\treturn", ""))
    dialogue.text(GUIDE_SCRIPT + "_AllCaughtText",
                  "EUSINE: All three Beasts chose you.\nWhat a journey we've shared!")
    scripts.append("\n".join(tracking))
    dialogue.text(GUIDE_SCRIPT + "_BeforeText", "EUSINE: SUICUNE waited for you here.\nGo on. Let it see how you battle.")
    dialogue.text(GUIDE_SCRIPT + "_AfterText",
                  "EUSINE: I chased SUICUNE for years.\nYou stood still, and it came to you.\n"
                  "I'm glad I got to see it choose.\nTake good care of each other.")
    scripts.append(f"""{GUIDE_SCRIPT}_OnEntry::
\tsetvar VAR_0x8004, {AWAKENING}
\tspecialvar VAR_RESULT, HorizonM2b_GetStoryFlag
\tgoto_if_eq VAR_RESULT, TRUE, {GUIDE_SCRIPT}_Show
\tsetflag FLAG_TEMP_{GUIDE_FLAG:X}
\treturn
{GUIDE_SCRIPT}_Show:
\tclearflag FLAG_TEMP_{GUIDE_FLAG:X}
\treturn

{GUIDE_SCRIPT}::
\tlock
\tfaceplayer
\tgoto_if_set {ENCOUNTERS[0].permanent_flag}, {GUIDE_SCRIPT}_Caught
\tmsgbox {GUIDE_SCRIPT}_BeforeText, MSGBOX_DEFAULT
\tcall HorizonM93_Tracking
\trelease
\tend
{GUIDE_SCRIPT}_Caught:
\tgoto_if_unset {ENCOUNTERS[1].permanent_flag}, {GUIDE_SCRIPT}_Remaining
\tgoto_if_unset {ENCOUNTERS[2].permanent_flag}, {GUIDE_SCRIPT}_Remaining
\tmsgbox {GUIDE_SCRIPT}_AllCaughtText, MSGBOX_DEFAULT
\trelease
\tend
{GUIDE_SCRIPT}_Remaining:
\tmsgbox {GUIDE_SCRIPT}_AfterText, MSGBOX_DEFAULT
\tcall HorizonM93_Tracking
\trelease
\tend""")
    insert_tracking_dialogue(tree)
    target = "data/scripts/horizon_m93_johto.inc"
    append(tree / target, "\t.ifdef HorizonM5Enabled\n" + "\n".join(scripts + dialogue.scripts) + "\n\t.endif")
    append(tree / "data/event_scripts.s", f'\t.include "{target}"')
    palettes = palette_budget(tree, rooms)
    if max(palettes.values()) > 14:
        raise ValueError("M9.3 encounter maps exceed 14 simultaneous OBJ palettes")
    expansion = install_dungeons(tree, palette_budget)
    expansion["obj_palettes"].update(palettes)
    expansion["text_labels"].extend(sorted(dialogue.texts))
    expansion["max_line_px"] = max(expansion["max_line_px"], dialogue.max_width)
    return dict(expansion, encounters=entries, guide=guide, before_counts=before_counts)

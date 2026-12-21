"""M5-only, append-only M9.2 adapter for pinned native HnS Johto layouts.

Only geometry and tilesets come from the donor archive. Events, parties, text,
encounters and persistence belong to Horizon. No donor assets live in Git.
"""

from pathlib import Path
import re
import shutil
import struct
import tempfile

from . import johto_hns_m5 as hns
from .johto import constant
from .johto_hns_map import JOHTO_HNS_MAPS
from .johto_living_m5 import Terrain, grid_tile
from .johto_m84a_content import TRAINER_LINES
from .kanto_legendaries_m5 import Encounter
from .kanto_living_m5 import Dialogue, check_flag_references, flag_values
from .m3 import object_event
from .pilot import append, write_json
from .sinnoh_polish_m5 import read

# This order is a save ABI. Append here; never insert or reorder.
MAPS = (
    "DarkCave_NorthSide", "DarkCave_SouthSide",
    "MtMortar_1F_North", "MtMortar_2F", "MtMortar_B1F",
    "SlowpokeWell_B2F", "UnionCave_B1F", "UnionCave_B2F",
    "MtSilver_Outside", "MtSilver_PokemonCenter", "MtSilver_1F_WaterfallRoom",
    "MtSilver_1F_ItemRoom", "MtSilver_2F", "MtSilver_3F",
    "MtSilver_MountainSide", "MtSilver_Snow", "MtSilver_1F_MoltresRoom",
    "GoldenrodCity_BikeShop", "GoldenrodCity_UndergroundEntrance",
    "GoldenrodCity_UndergroundTunnel", "GoldenrodCity_UndergroundSwitches",
    "GoldenrodCity_UndergroundStorage", "Gate_RuinsOfAlph_Route32",
    "Gate_RuinsOfAlph_Route36", "RuinsOfAlph_Outside", "RuinsOfAlph_Lab", "RuinsOfAlph_B1F",
)
FIRST_MAP = 0x4E18
# Native Town Map cells: east of Violet/Route 31, southwest of Violet.
MAP_SECTION_POINTS = {"DARK_CAVE": (15, 4), "RUINS_OF_ALPH": (10, 5)}
TOUCHED = ("Route31", "Route45", "Route46", "Route42", "MtMortar_1F",
           "SlowpokeWell_B1F", "UnionCave_1F", "GoldenrodCity", "Route32", "Route36",
           "MtSilverSummit", "Route28_Link")
FLAG_SLOTS = (*range(0x21, 0x40), *range(0x41, 0x50), 0x54, 0x55, 0x68, 0xE9,
              0x1AA, 0x1AB, 0x1DA, *range(0x1DE, 0x1E4), 0x264, 0x2D9, 0x470, 0x472, 0x479)
# Existing, unused, non-daily native bits: no SaveBlock or HZSV allocation grows.
# Cleared rocks stay cleared, including after leaving or saving the cave.
ROCK_FLAGS = (0x881, 0x88E, 0x88F, *range(0x917, 0x91F))


class JohtoEncounter(Encounter):
    @property
    def script(self):
        return "HorizonM92_" + self.name


LAPRAS = JohtoEncounter("Lapras", "Johto_UnionCave_B2F", (15, 38), "SPECIES(LAPRAS)", 0x21, 0xD,
                   "A gentle song echoes over the water.\nLAPRAS swims toward you.",
                   "LAPRAS slips beneath the water.\nIt may return on your next visit.", (25, 0, 65))
# Keep the generic encounter machinery and a distinct script namespace.
LAPRAS_SCRIPT = "HorizonM92_Lapras"
TRAINERS = (
    ("Kiyo", "MtMortar_B1F", (39, 8), "BLACK_BELT", "Black Belt", ("Hitmonlee", "Hitmonchan")),
    ("Markus", "MtMortar_1F_North", (36, 42), "SUPER_NERD", "Pokemaniac", ("Nidoking", "Nidoqueen")),
    ("Hugh", "MtMortar_2F", (17, 31), "HIKER", "Hiker", ("Graveler", "Machoke")),
    ("Phillip", "UnionCave_B1F", (9, 2), "HIKER", "Hiker", ("Geodude", "Onix")),
    ("Gwen", "UnionCave_B2F", (17, 20), "EXPERT_F", "Cooltrainer", ("Eevee", "Vaporeon")),
    ("Teru", "GoldenrodCity_UndergroundTunnel", (4, 10), "SUPER_NERD", "Pokemaniac", ("Magnemite", "Voltorb")),
    ("Duncan", "GoldenrodCity_UndergroundSwitches", (3, 9), "GENTLEMAN", "Gentleman", ("Koffing", "Magmar")),
    ("Eddie", "GoldenrodCity_UndergroundStorage", (11, 16), "BLACK_BELT", "Black Belt", ("Machoke", "Golbat")),
)
TRAINER_FIRST, TRAINER_SAVE_FIRST = 2981, 960
TRAINER_LAST = TRAINER_FIRST + len(TRAINERS) - 1

WILD = {
    "DarkCave": (8, 24, ("ZUBAT", "GEODUDE", "DUNSPARCE", "WOBBUFFET", "TEDDIURSA", "GLIGAR")),
    "MtMortar": (20, 34, ("RATTATA", "ZUBAT", "GEODUDE", "MACHOP", "GOLBAT", "GRAVELER")),
    "SlowpokeWell": (15, 27, ("SLOWPOKE", "ZUBAT", "SLOWBRO", "GOLBAT")),
    "UnionCave": (18, 32, ("ZUBAT", "GEODUDE", "ONIX", "SANDSHREW", "GOLBAT", "WOOPER")),
    "MtSilver": (42, 55, ("LARVITAR", "PUPITAR", "SNEASEL", "MISDREAVUS", "URSARING", "DONPHAN",
                           "PONYTA", "RAPIDASH", "GOLDUCK", "STEELIX")),
    "RuinsOfAlph_B1F": (15, 25, ("UNOWN",)),
}
WILD_MAPS = tuple(name for name in MAPS if name.startswith(("DarkCave", "MtMortar", "SlowpokeWell", "UnionCave"))
                  or name.startswith("MtSilver") and name != "MtSilver_PokemonCenter" or name == "RuinsOfAlph_B1F")


def header(name):
    return "Kanto_Route28_Link" if name == "Route28_Link" else "Johto_" + name


def map_id(name):
    return "MAP_KANTO_ROUTE28_LINK" if name == "Route28_Link" else "MAP_JOHTO_" + constant(name)


def flag_name(number):
    return f"FLAG_HORIZON_M92_{number:03X}"


def register_flags(tree, selected, *, names=None, milestone="M9.2"):
    definitions = flag_values(tree)
    comments = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)
    source = comments.sub("", (tree / "include/constants/flags.h").read_text())
    configs = {path.name: comments.sub("", path.read_text()) for path in (tree / "include/config").glob("*.h")}
    for number in selected:
        wanted = f"FLAG_TEMP_{number:X}" if number < 0x20 else f"FLAG_UNUSED_0x{number:03X}"
        if definitions.get(number) != [wanted]:
            raise ValueError(f"{milestone} flag {number:#x} has conflicting owners: {definitions.get(number)}")
        if len(re.findall(rf"\b{re.escape(wanted)}\b",source))!=1:
            raise ValueError(f"{milestone} flag {number:#x} is a native structural boundary, not a free bit")
        for config, settings in configs.items():
            if re.search(rf"\b{re.escape(wanted)}\b", settings):
                raise ValueError(f"{milestone} flag {number:#x} is already referenced by {config}")
    check_flag_references(tree, definitions, selected)
    path = tree / "include/constants/flags.h"
    body = path.read_text()
    for number in selected:
        if number < 0x20:
            continue
        old = f"FLAG_UNUSED_0x{number:03X}"
        new = flag_name(number) if names is None else names[number]
        body, count = re.subn(rf"^#define {old}\b[^\n]*", f"#ifdef HORIZON_M5_WORLD\n"
                             f"#define {new} 0x{number:X}\n#else\n"
                             f"#define {old} 0x{number:X}\n#endif", body, flags=re.M)
        if count != 1:
            raise ValueError(f"Missing {milestone} flag declaration {old}")
    path.write_text(body)


def gift_script(label, receipt, item=None):
    """Commit a receipt only after the native, party/PC-safe delivery succeeds."""
    delivery = f"\tgiveitem ITEM_{item}\n\tgoto_if_eq VAR_RESULT, FALSE, {label}_Full\n" if item else (
        f"\tgivemon SPECIES_TYROGUE, 10, ITEM_NONE\n\tgoto_if_eq VAR_RESULT, MON_CANT_GIVE, {label}_Full\n")
    return (f"{label}::\n\tlock\n\tfaceplayer\n\tgoto_if_set {receipt}, {label}_After\n"
            + (f"\tgoto_if_defeated TRAINER_HORIZON_M92_KIYO, {label}_Gift\n"
               f"\tmsgbox {label}_Challenge, MSGBOX_DEFAULT\n"
               f"\ttrainerbattle_no_intro TRAINER_HORIZON_M92_KIYO, {label}_Defeat\n{label}_Gift:\n" if not item else "")
            + f"\tmsgbox {label}_Intro, MSGBOX_DEFAULT\n" + delivery + f"\tsetflag {receipt}\n"
            + ("" if item else "\tbufferspeciesname STR_VAR_1, SPECIES_TYROGUE\n\tgoto HorizonM164_GiftReceipt\n")
            + f"{label}_After:\n\tmsgbox {label}_AfterText, MSGBOX_DEFAULT\n\trelease\n\tend\n"
            f"{label}_Full:\n\tmsgbox {label}_FullText, MSGBOX_DEFAULT\n\trelease\n\tend\n")


def install_wild(tree):
    path = tree / "src/data/wild_encounters.json"
    data = read(path)
    rows = data["wild_encounter_groups"][0]["encounters"]
    for name in WILD_MAPS:
        key = next(key for key in WILD if name.startswith(key))
        lo, hi, species = WILD[key]
        water = ("SLOWPOKE", "SLOWBRO", "GOLBAT", "ZUBAT") if key == "SlowpokeWell" else (
            ("GOLDUCK", "POLIWHIRL", "SEAKING") if key == "MtSilver" else ("WOOPER", "QUAGSIRE", "POLIWAG"))
        for time in ("Morning", "Day", "Evening", "Night"):
            def mons(count, roster):
                return [dict(min_level=lo, max_level=hi, species="SPECIES_" + roster[i % len(roster)]) for i in range(count)]
            row = dict(map=map_id(name), base_label="gM92" + name + "_" + time,
                       land_mons=dict(encounter_rate=15, mons=mons(12, species)))
            if key != "RuinsOfAlph_B1F":
                row["water_mons"] = dict(encounter_rate=4, mons=mons(5, water))
            rows.append(row)
    write_json(path, data)


def install(tree, palette_budget):
    donor = hns._locate_hns_donor_repo(hns._REPO_ROOT)
    paths = ["data/layouts", "data/tilesets", "src/data/tilesets", "include/constants/metatile_behaviors.h"]
    paths += ["data/maps/" + name + "_hns" for name in MAPS]
    paths += ["data/maps/" + JOHTO_HNS_MAPS[name] for name in TOUCHED]
    with tempfile.TemporaryDirectory(prefix="horizon-m92-") as work:
        archived = hns.extract_hns_archive(donor, hns.HNS_COMMIT, Path(work), sorted(set(paths)))
        return install_archived(tree, archived, palette_budget)


def install_archived(tree, donor, palette_budget):
    groups_path = tree / "data/maps/map_groups.json"
    groups = read(groups_path)
    if groups["group_order"][0x4E] != "gMapGroup_Johto2" or len(groups["gMapGroup_Johto2"]) != 24:
        raise ValueError("M9.2 must append after the 24 released Johto2 maps")
    sections_path = tree / "src/data/region_map/region_map_sections.json"
    sections = read(sections_path)
    sections["map_sections"].extend((dict(id="MAPSEC_JOHTO_" + name, name=name.replace("_", " "), region="REGION_JOHTO",
                                          x=x, y=y, width=1, height=1)
                                     for name, (x, y) in MAP_SECTION_POINTS.items()))
    write_json(sections_path, sections)
    path = tree / "include/regions.h"
    path.write_text(path.read_text().replace("    switch (sectionId)\n    {", "    switch (sectionId)\n    {\n"
                    "#ifdef HORIZON_M5_WORLD\n    case MAPSEC_JOHTO_DARK_CAVE:\n"
                    "    case MAPSEC_JOHTO_RUINS_OF_ALPH: return REGION_JOHTO;\n#endif", 1))
    path = tree / "src/region_map.c"
    body = path.read_text()
    anchor = "    if (mapSecId == MAPSEC_JOHTO_MT_SILVER) return REGION_MAP_JOHTO;"
    if body.count(anchor) != 1:
        raise ValueError("Missing M5 Johto map-screen selector")
    body = body.replace(anchor, anchor + "\n" + "\n".join(
        f"    if (mapSecId == MAPSEC_JOHTO_{name}) return REGION_MAP_JOHTO;" for name in MAP_SECTION_POINTS))
    path.write_text(body)
    layouts_path = tree / "data/layouts/layouts.json"
    layouts = read(layouts_path)
    donor_layouts = {row["id"]: row for row in read(donor / "data/layouts/layouts.json")["layouts"]}
    sources = {name: read(donor / "data/maps" / ((name + "_hns") if name in MAPS else JOHTO_HNS_MAPS[name]) / "map.json")
               for name in (*MAPS, *TOUCHED)}
    # The released "B1F" already uses the donor's lower B2F room. Retain its
    # layout/ID and add the new exploration branch explicitly below.
    donor_names = {row["id"]: name for name, row in sources.items() if name != "SlowpokeWell_B1F"}
    wanted = {role: {donor_layouts[sources[name]["layout"]][role + "_tileset"] for name in MAPS}
              for role in ("primary", "secondary")}
    existing = (tree / "src/data/tilesets/headers.h").read_text()
    missing = {role + "_tilesets": {sym for sym in syms if "gTileset_" + hns.hns_symbol_stem(sym) not in existing}
               for role, syms in wanted.items()}
    tilesets = hns.stage_hns_tilesets(tree, donor, missing)
    maps, closed, changes = {}, [], []
    for name in TOUCHED:
        maps[name] = read(tree / "data/maps" / header(name) / "map.json")
    for name in MAPS:
        source = sources[name]
        layout = dict(donor_layouts[source["layout"]])
        directory = "data/layouts/" + header(name)
        (tree / directory).mkdir(parents=True, exist_ok=True)
        for field in ("blockdata", "border"):
            target = directory + "/" + ("map.bin" if field == "blockdata" else "border.bin")
            shutil.copyfile(donor / layout[field + "_filepath"], tree / target)
            layout[field + "_filepath"] = target
        layout.update(id="LAYOUT_JOHTO_" + constant(name), name=header(name) + "_Layout", layout_version="frlg")
        for role in wanted:
            layout[role + "_tileset"] = "gTileset_" + hns.hns_symbol_stem(layout[role + "_tileset"])
        layouts["layouts"].append(layout)
        maps[name] = dict(id=map_id(name), name=header(name), layout=layout["id"], region="REGION_JOHTO",
                          region_map_section="MAPSEC_JOHTO_MT_SILVER" if name.startswith("MtSilver") else "MAPSEC_JOHTO_" + (
                              "GOLDENROD_CITY" if name.startswith("Goldenrod") else "RUINS_OF_ALPH" if "Alph" in name
                              else "MT_MORTAR" if name.startswith("MtMortar") else "SLOWPOKE_WELL" if name.startswith("Slowpoke")
                              else "UNION_CAVE" if name.startswith("Union") else "DARK_CAVE"),
                          music="MUS_PETALBURG" if name.startswith(("Goldenrod", "Gate_", "RuinsOfAlph_Lab")) else "MUS_VICTORY_ROAD",
                          requires_flash=False, weather="WEATHER_SNOW" if name == "MtSilver_Snow" else "WEATHER_NONE",
                          map_type=("MAP_TYPE_ROUTE" if name in ("MtSilver_Outside", "MtSilver_MountainSide", "MtSilver_Snow", "RuinsOfAlph_Outside")
                                    else "MAP_TYPE_UNDERGROUND" if name in WILD_MAPS else "MAP_TYPE_INDOOR"),
                          allow_cycling=False, allow_escaping=name in WILD_MAPS, allow_running=True,
                          show_map_name=True, battle_scene="MAP_BATTLE_SCENE_NORMAL", connections=None,
                          object_events=[], warp_events=[], coord_events=[], bg_events=[])
        groups["gMapGroup_Johto2"].append(header(name))
    # Extend the already sorted FRLG allow-list without changing existing IDs.
    path = tree / "tools/mapjson/mapjson.cpp"
    body = path.read_text()
    pattern = r'(static const vector<string> kAllowed = \{)(.*?)(\n    \};)'
    match = re.search(pattern, body, re.S)
    if not match:
        raise ValueError("Missing native HnS layout allow-list")
    allowed = sorted(set(re.findall(r'"([A-Z0-9_]+)"', match[2])) | {maps[n]["layout"] for n in MAPS})
    path.write_text(body[:match.start(2)] + "\n        " + ",\n        ".join('"' + x + '"' for x in allowed) + body[match.end(2):])
    write_json(layouts_path, layouts)
    # Preserve existing warp indices; map each donor index to its actual slot.
    slots, pending = {}, []
    for name, source in sources.items():
        room = maps[name]
        if name in ("SlowpokeWell_B1F", "SlowpokeWell_B2F"):
            continue
        for i, warp in enumerate(source["warp_events"]):
            target = donor_names.get(warp["dest_map"])
            if not target or not (name in MAPS or target in MAPS):
                if name in MAPS:
                    closed.append(dict(map=map_id(name), position=[warp["x"], warp["y"]], destination=warp["dest_map"]))
                continue
            old = next((j for j, row in enumerate(room["warp_events"]) if (row["x"], row["y"]) == (warp["x"], warp["y"])), None)
            if old is None:
                old = len(room["warp_events"])
                room["warp_events"].append(dict(warp))
            slots[name, i] = old
            pending.append((name, old, target, int(warp["dest_warp_id"])))
    for name, i, target, j in pending:
        if (target, j) not in slots:
            raise ValueError(f"Unpaired donor warp {name}:{i} -> {target}:{j}")
        maps[name]["warp_events"][i].update(dest_map=map_id(target), dest_warp_id=str(slots[target, j]))
    # Route 28's authored west trail replaces the donor outdoor connection.
    route, outside = maps["Route28_Link"], maps["MtSilver_Outside"]
    for y in (21, 22, 23):
        i = next(i for i, row in enumerate(route["warp_events"]) if (row["x"], row["y"]) == (0, y))
        j = len(outside["warp_events"])
        route["warp_events"][i].update(dest_map=outside["id"], dest_warp_id=str(j))
        outside["warp_events"].append(dict(x=43, y=y + 6, elevation=0, dest_map=route["id"], dest_warp_id=str(i)))
    well = maps["SlowpokeWell_B1F"]
    i = len(well["warp_events"])
    well["warp_events"].append(dict(x=18,y=19,elevation=0,dest_map=map_id("SlowpokeWell_B2F"),dest_warp_id="0"))
    maps["SlowpokeWell_B2F"]["warp_events"].append(dict(x=16,y=17,elevation=0,dest_map=well["id"],dest_warp_id=str(i)))
    write_json(groups_path, groups)
    # Register the suffix in the shared Johto whitelist as well as gMapGroups.
    # M2b approach scripts and M3's region frontier consult this registry.
    registry = tree / "include/horizon_johto_maps.h"
    body = registry.read_text()
    body = body.replace("#define HORIZON_JOHTO_MAP_LIST(X)", "#define HORIZON_RELEASE_JOHTO_MAP_LIST(X)", 1)
    suffix = " \\\n".join(f"    X({map_id(name)}, {0x01020000 | (FIRST_MAP+i)}u)" for i,name in enumerate(MAPS))
    block = ("#ifdef HORIZON_M5_WORLD\n#define HORIZON_M92_JOHTO_MAP_LIST(X) \\\n" + suffix
             + "\n#else\n#define HORIZON_M92_JOHTO_MAP_LIST(X)\n#endif\n"
             "#define HORIZON_JOHTO_MAP_LIST(X) \\\n    HORIZON_RELEASE_JOHTO_MAP_LIST(X) \\\n    HORIZON_M92_JOHTO_MAP_LIST(X)\n")
    at = body.rfind("#endif")
    registry.write_text(body[:at] + block + body[at:])
    for name, room in maps.items():
        directory = tree / "data/maps" / header(name)
        directory.mkdir(parents=True, exist_ok=True)
        write_json(directory / "map.json", room)
        if name in MAPS:
            (directory / "scripts.inc").write_text(header(name) + "_MapScripts::\n\t.byte 0\n")
    terrain = Terrain(tree)
    terrain.rooms.update({room["id"]: room for room in maps.values()})
    # Physically close every deferred donor doorway; no decorative live warp remains.
    def replace(name, x, y, block, reason):
        layout = terrain.layouts[terrain.rooms[map_id(name)]["layout"]]
        path = tree / layout["blockdata_filepath"]
        raw = bytearray(path.read_bytes())
        struct.pack_into("<H", raw, 2 * (y * layout["width"] + x), block)
        path.write_bytes(raw)
        terrain.grid.cache_clear()
        changes.append(dict(map=map_id(name), position=[x, y], block=block, reason=reason))

    # HnS uses raised dry shores whose elevation cannot mount Surf in 1.17.2.
    # Keep every graphic/collision/ledge while giving dry walking surfaces the
    # engine's required elevation 3. Water stays at native Surf elevation 1.
    for name in MAPS:
        grid = terrain.grid(maps[name]["layout"])
        for y in range(grid[1]):
            for x in range(grid[0]):
                block, beh = grid_tile(grid,(x,y))
                if not block & 0xC00 and block >> 12 not in (0,1,3):
                    replace(name,x,y,(block & 0xFFF)|0x3000,"native dry shore elevation")
    grid = terrain.grid(maps["DarkCave_NorthSide"]["layout"])
    replace("DarkCave_NorthSide",10,34,grid_tile(grid,(11,34))[0],"open sealed south arrival pocket")
    grid = terrain.grid(well["layout"])
    ladder = next(block for block in grid[2] if grid_tile(grid,(grid[2].index(block)%grid[0],grid[2].index(block)//grid[0]))[1]==0x61)
    replace("SlowpokeWell_B1F",18,19,ladder & ~0xC00,"appended lower-well stair")

    replace("SlowpokeWell_B1F", 18, 18, 0x068E, "complete ladder above lower well")
    # HnS placed Proton in the upper well. Horizon uses HnS B2F for his
    # room, so both the upper ledge and the ladder island must be dry.
    # Elevation zero connects the upper room's elevation 5 and 3 floors.
    entrance = [(24, 17, 0x0682), (23, 21, 0x52E1), (24, 21, 0x02E1), (24, 22, 0x06C5)]
    for y in (18, 19, 20):
        entrance.extend(((23, y, 0x5281), (24, y, 0x0281)))
    shelf = (
        (0x071E, 0x32D8, 0x32D9, 0x32E1),
        (0x071E, 0x32D8, 0x32DA, 0x071F),
        (0x071E, 0x32D8, 0x32DA, 0x071F),
        (0x071E, 0x32D8, 0x32DA, 0x071F),
        (0x3318, 0x32D9, 0x32E2, 0x071B),
    )
    for x, y, tile in entrance:
        replace("SlowpokeWell_Entrance", x, y, tile, "dry path to the B1F ladder")
    for y, row in enumerate(shelf, 11):
        for x, tile in enumerate(row, 17):
            replace("SlowpokeWell_B1F", x, y, tile, "dry approach to Proton")
    for x in range(22, 43):
        replace("DarkCave_SouthSide", x, 21, 0x3281, "walkable shelf above cliff")
    replace("GoldenrodCity_UndergroundTunnel", 6, 21, 0x328A, "clear Groomer apron")
    replace("GoldenrodCity_UndergroundTunnel", 6, 22, 0x068A, "remove matching plant pot")

    for row in closed:
        name = next(n for n, r in maps.items() if r["id"] == row["map"])
        x, y = row["position"]
        grid = terrain.grid(maps[name]["layout"])
        # A nearby solid wall of the same tileset replaces the retired opening.
        candidates = [(abs(px-x) + abs(py-y), py, px, grid_tile(grid, (px, py))[0])
                      for py in range(max(0,y-3), min(grid[1],y+4)) for px in range(max(0,x-3), min(grid[0],x+4))
                      if grid_tile(grid,(px,py))[0] & 0xC00 and grid_tile(grid,(px,py))[1] not in range(0x60,0x71)]
        if not candidates:
            raise ValueError(f"No wall to close {name} {x,y}")
        replace(name,x,y,min(candidates)[3],"deferred donor room closed")
    grid = terrain.grid(outside["layout"])
    # Private secondary bank: keep the native dirt trail graphics and
    # layer attributes, changing only the exit behavior. No other map uses it.
    symbol = terrain.layouts[outside["layout"]]["secondary_tileset"]
    stem = symbol.removeprefix("gTileset_")
    definitions = (tree / "src/data/tilesets/metatiles.h").read_text()
    def metatiles(bank):
        stem = bank.removeprefix("gTileset_")
        path = re.search(r'gMetatiles_' + stem + r'\[\] = INCBIN_U16\("([^"\n]+)"\)', definitions)[1]
        return bytearray((tree / path).read_bytes())
    cells = metatiles(symbol)
    attributes = bytearray((tree / terrain.banks[symbol]).read_bytes())
    used = {block & 0x3FF for block in grid[2]}
    spare = iter(i for i in reversed(range(len(attributes) // 4)) if grid[5] + i not in used)
    for y, source_point in zip((27, 28, 29), ((36, 24), (36, 25), (36, 27))):
        block, _ = grid_tile(grid, source_point)
        index = block & 0x3FF
        bank = terrain.layouts[outside["layout"]]["primary_tileset"] if index < grid[5] else symbol
        source = index if index < grid[5] else index - grid[5]
        slot = next(spare)
        cells[slot*16:(slot+1)*16] = metatiles(bank)[source*16:(source+1)*16]
        attr, = struct.unpack_from("<I", (tree / terrain.banks[bank]).read_bytes(), source*4)
        struct.pack_into("<I", attributes, slot*4, (attr & ~255) | 0x62)
        replace("MtSilver_Outside", 43, y, (block & 0xF000) | (grid[5] + slot), "Route 28 seamless return trail")
    # Join the three clean dirt exits to the nearby trail through the existing
    # passable grass corridor. Leave the flanking trees and cliffs intact.
    for x in (38, 39):
        replace("MtSilver_Outside", x, 27, grid_tile(grid, (36, 25))[0], "Route 28 dirt trail join")
        replace("MtSilver_Outside", x, 28, grid_tile(grid, (35 if x == 38 else 36, 27))[0], "Route 28 dirt trail join")
    for x in (40, 41, 42):
        replace("MtSilver_Outside", x, 27, grid_tile(grid, (36, 24))[0], "Route 28 dirt trail join")
        replace("MtSilver_Outside", x, 28, grid_tile(grid, (36, 27))[0], "Route 28 dirt trail join")
    # Give the bottom row of trees complete crowns below the trail.
    for x in range(38, 44):
        if x != 43:
            replace("MtSilver_Outside", x, 29, 0x3008 + x % 2, "clear trail verge")
        replace("MtSilver_Outside", x, 30, 0x0416 + x % 2, "pine crown")
        replace("MtSilver_Outside", x, 31, 0x041A + x % 2, "pine trunk")
    for name, x, y in (("MtSilver_Outside", 39, 26), ("Route28_Link", 2, 21)):
        replace(name, x, y, 0x0403, "directional trail sign")

    # Preserve the south arrow behavior. Only the two snowy maps use this
    # secondary bank. Use the high-contrast stone stair between snow banks.
    snow = terrain.layouts[maps["MtSilver_Snow"]["layout"]]
    snow_tiles = metatiles(snow["secondary_tileset"])
    offset = (0x37A - 640) * 16
    snow_tiles[offset:offset+16] = metatiles(snow["primary_tileset"])[0x89*16:0x8A*16]
    (tree / terrain.banks[snow["secondary_tileset"]]).with_name("metatiles.bin").write_bytes(snow_tiles)
    # Dark recessed opening in the rock face immediately west of each arrow.
    for warp in maps["MtSilver_MountainSide"]["warp_events"]:
        replace("MtSilver_MountainSide", warp["x"]-1, warp["y"], 0x04A9, "cave mouth")

    directory = "data/layouts/Johto_MtSilver_Outside/"
    (tree / (directory + "trail_metatiles.bin")).write_bytes(cells)
    (tree / (directory + "trail_attributes.bin")).write_bytes(attributes)
    append(tree / "src/data/tilesets/metatiles.h", "#ifdef HORIZON_M5_WORLD\n"
           f'ALIGNED(4) const u16 gMetatiles_HorizonM92Trail[] = INCBIN_U16("{directory}trail_metatiles.bin");\n'
           f'ALIGNED(4) const u16 gMetatileAttributes_HorizonM92Trail[] = INCBIN_U16("{directory}trail_attributes.bin");\n#endif')
    append(tree / "src/data/tilesets/headers.h", "#ifdef HORIZON_M5_WORLD\n"
           "const struct Tileset gTileset_HorizonM92Trail = {\n    .isCompressed = TRUE,\n    .isSecondary = TRUE,\n"
           f"    .tiles = gTilesetTiles_{stem},\n    .palettes = gTilesetPalettes_{stem},\n"
           "    .metatiles = gMetatiles_HorizonM92Trail,\n    .metatileAttributes = gMetatileAttributes_HorizonM92Trail,\n"
           "    .callback = NULL,\n};\n#endif")
    hns._insert_before_include_guard_end(tree / "include/tilesets.h", "#ifdef HORIZON_M5_WORLD\n"
                                       "extern const struct Tileset gTileset_HorizonM92Trail;\n#endif")
    next(row for row in layouts["layouts"] if row["id"] == outside["layout"])["secondary_tileset"] = "gTileset_HorizonM92Trail"
    # The donor opens this Rocket door with its Basement Key event. Keep the
    # same open-door metatile while omitting that deferred lock-and-key chore.
    replace("GoldenrodCity_UndergroundTunnel",12,10,0x32DD,"Rocket storage access open")
    # The donor switch maze starts locked. Its maintenance doors stay open in
    # Horizon, avoiding the deferred switch-order chore and its reset traps.
    for x in (5,14,23):
        for y in (7,11):
            for dx in range(3):
                for dy in range(2):
                    replace("GoldenrodCity_UndergroundSwitches", x+dx,y+dy,0x3000+(0x378 if dy==0 else 0x380)+dx,
                            "maintenance shutters open")
    # A private attribute bank turns the native summit stair face into the
    # D022 Rock Climb ascent. Its art is shared; no released tileset changes.
    layout = terrain.layouts[maps["MtSilver_3F"]["layout"]]
    old_symbol = layout["secondary_tileset"]
    stem = old_symbol.removeprefix("gTileset_")
    attribute_path = "data/layouts/Johto_MtSilver_3F/climb_attributes.bin"
    raw = bytearray((tree / terrain.banks[old_symbol]).read_bytes())
    for i, (attr,) in enumerate(struct.iter_unpack("<I",raw)):
        if attr & 255 == 0x4F:
            struct.pack_into("<I",raw,i*4,(attr & ~255)|0xEF)
    (tree / attribute_path).write_bytes(raw)
    append(tree / "src/data/tilesets/metatiles.h", "#ifdef HORIZON_M5_WORLD\n"
           f'ALIGNED(4) const u16 gMetatileAttributes_HorizonM92Silver[] = INCBIN_U16("{attribute_path}");\n#endif')
    append(tree / "src/data/tilesets/headers.h", "#ifdef HORIZON_M5_WORLD\n"
           "const struct Tileset gTileset_HorizonM92Silver = {\n    .isCompressed = TRUE,\n    .isSecondary = TRUE,\n"
           f"    .tiles = gTilesetTiles_{stem},\n    .palettes = gTilesetPalettes_{stem},\n"
           f"    .metatiles = gMetatiles_{stem},\n    .metatileAttributes = gMetatileAttributes_HorizonM92Silver,\n"
           "    .callback = NULL,\n};\n#endif")
    hns._insert_before_include_guard_end(tree / "include/tilesets.h", "#ifdef HORIZON_M5_WORLD\n"
                                       "extern const struct Tileset gTileset_HorizonM92Silver;\n#endif")
    grid = terrain.grid(layout["id"])
    for y in range(4,11):
        block,behavior = grid_tile(grid,(12,y))
        if behavior != 0x4F:
            raise ValueError("Mt. Silver's native ascent moved")
        replace("MtSilver_3F",12,y,block|0x400,"D022 Rock Climb face")
    next(row for row in layouts["layouts"] if row["id"]==layout["id"])["secondary_tileset"]="gTileset_HorizonM92Silver"
    write_json(layouts_path,layouts)
    terrain=Terrain(tree)
    terrain.rooms.update({room["id"]:room for room in maps.values()})
    dialogue = Dialogue(tree)
    scripts, pickups, trainers, gifts, objects = [], [], [], {}, []
    from .world_championship_m5 import sign
    for name, x, y, direction in (("MtSilver_Outside", 39, 26, "East to ROUTE 28"),
                                  ("Route28_Link", 2, 21, "West to MT. SILVER")):
        label = dialogue.message("HorizonM92_Trail_" + name, direction, "SIGN")
        maps[name]["bg_events"].append(sign(x, y, label))
    claimed = [0x21, 0x22, 0x23, 0x24]
    available_flags = iter(FLAG_SLOTS[4:])

    def add(name, p, gfx, script, **fields):
        room = maps[name]
        block, _ = grid_tile(terrain.grid(room["layout"]), p)
        if block & 0xC00 or any((e["x"],e["y"])==p for e in room["warp_events"]+room["object_events"]):
            raise ValueError(f"M9.2 object obstructed: {name} {p}")
        gfx = {"SUPER_NERD":"MAN_5"}.get(gfx,gfx)
        obj = dict(object_event(*p,gfx,script), elevation=block>>12, **fields)
        room["object_events"].append(obj)
        entry = dict(map=room["id"], local_id=len(room["object_events"]), **obj)
        objects.append(entry)
        return entry

    rock_flags=iter(ROCK_FLAGS)
    for name in MAPS:
        for obj in sources[name]["object_events"]:
            if obj.get("script") in ("EventScript_StrengthBoulder", "EventScript_RockSmash"):
                gfx="PUSHABLE_BOULDER" if obj["script"]=="EventScript_StrengthBoulder" else "BREAKABLE_ROCK"
                fields={}
                if obj["script"]=="EventScript_RockSmash":
                    number=next(rock_flags)
                    claimed.append(number)
                    fields["flag"]=flag_name(number)
                add(name,(obj["x"],obj["y"]),gfx,obj["script"],**fields)
    # The lower well's sole dry-to-water passage is at (17,20). Push this
    # boulder sideways from (16,19); Surf then reaches the researcher's island.
    add("SlowpokeWell_B2F",(17,19),"PUSHABLE_BOULDER","EventScript_StrengthBoulder")

    for name in MAPS:
        for i, obj in enumerate(sources[name]["object_events"]):
            if "Item" not in obj.get("script", "") and obj["graphics_id"] not in ("OBJ_EVENT_GFX_POKE_BALL", "OBJ_EVENT_GFX_ITEM_BALL_HNS"):
                continue
            if name == "SlowpokeWell_B2F":
                continue  # King's Rock is a persistent researcher's gift.
            p = obj["x"], obj["y"]
            if name == "GoldenrodCity_UndergroundTunnel" and p == (1, 23):
                p = (2, 23)
            block, _ = grid_tile(terrain.grid(maps[name]["layout"]), p)
            if block & 0xC00:
                continue
            number = next(available_flags)
            claimed.append(number)
            # Original Horizon treasure, with safe native bag retry behavior.
            item = ("NEVER_MELT_ICE" if name=="MtSilver_Snow" else "ESCAPE_ROPE" if i%3==0 else "MAX_POTION" if i%3==1 else "RARE_CANDY")
            label = f"HorizonM92_{name}_Item{i}"
            scripts.append(f"{label}::\n\tfinditem ITEM_{item}\n\tend\n")
            pickups.append(dict(add(name,p,"ITEM_BALL",label,flag=flag_name(number)),flag_id=number,item=item))
    # Scenic Moltres room remains treasure-only; M9.1's Moltres is untouched.
    number=next(available_flags); claimed.append(number)
    scripts.append("HorizonM92_ScenicTreasure::\n\tfinditem ITEM_FIRE_STONE\n\tend")
    pickups.append(dict(add("MtSilver_1F_MoltresRoom",(17,25),"ITEM_BALL","HorizonM92_ScenicTreasure",flag=flag_name(number)),flag_id=number,item="FIRE_STONE"))
    number=next(available_flags); claimed.append(number)
    scripts.append("HorizonM92_AncientTreasure::\n\tfinditem ITEM_RARE_CANDY\n\tend")
    pickups.append(dict(add("RuinsOfAlph_B1F",(6,5),"ITEM_BALL","HorizonM92_AncientTreasure",flag=flag_name(number)),flag_id=number,item="RARE_CANDY"))
    number=next(available_flags); claimed.append(number)
    scripts.append("HorizonM92_WellTreasure::\n\tfinditem ITEM_ESCAPE_ROPE\n\tend")
    pickups.append(dict(add("SlowpokeWell_B2F",(18,18),"ITEM_BALL","HorizonM92_WellTreasure",flag=flag_name(number)),flag_id=number,item="ESCAPE_ROPE"))
    # Explicit, decoupled Johto opponent and HZSV bank allocations.
    opponents=[]
    for i,(name,room,p,gfx,cls,team) in enumerate(TRAINERS):
        tid,slot=TRAINER_FIRST+i,TRAINER_SAVE_FIRST+i
        symbol="TRAINER_HORIZON_M92_"+name.upper()
        label="HorizonM92_"+name
        if i:
            dialogue.trainer(label, symbol, TRAINER_LINES[tid])
        else:
            dialogue.text(label+"_Intro", "KIYO: Your partners have great spirit!\nRaise this TYROGUE beside them.")
            dialogue.text(label+"_Defeat", "Your partners have great spirit!")
        entry=add(room,p,gfx,label)
        trainers.append(dict(entry,id=tid,slot=slot,name=name,team=team))
        opponents.append(f"#define {symbol} {tid}")
        party="\n".join(f"\n{mon}\nLevel: 5" for mon in team)
        party_text = (f"=== {symbol} ===\nName: {name}\nClass: {cls}\n"
                      f"Pic: {cls if cls!='Cooltrainer' else 'Cooltrainer F'}\n"
                      f"Gender: {'Female' if name=='Gwen' else 'Male'}\nAI: Basic Trainer\n{party}")
        party_paths = [tree / "src/data/trainers.party"]
        if (tree / "test/horizon").is_dir():
            party_paths.append(tree / "test/battle/trainer_control.party")
        for party_path in party_paths:
            append(party_path, party_text)
    append(tree / "include/constants/opponents.h","#ifdef HORIZON_M5_WORLD\n"+"\n".join(opponents)+"\n#endif")
    p=tree / "include/constants/opponents.h"
    p.write_text(p.read_text().replace("TRAINER_HORIZON_JOHTO_CLAIR_REMATCH + 1","TRAINER_HORIZON_M14_JOHTO_LAST + 1"))
    scripts.append(gift_script("HorizonM92_Kiyo",flag_name(0x24)))
    dialogue.text("HorizonM92_Kiyo_Challenge","KIYO: My training brought me here.\nLet our partners test their strength!")
    dialogue.text("HorizonM92_Kiyo_AfterText","TYROGUE needs a partner who keeps\nlearning. Take good care of it!")
    dialogue.text("HorizonM92_Kiyo_FullText","Your party and PC are full.\nMake room, then come back for TYROGUE.")
    gifts["Tyrogue"]=dict(trainers[0],flag_id=0x24)
    for name,room,p,gfx,item,number,value in (
        ("BlackGlasses","DarkCave_NorthSide",(8,5),"SUPER_NERD","BLACK_GLASSES",0x22,
         "I got lost in the dark wearing these!\nTry these BLACKGLASSES yourself."),
        ("KingsRock","SlowpokeWell_B2F",(22,10),"SCIENTIST_1","KINGS_ROCK",0x23,
         "SLOWPOKE gather around this rock.\nHere, study this KING'S ROCK."),
    ):
        label="HorizonM92_"+name
        scripts.append(gift_script(label,flag_name(number),item))
        dialogue.text(label+"_Intro",value)
        dialogue.text(label+"_AfterText","There are still discoveries waiting\nbeyond the next pool of water.")
        dialogue.text(label+"_FullText","Your Bag is full.\nI'll keep this safe until you return.")
        gifts[name]=dict(add(room,p,gfx,label),flag_id=number,item=item)
    lapras=add("UnionCave_B2F",LAPRAS.position,LAPRAS.graphics,LAPRAS_SCRIPT,flag="FLAG_TEMP_D")
    scripts.append(f"\thorizon_legendary {LAPRAS_SCRIPT}, SPECIES_LAPRAS, {LAPRAS.tier[0]}, 0, 65, {flag_name(0x21)}, FLAG_TEMP_D")
    dialogue.text(LAPRAS_SCRIPT+"_Intro",LAPRAS.intro)
    dialogue.text(LAPRAS_SCRIPT+"_Withdrawal",LAPRAS.withdrawal)
    lapras.update(position=LAPRAS.position,tier=LAPRAS.tier,permanent_flag=0x21,object_flag=0xD)
    path=tree / "data/maps/Johto_UnionCave_B2F/scripts.inc"
    path.write_text("Johto_UnionCave_B2F_MapScripts::\n\tmap_script MAP_SCRIPT_ON_TRANSITION, HorizonM92_LaprasEntry\n\t.byte 0\n"
                    f"HorizonM92_LaprasEntry:\n\tcall {LAPRAS_SCRIPT}_OnEntry\n\tend\n")
    residents=(
        ("GoldenrodCity_BikeShop",(6,4),"MAN_3","BikeClerk","Fancy a different ride?\nI exchange MACH and ACRO BIKES."),
        ("GoldenrodCity_BikeShop",(3,6),"CYCLING_TRIATHLETE_M","Cyclist","Speed is fun, but stop for people!\nJohto's tunnels hide good stories."),
        ("GoldenrodCity_UndergroundEntrance",(5,5),"GIRL_1","Entrance","The stairs join Goldenrod's two ends.\nThe old storage wing is open again."),
        ("GoldenrodCity_UndergroundTunnel",(6,20),"MAN_2","Groomer","A gentle brush and time together\nhelp a partner feel at home."),
        ("GoldenrodCity_UndergroundTunnel",(6,24),"OLD_WOMAN","Herbs","Bitter herbs help a tired partner,\nbut some prefer a kinder taste."),
        ("GoldenrodCity_UndergroundStorage",(13,8),"GENTLEMAN","Storage","These crates once held Radio Tower\nequipment. We keep the exits clear."),
        ("RuinsOfAlph_Lab",(8,5),"SCIENTIST_1","Researcher","Johto, Kanto, Hoenn and Sinnoh:\nfour regions, one ancient question.\nWhy do UNOWN resemble our writing?"),
        ("RuinsOfAlph_Lab",(1,3),"SCIENTIST_2","Researcher2","The stone pictures are preserved.\nThe chamber below is open to study;\nno puzzle is needed to meet UNOWN."),
        ("RuinsOfAlph_B1F",(18,10),"HIKER","Inscription","The inscription reads: FRIENDSHIP.\nThese letters seem almost alive."),
        ("RuinsOfAlph_Outside",(25,21),"BOY_2","Ruins","The west cave joins UNION CAVE.\nBring Surf for the lower pools."),
        ("Gate_RuinsOfAlph_Route32",(7,6),"BOY_1","Gate32","The ruins lie west of Route 32.\nResearchers welcome careful visitors."),
        ("Gate_RuinsOfAlph_Route36",(5,5),"POKEFAN_M","Gate36","South is the open-air ruin.\nThe northern door returns to Route 36."),
        ("MtSilver_Outside",(23,16),"HIKER","SilverGuide","The Center is a safe place to rest.\nSurf and Waterfall reach the caves;\nthe snowy climb ends above the clouds."),
    )
    for room,p,gfx,name,value in residents:
        label="HorizonM92_"+name
        if name=="BikeClerk":
            dialogue.text(label+"_Text",value)
            dialogue.text(label+"_First", "Need a ride? Would you like a Mach Bike?")
            dialogue.text(label+"_Both", "You already have both bikes! Pick the one that suits the road.")
            dialogue.text(label+"_Mach", "Here's your Mach Bike! Enjoy the speed.")
            dialogue.text(label+"_Acro", "Here's your Acro Bike! Try a few hops.")
            # Ownership is a bitmask (Mach = 1, Acro = 2), including legacy saves.
            scripts.append(f"""{label}::
	lock
	faceplayer
	specialvar VAR_RESULT, HorizonM5_BikeOwnership
	goto_if_eq VAR_RESULT, 3, HorizonM92_BikeBoth
	goto_if_eq VAR_RESULT, 0, HorizonM92_BikeFirst
	msgbox {label}_Text, MSGBOX_YESNO
	goto HorizonM92_BikeAnswer
HorizonM92_BikeFirst:
	msgbox {label}_First, MSGBOX_YESNO
HorizonM92_BikeAnswer:
	goto_if_eq VAR_RESULT, NO, HorizonM92_BikeEnd
	specialvar VAR_RESULT, HorizonM5_ExchangeBike
	goto_if_eq VAR_RESULT, FALSE, Common_EventScript_ShowBagIsFull
	checkitem ITEM_MACH_BIKE
	goto_if_eq VAR_RESULT, TRUE, HorizonM92_BikeMach
	msgbox {label}_Acro, MSGBOX_DEFAULT
	goto HorizonM92_BikeEnd
HorizonM92_BikeMach:
	msgbox {label}_Mach, MSGBOX_DEFAULT
	goto HorizonM92_BikeEnd
HorizonM92_BikeBoth:
	msgbox {label}_Both, MSGBOX_DEFAULT
HorizonM92_BikeEnd:
	release
	end""")
        elif name=="Herbs":
            dialogue.text(label+"_Open", "Bitter herbs help a tired partner.\nWhat would you like?")
            dialogue.text(label+"_Close", "Thank you! Come back anytime.")
            scripts.append(f"{label}::\n\tlock\n\tfaceplayer\n\tmessage {label}_Open\n\twaitmessage\n"
                           f"\tpokemart {label}_Stock\n\tmsgbox {label}_Close, MSGBOX_DEFAULT\n\trelease\n\tend\n"
                           f"\t.align 2\n{label}_Stock:\n" + "".join(
                               f"\t.2byte ITEM_{item}\n" for item in ("ENERGY_POWDER", "ENERGY_ROOT", "HEAL_POWDER", "REVIVAL_HERB"))
                           + "\tpokemartlistend")
        elif name=="Groomer":
            for suffix, text in (
                ("Offer", "A gentle grooming costs ¥300.\nShall I groom your first partner?"),
                ("Done", "All brushed and feeling loved!\nYour partner looks happier."),
                ("NoPartner", "Bring a partner I can groom.\nEggs need gentle care while they wait."),
                ("Max", "Your partner is already as happy\nas can be! Keep that bond strong."),
                ("Poor", "You need ¥300 for a grooming."),
                ("Bye", "Come back whenever you like."),
            ):
                dialogue.text(label+"_"+suffix, text)
            scripts.append(f"""{label}::
\tlock
\tfaceplayer
\tshowmoneybox 0, 0
\tsetvar VAR_0x8004, 0
\tspecialvar VAR_RESULT, HorizonM5_GroomPartner
\tgoto_if_eq VAR_RESULT, 0, {label}_SayNoPartner
\tgoto_if_eq VAR_RESULT, 1, {label}_SayMax
\tmsgbox {label}_Offer, MSGBOX_YESNO
\tgoto_if_eq VAR_RESULT, NO, {label}_SayBye
\tcheckmoney 300
\tgoto_if_eq VAR_RESULT, FALSE, {label}_SayPoor
\tsetvar VAR_0x8004, 1
\tspecialvar VAR_RESULT, HorizonM5_GroomPartner
\tgoto_if_ne VAR_RESULT, 2, {label}_SayBye
\tremovemoney 300
\tupdatemoneybox
\tmsgbox {label}_Done, MSGBOX_DEFAULT
\tgoto {label}_End
""" + "".join(f"{label}_Say{suffix}:\n\tmsgbox {label}_{suffix}, MSGBOX_DEFAULT\n\tgoto {label}_End\n"
              for suffix in ("NoPartner", "Max", "Poor", "Bye"))
              + f"{label}_End:\n\thidemoneybox\n\trelease\n\tend")
        elif name=="Storage":
            dialogue.text(label+"_Before","Radio Tower workers stored supplies\nhere. Watch for Team Rocket upstairs.")
            dialogue.text(label+"_Text",value)
            scripts.append(f"{label}::\n\tsetvar VAR_0x8004, HORIZON_M4_FLAG_ROCKET_CLIMAX\n"
                           "\tspecialvar VAR_RESULT, HorizonM2b_GetStoryFlag\n"
                           f"\tgoto_if_eq VAR_RESULT, TRUE, {label}_Clear\n\tmsgbox {label}_Before, MSGBOX_NPC\n\tend\n"
                           f"{label}_Clear:\n\tmsgbox {label}_Text, MSGBOX_NPC\n\tend")
        else:
            dialogue.message(label,value,"NPC")
        facing = "LEFT" if name in ("Groomer", "Herbs") else "DOWN"
        add(room,p,gfx,label,movement_type="MOVEMENT_TYPE_FACE_" + facing)
    dialogue.message("HorizonM92_AncientWall", "The ancient letters read: FRIENDSHIP.\nFour regions share the same bond.", "SIGN")
    maps["RuinsOfAlph_B1F"]["bg_events"].append(dict(type="sign",x=13,y=1,elevation=0,
        player_facing_dir="BG_EVENT_PLAYER_FACING_NORTH",script="HorizonM92_AncientWall"))
    # Use the native Center animation and storage UI. Keep its heal slot appended.
    heals_path=tree / "src/data/heal_locations.json"
    heals=read(heals_path)
    heal="HEAL_LOCATION_HORIZON_M92_MT_SILVER"
    heals["heal_locations"].append(dict(id=heal,map=map_id("MtSilver_PokemonCenter"),x=7,y=4,
                                         respawn_map=map_id("MtSilver_PokemonCenter"),respawn_npc="1",respawn_x=7,respawn_y=4))
    if len(heals["heal_locations"])>255:
        raise ValueError("M9.2 heal slot exceeds byte range")
    write_json(heals_path,heals)
    add("MtSilver_PokemonCenter",(7,2),"NURSE","HorizonM92_Nurse")
    scripts.append(f"HorizonM92_Nurse::\n\tsetrespawn {heal}\n\tgoto OldaleTown_PokemonCenter_1F_EventScript_Nurse")
    path=tree / "data/maps/Johto_MtSilver_PokemonCenter/scripts.inc"
    # Native nurse dialogue reads the Union Room name buffer after healing.
    # Its normal resume hook initializes that buffer, including on first entry.
    path.write_text("Johto_MtSilver_PokemonCenter_MapScripts::\n\tmap_script MAP_SCRIPT_ON_RESUME, CableClub_OnResume\n"
                    f"\tmap_script MAP_SCRIPT_ON_TRANSITION, HorizonM92_CenterEntry\n\t.byte 0\n"
                    f"HorizonM92_CenterEntry:\n\tsetrespawn {heal}\n\tend\n")
    # Native PC behavior dispatches the engine's full PC menu.
    append(tree / "data/specials.inc", "#ifdef HORIZON_M5_WORLD\n\tdef_special HorizonM5_GroomPartner\n#endif")
    register_flags(tree,(*claimed,0xD))
    install_wild(tree)
    for name,room in maps.items():
        write_json(tree / "data/maps" / header(name) / "map.json",room)
    append(tree / "data/scripts/horizon_m92_johto.inc","\t.ifdef HorizonM5Enabled\n"+"\n".join(scripts+dialogue.scripts)+"\n\t.endif")
    append(tree / "data/event_scripts.s",'\t.include "data/scripts/horizon_m92_johto.inc"')
    append(tree / "data/event_scripts.s", "\t.ifdef HorizonM5Enabled\n" + "\n".join(
        f'\t.include "data/maps/{header(name)}/scripts.inc"' for name in MAPS) + "\n\t.endif")
    palettes=palette_budget(tree,{header(n):r for n,r in maps.items()})
    if max(palettes.values())>14:
        raise ValueError("M9.2 exceeds 14 OBJ palettes")
    return dict(map_count=len(MAPS),maps={map_id(n):FIRST_MAP+i for i,n in enumerate(MAPS)},
                touched=[map_id(n) for n in TOUCHED],hns_commit=hns.HNS_COMMIT,tilesets=tilesets,
                closed=closed,geometry_changes=changes,obj_palettes=palettes,
                objects=objects,pickups=pickups,trainers=trainers,gifts=gifts,lapras=lapras,
                flag_ids=claimed,temporary_flags=[0xD],wild_maps=[map_id(n) for n in WILD_MAPS],
                text_labels=sorted(dialogue.texts),max_line_px=dialogue.max_width,heal_location=heal)

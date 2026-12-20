"""Append-only Sinnoh postgame. Import geometry only from the locked Morti archive."""

from collections import defaultdict
from pathlib import Path
import shutil
import tempfile

from . import sinnoh_morti_m5 as morti
from .johto import constant
from .johto_m93_legendaries import add_transition
from .kanto_legendaries_m5 import Encounter
from .kanto_living_m5 import Dialogue, check_flag_references, flag_values
from .m3 import object_event
from .pilot import append, write_json
from .sinnoh_polish_m5 import read

GROUP = "gMapGroup_SinnohExpansion"
FIRST_MAP = 0x5400
TEMPLE = ("SnowpointTemple_1F", *(f"SnowpointTemple_B{i}F" for i in range(1, 6)))
CAVE = ("TurnbackCave_Entrance", *(f"TurnbackCave_{kind}{i}" for kind in ("Pillar", "Room") for i in range(1, 4)),
        "TurnbackCave_GiratinaRoom")
ISLAND = ("FullmoonIsland", "FullmoonIsland_Forest")
MAPS = TEMPLE + CAVE + ISLAND  # Frozen M9.4a prefix. M9.4b starts at FIRST_MAP + len(MAPS).
PATH = tuple(CAVE[i] for i in (0, 4, 1, 5, 2, 6, 3, 7))
LAKES = ("ACUITY_CAVERN", "VERITY_CAVERN", "VALOR_CAVERN")
SUMMIT = "SPEAR_PILLAR"
TV = "OLD_CHATEAU_BACK_MIDDLE_ROOM"
HOUSE = "CANALAVE_CITY_SAILOR_ELDRITCH_HOUSE"
CITY = "SNOWPOINT_CITY"
SPRING = "SENDOFF_SPRING"
TOUCHED = (*LAKES, SUMMIT, TV, HOUSE, CITY, SPRING, "CANALAVE_CITY", "SandgemTown_RowansLab", "MT_CORONET_6F")
CHART = {"SNOWPOINT_TEMPLE": (10, 1, "SNOWPOINT T."), "TURNBACK_CAVE": (18, 8, "TURNBACK CAVE"),
         "FULLMOON_ISLAND": (2, 2, "FULLMOON IS.")}
WILD = {TEMPLE: ("GOLBAT", "SNEASEL", "ONIX", "STEELIX", "GRAVELER", "JYNX", "SMOOCHUM"),
        CAVE: ("GOLBAT", "HAUNTER", "BRONZOR", "BRONZONG", "CHINGLING", "DUSKULL", "DUSCLOPS")}
PICKUPS = ((TEMPLE[1], (3, 5), "CALCIUM"), (TEMPLE[4], (15, 6), "FULL_HEAL"),
           (CAVE[5], (7, 11), "MAX_REVIVE"), (CAVE[-1], (10, 14), "GRISEOUS_ORB"),
           (CAVE[-1], (14, 14), "REAPER_CLOTH"))
BOX = (70, 6, 85)
SUB = (50, 3, 82)
BASE = 0x3000
PREFIX = "HorizonM94_"


def header(name):
    return "Sinnoh_" + name


def map_id(name):
    return "MAP_SINNOH_" + constant(name)


class SinnohEncounter(Encounter):
    @property
    def script(self):
        return PREFIX + self.name

    @property
    def object_flag(self):
        return "FLAG_HORIZON_M94_HIDE_" + self.species


def legend(index, name, room, pos, tier, intro, withdrawal, *, graphics=None):
    return SinnohEncounter(name, header(room), pos, graphics or f"SPECIES({name.upper()})", BASE + index, BASE + 9 + index,
                           intro, withdrawal, tier)


ENCOUNTERS = (
    legend(0, "Uxie", LAKES[0], (15, 12), SUB, "UXIE opens its eyes. For a moment, you remember every step up the mountain.",
           "UXIE fades into the lake. Return to this cavern to try again."),
    legend(1, "Mesprit", LAKES[1], (15, 12), SUB, "You feel a sudden rush of joy. MESPRIT circles back to meet you!",
           "MESPRIT slips away. It will meet you here again."),
    legend(2, "Azelf", LAKES[2], (15, 20), SUB, "Your legs stop shaking. AZELF stands its ground.",
           "AZELF dives out of sight. Come back when you're ready."),
    # Two 16x16 rifts leave room in OBJ VRAM for a large follower at the altar.
    legend(3, "Dialga", SUMMIT, (11, 6), BOX, "The Adamant Orb pulses. A single second stretches as DIALGA emerges!",
           "Time flows again. Return to the west rift to challenge DIALGA.", graphics="HORIZON_TIME_RIFT"),
    legend(4, "Palkia", SUMMIT, (17, 6), BOX, "The Lustrous Orb glows. PALKIA steps through a fold in the sky!",
           "The sky closes. Return to the east rift to challenge PALKIA.", graphics="HORIZON_SPACE_RIFT"),
    legend(5, "Rotom", TV, (5, 1), (20, 0, 65), "Thump... Thump... The TV is unplugged! ROTOM bursts through the screen!",
           "The screen goes dark. Try the TV again on your next visit."),
    legend(6, "Regigigas", TEMPLE[-1], (12, 14), BOX, "A low hum shakes the ice. The statue of REGIGIGAS stirs!",
           "The giant falls silent. Return to the temple depths to wake it again."),
    legend(7, "Cresselia", ISLAND[-1], (14, 7), SUB, "Moonlight pools at your feet. CRESSELIA glides over the water!",
           "CRESSELIA vanishes into the mist. Return to the grove to meet again."),
    legend(8, "Giratina", CAVE[-1], (12, 14), (47, 6, 85), "Your shadow moves on its own. GIRATINA has crossed over!",
           "GIRATINA recedes into shadow. Return to this room to try again."),
)
FLAGS = {e.receipt: e.permanent_flag for e in ENCOUNTERS} | {e.hide: e.object_flag for e in ENCOUNTERS}
FLAGS.update({BASE + 18 + i: "FLAG_HORIZON_M94_" + key for i, key in enumerate(
    ("ADAMANT", "LUSTROUS", "ANCIENT_KEY", "WING", "AWAKE", *(p[2] for p in PICKUPS)))})


def register_flags(tree):
    """Native non-daily slots are exhausted. Use the final three unused saved words."""
    from .sinnoh_m94b_battlezone import FLAGS as extra, check_saved_word
    check_saved_word(tree)
    flags = FLAGS | extra
    from .world_championship_m5 import replace_once
    definitions = flag_values(tree)
    reserved = set(range(BASE, BASE + 48))
    if reserved & definitions.keys() or len(set(flags.values())) != len(FLAGS) + len(extra) or not flags.keys() <= reserved:
        raise ValueError("M9.4 overlaps another flag owner")
    # Check raw operands as well as definitions. The new native Regi special
    # already references our own symbolic ANCIENT_KEY when this installer runs.
    check_flag_references(tree, {n: [f"FLAG_UNUSED_0x{n:X}"] for n in reserved}, reserved)
    variables = tree / "include/constants/vars.h"
    for i, key in enumerate(("LO", "HI", "ZONE")):
        old = f"VAR_UNUSED_0x{0x40FD+i:X}"
        replace_once(variables, old, f"VAR_HORIZON_M94_{key}")
    append(tree / "include/constants/flags.h", "#ifdef HORIZON_M5_WORLD\n" +
           "\n".join(f"#define {label} {number:#x}" for number, label in flags.items()) + "\n#endif")
    anchor = "u8 *GetFlagPointer(u16 id)\n{"
    replace_once(tree / "src/event_data.c", anchor, anchor + """
#ifdef HORIZON_M5_WORLD
    // Keep native FlagGet/Set/Clear/Toggle and object visibility on the same saved bits.
    if (id >= 0x3000 && id < 0x3030)
    {
        u16 var = id < 0x3010 ? VAR_HORIZON_M94_LO : id < 0x3020 ? VAR_HORIZON_M94_HI : VAR_HORIZON_M94_ZONE;
        return (u8 *)GetVarPointer(var) + ((id >> 3) & 1);
    }
#endif""")


def install_chart(tree, chart=CHART):
    from .world_championship_m5 import replace_once
    folder = tree / "src/data/region_map"
    path = folder / "region_map_sections.json"
    sections = read(path)
    cases = []
    for key, (x, y, name) in chart.items():
        section = "MAPSEC_SINNOH_" + key
        sections["map_sections"].append(dict(id=section, region="REGION_SINNOH", name=name, x=x, y=y, width=1, height=1))
        cases.append("    case " + section + ":")
    anchor = "    case MAPSEC_SINNOH_TWINLEAF_TOWN:"
    replace_once(tree / "include/regions.h", anchor, "#ifdef HORIZON_M5_WORLD\n" + "\n".join(cases) + "\n#endif\n" + anchor)
    write_json(path, sections)


def append_group(groups, names, first):
    order = groups["group_order"]
    if len(order) == 0x54 and order[-1] == "gMapGroup_WorldChampionship" and GROUP not in groups:
        order.append(GROUP)
        groups[GROUP] = []
    if order[0x53:] != ["gMapGroup_WorldChampionship", GROUP] or FIRST_MAP + len(groups[GROUP]) != first:
        raise ValueError("Sinnoh expansion must follow the Stadium and all previously released slots")
    groups[GROUP].extend(header(n) for n in names)
    if len(groups[GROUP]) >= 127 or len(set(groups[GROUP])) != len(groups[GROUP]):
        raise ValueError("Duplicate or unsigned Sinnoh expansion slot")


def import_layouts(tree, donor, rooms, names, first):
    path = tree / "data/maps/map_groups.json"
    groups = read(path)
    append_group(groups, names, first)
    write_json(path, groups)
    path = tree / "data/layouts/layouts.json"
    layouts = read(path)
    source = {r["id"]: r for r in read(donor / "data/layouts/layouts.json")["layouts"] if "id" in r}
    banks = (tree / "src/data/tilesets/headers.h").read_text()
    for n in names:
        m = read(donor / "data/maps" / n / "map.json")
        layout = dict(source[m["layout"]])
        if m["id"] != "MAP_" + constant(n) or layout.get("layout_version", "emerald") != "emerald":
            raise ValueError(f"Unexpected Morti layout for {n}")
        folder = Path("data/layouts") / header(n)
        (tree / folder).mkdir(parents=True, exist_ok=True)
        for key, file in (("blockdata_filepath", "map.bin"), ("border_filepath", "border.bin")):
            shutil.copyfile(donor / layout[key], tree / folder / file)
            layout[key] = str(folder / file)
        for role in ("primary_tileset", "secondary_tileset"):
            layout[role] = "gTileset_" + morti.morti_symbol_stem(layout[role])
            if layout[role] + " =" not in banks:
                raise ValueError(f"{n}: missing staged Morti bank {layout[role]}")
        layout.update(layout_version="emerald", id="LAYOUT_SINNOH_" + constant(n), name=header(n) + "_Layout")
        layouts["layouts"].append(layout)
        rooms[n] = dict(id=map_id(n), name=header(n), layout=layout["id"], region="REGION_SINNOH",
                        region_map_section=m["region_map_section"].replace("MAPSEC_", "MAPSEC_SINNOH_"),
                        music="MUS_MT_PYRE" if n in CAVE else "MUS_ROUTE119" if n in ISLAND else "MUS_SEALED_CHAMBER",
                        weather="WEATHER_SHADE" if n in CAVE[1:-1] else "WEATHER_NONE",
                        requires_flash=False, map_type=m["map_type"], battle_scene="MAP_BATTLE_SCENE_NORMAL",
                        allow_cycling=False, allow_escaping=n in TEMPLE, allow_running=True, show_map_name=True,
                        object_events=[], bg_events=[], coord_events=[], connections=None, warp_events=m["warp_events"])
    write_json(path, layouts)
    return layouts


def install_layouts(tree, donor, rooms):
    layouts = import_layouts(tree, donor, rooms, MAPS, FIRST_MAP)
    # Preserve cave encounter behavior and all four cardinal approaches.
    for n, y in zip(LAKES, (12, 12, 20)):
        floor = tree / "data/layouts" / header(n) / "map.bin"
        cells = morti._read_u16_grid(floor, 31, 34)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                if abs(dx) + abs(dy) <= 3:
                    i = (y+dy)*31 + 15+dx
                    if cells[i] != 0x3201:
                        raise ValueError(f"{n}: guardian platform moved")
                    cells[i] = 0x3211
        morti._write_u16_grid(floor, cells)
    origin = tree / "data/layouts" / header("DISTORTION_WORLD_GIRATINA_ROOM")
    cells = morti._read_u16_grid(origin / "map.bin", 25, 25)
    cells[1:6] = [cells[0]] * 5
    morti._write_u16_grid(origin / "map.bin", cells)
    morti._write_u16_grid(origin / "border.bin", [cells[0]] * 4)
    # Repeat the complete northwest pine instead of the donor's single quadrant.
    forest = tree / "data/layouts" / header(ISLAND[-1])
    cells = morti._read_u16_grid(forest / "map.bin", 18, 18)
    morti._write_u16_grid(forest / "border.bin", cells[:2] + cells[18:20])
    # The donor puzzle has no stopping point on the line leading to the statue.
    # Place one exposed stone copied from the adjacent dry platform.
    floor = tree / "data/layouts" / header(TEMPLE[-1]) / "map.bin"
    cells = morti._read_u16_grid(floor, 23, 25)
    cells[9 * 23 + 5] = cells[14 * 23 + 11]
    morti._write_u16_grid(floor, cells)
    # The middle-room crop omits the TV in the original west room. Transplant the
    # three-tile fixture, retaining the middle room's collision and exit tiles.
    target = next(r for r in layouts["layouts"] if r["id"] == rooms[TV]["layout"])
    floor = tree / target["blockdata_filepath"]
    cells = morti._read_u16_grid(floor, 11, 8)
    tv = morti._read_u16_grid(donor / "data/layouts/OldChateau_2F/map.bin", 38, 14)
    for y in range(3):
        cells[11*y+5] = tv[38*y+11]
    morti._write_u16_grid(floor, cells)


def connect(rooms):
    for n in MAPS:
        for warp in rooms[n]["warp_events"]:
            warp["dest_map"] = warp["dest_map"].replace("MAP_", "MAP_SINNOH_", 1)
    snow = rooms[CITY]["warp_events"]
    rooms[TEMPLE[0]]["warp_events"][0]["dest_warp_id"] = str(len(snow))
    snow.extend(dict(x=x, y=7, elevation=0, dest_map=map_id(TEMPLE[0]), dest_warp_id="0") for x in (16, 17))
    spring = rooms[SPRING]["warp_events"][2]
    if (spring["x"], spring["y"], spring["dest_map"]) != (23, 11, "MAP_SINNOH_DISTORTION_WORLD_GIRATINA_ROOM"):
        raise ValueError("Sendoff Spring portal moved")
    spring.update(dest_map=map_id(PATH[0]), dest_warp_id="4")
    # North/east advance, south/west retrace. The central mat exits to the spring.
    for i, n in enumerate(PATH):
        for slot, warp in enumerate(rooms[n]["warp_events"][:4]):
            forward = (slot < 2 or i == 0) and i != len(PATH) - 1
            target = PATH[i + (1 if forward else -1)]
            warp.update(dest_map=map_id(target), dest_warp_id=str(slot % 2 + (2 if forward else 0)))


def install_wild(tree):
    path = tree / "src/data/wild_encounters.json"
    data = read(path)
    rows = data["wild_encounter_groups"][0]["encounters"]
    for names, roster in WILD.items():
        for i, n in enumerate(names):
            level = (48 if names == TEMPLE else 51) + i
            slots = [dict(min_level=level, max_level=level+4, species="SPECIES_" + roster[(j+i) % len(roster)])
                     for j in range(12)]
            for time in ("Morning", "Day", "Evening", "Night"):
                rows.append(dict(map=map_id(n), base_label=f"gM94{n}_{time}", land_mons=dict(encounter_rate=8, mons=slots)))
    write_json(path, data)


def story(bit):
    return f"\tsetvar VAR_0x8004, {bit}\n\tspecialvar VAR_RESULT, HorizonM5_GetSinnohStoryFlag\n"


def battle_script(enc, dialogue):
    label = enc.script
    dialogue.text(label + "_Intro", enc.intro)
    dialogue.text(label + "_Withdrawal", enc.withdrawal)
    check = ""
    visibility = ""
    on_catch = ""
    after = ""
    restore = ""
    if enc.header.removeprefix("Sinnoh_") in LAKES:
        check = story(197) + "\tgoto_if_eq VAR_RESULT, FALSE, HorizonM94_LakeLocked\n"
    if enc.header == header(SUMMIT):
        check = "\tplaybgm MUS_HORIZON_LEGEND_APPEARS, FALSE\n"
        restore = "\tfadedefaultbgm\n"
        visibility = (story(199) + f"\tgoto_if_eq VAR_RESULT, FALSE, {label}_Hide\n"
                      + "".join(f"\tgoto_if_unset FLAG_HORIZON_M94_{orb}, {label}_Hide\n" for orb in ("ADAMANT", "LUSTROUS")))
    if enc.name == "Regigigas":
        check = ("\tspecialvar VAR_RESULT, HorizonSinnoh_CanWakeRegigigas\n"
                 "\tgoto_if_eq VAR_RESULT, FALSE, HorizonM94_Statue\n")
    if enc.name == "Heatran":
        visibility = f"\tgoto_if_unset FLAG_HORIZON_M94_RETURNED, {label}_Hide\n"
    if enc.name == "Giratina":
        visibility = (story(196) + f"\tgoto_if_eq VAR_RESULT, TRUE, {label}_Hide\n"
                      + story(197) + f"\tgoto_if_eq VAR_RESULT, FALSE, {label}_Hide\n")
        on_catch = "\tspecial HorizonSinnoh_TurnbackCaught\n"
    if enc.name == "Cresselia":
        after = "\tcall HorizonM94_Wing\n"
    if enc.name == "Rotom":
        check = f"\tgoto_if_set {enc.object_flag}, HorizonM94_Quiet\n"
    remove = f"\tsetflag {enc.object_flag}" if enc.name == "Rotom" else "\tremoveobject VAR_LAST_TALKED"
    args = ", ".join(map(str, ("SPECIES_" + enc.species, *enc.tier, label + "_Intro",
                               "BattleSetup_StartLegendaryBattle", label + "_End")))
    return f"""{label}_OnEntry::
{visibility}\tgoto_if_set {enc.permanent_flag}, {label}_Hide
\tclearflag {enc.object_flag}
\treturn
{label}_Hide:
\tsetflag {enc.object_flag}
\treturn

{label}::
{check}\thorizon_static_battle {args}
\tgoto_if_eq VAR_RESULT, B_OUTCOME_CAUGHT, {label}_Caught
\tgoto_if_eq VAR_RESULT, B_OUTCOME_WON, {label}_Withdraw
\tgoto_if_eq VAR_RESULT, B_OUTCOME_RAN, {label}_Withdraw
\tgoto_if_eq VAR_RESULT, B_OUTCOME_PLAYER_TELEPORTED, {label}_Withdraw
\tgoto_if_eq VAR_RESULT, B_OUTCOME_MON_TELEPORTED, {label}_Withdraw
{label}_End:
{restore}\trelease
\tend
{label}_Caught:
\tsetflag {enc.permanent_flag}
{on_catch}{remove}
{after}\trelease
\tend
{label}_Withdraw:
{remove}
\tmsgbox {label}_Withdrawal, MSGBOX_DEFAULT
{after}\trelease
\tend
"""


def install_rifts(tree):
    """Two four-tile portals sharing the summit residents' NPC_4 palette."""
    from .world_championship_m5 import replace_once
    # Outer glow, bright rim and a narrow split through a dark core.
    rows = (
        "0000000550000000", "0000055ee5500b00", "00b05eebbbe50e00", "0beb5eb556be5be0",
        "00b5eb56765be500", "0005b567e765b500", "005eb67eb776be50", "005b567bee765b50",
        "005b567eeb765b50", "005eb677be76be50", "0005b567e765b500", "0005eb56765be500",
        "0b005eb665be5000", "beb05ebbbee50b00", "0b00055ee5500000", "0000000550000000",
    )
    objects = tree / "src/data/object_events"
    info = objects / "object_event_graphics_info.h"
    source = info.read_text()
    start = source.index("const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_BreakableRock = {")
    template = source[start:source.index("};", start)+2].replace("sAnimTable_BreakableRock", "sAnimTable_Inanimate")
    template = template.replace("NPC_1", "NPC_4")
    anchor = "const struct ObjectEventGraphicsInfo *const gObjectEventGraphicsInfoPointers[NUM_OBJ_EVENT_GFX] = {"
    for kind, colors in (("Time", "567b"), ("Space", "89a1")):
        name = f"Horizon{kind}Rift"
        gfx = f"OBJ_EVENT_GFX_HORIZON_{kind.upper()}_RIFT"
        replace_once(tree / "include/constants/event_objects.h", "    NUM_OBJ_EVENT_GFX,",
                     f"    {gfx},\n    NUM_OBJ_EVENT_GFX,")
        # Each u32 is one little-endian 8-pixel row of a GBA 4bpp tile.
        palette = str.maketrans("567b", colors)
        words = [f"0x{row[x:x+8][::-1].translate(palette)}" for y in (0, 8) for x in (0, 8) for row in rows[y:y+8]]
        append(objects / "object_event_graphics.h",
               f"const u32 gObjectEventPic_{name}[] = {{\n    " + ", ".join(words) + ",\n};")
        append(objects / "object_event_pic_tables.h",
               f"static const struct SpriteFrameImage sPicTable_{name}[] = {{ obj_frame_tiles(gObjectEventPic_{name}) }};")
        append(info, template.replace("BreakableRock", name))
        replace_once(objects / "object_event_graphics_info_pointers.h", anchor,
                     f"extern const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_{name};\n{anchor}\n"
                     f"    [{gfx}] = &gObjectEventGraphicsInfo_{name},")


def install_quests(tree, rooms, dialogue):
    from .world_championship_m5 import replace_once, sign
    anchor = "    ITEMS_COUNT,"
    replace_once(tree / "include/constants/items.h", anchor, "    ITEM_HORIZON_LUNAR_WING,\n" + anchor)
    anchor = "    [ITEM_MYSTERY_EGG] ="
    replace_once(tree / "src/data/items.h", anchor, r'''    [ITEM_HORIZON_LUNAR_WING] =
    {
        .name = ITEM_NAME("Lunar Wing"),
        .description = COMPOUND_STRING("A silver feather that\nchases nightmares away."),
        .iconPic = gItemIcon_PrettyFeather,
        .iconPalette = gItemIconPalette_PrettyFeather,
        .importance = 1,
        .pocket = POCKET_KEY_ITEMS,
        .type = ITEM_USE_BAG_MENU,
        .fieldUseFunc = ItemUseOutOfBattle_CannotUse,
    },
''' + anchor)
    # Keep the released HZSV summit selector intact, including on cold Continue.
    anchor = "    for (u32 i = 0; i < ARRAY_COUNT(sSinnohStoryWarps); i++)"
    replace_once(tree / "src/field_control_avatar.c", anchor, """#ifdef HORIZON_M5_WORLD
    if (map == MAP_SINNOH_MT_CORONET_6F && HorizonSave_GetFlag(HORIZON_REGION_SINNOH, 199))
        return warp;
#endif
""" + anchor)
    anchor = "    extern const u8 HorizonM93_RainbowLocked[];"
    replace_once(tree / "src/field_control_avatar.c", anchor, """    extern const u8 HorizonM94_TempleLocked[];
    if (destination == MAP_SINNOH_SNOWPOINT_TEMPLE_1F && currentMap == MAP_SINNOH_SNOWPOINT_CITY
        && !HorizonSave_GetFlag(HORIZON_REGION_SINNOH, 203))
    {
        ScriptContext_SetupScript(HorizonM94_TempleLocked);
        return TRUE;
    }
""" + anchor)
    append(tree / "data/specials.inc", "#ifdef HORIZON_M5_WORLD\n\tdef_special HorizonSinnoh_CanWakeRegigigas\n"
           "\tdef_special HorizonSinnoh_TurnbackCaught\n#endif")
    path = tree / "data/scripts"
    for suffix in ("Result", "Done"):
        anchor = f"\tmsgbox HorizonSinnoh_RowanDebrief{suffix}Text, MSGBOX_DEFAULT\n"
        replace_once(path / "horizon_sinnoh_campaign.inc", anchor, anchor + "\tcall HorizonM94_Orbs\n")
    anchor = "HorizonSinnoh_IronBoat::\n\tlock\n\tfaceplayer\n"
    replace_once(path / "horizon_sinnoh.inc", anchor, anchor + story(203) +
                 "\tgoto_if_eq VAR_RESULT, FALSE, HorizonM94_Iron\n" + story(199) +
                 "\tgoto_if_eq VAR_RESULT, TRUE, HorizonM94_Eldritch\nHorizonM94_Iron::\n")
    # Keep released local IDs, script pointers and the original Iron Island service.
    for room, index, script in ((CITY, 5, "Keeper"), (HOUSE, 1, "Family"), (SUMMIT, 5, "Sage")):
        anchor = f"HorizonM85_{room}_Resident{index}::\n"
        bit = 199 if room == SUMMIT else 203
        replace_once(path / "horizon_m85_sinnoh.inc", anchor, anchor + story(bit) +
                     f"\tgoto_if_eq VAR_RESULT, TRUE, HorizonM94_{script}\n")
    rooms[ISLAND[0]]["object_events"].append(dict(object_event(8, 21, "SAILOR", PREFIX + "Return"),
                                                   movement_type="MOVEMENT_TYPE_FACE_LEFT"))
    rooms[CAVE[-1]]["bg_events"].append(sign(12, 15, PREFIX + "Shadow"))
    rooms[CAVE[0]]["object_events"].append(object_event(12, 15, "HORIZON_SPACE_RIFT", PREFIX + "Portal"))
    append(tree / "include/horizon_m85_sinnoh_objects.h",
           f"    case {map_id(HOUSE)}: return {len(rooms[HOUSE]['object_events'])};")
    rooms[HOUSE]["object_events"].append(dict(object_event(8, 3, "LITTLE_BOY", PREFIX + "Child"),
                                               movement_type="MOVEMENT_TYPE_FACE_UP"))
    for i, n in enumerate(CAVE[1:4], 1):
        rooms[n]["bg_events"].append(sign(12, 15, dialogue.message(PREFIX + f"Pillar{i}",
            f"Pillar {i} of 3. North or east takes you deeper. South or west leads back.", "SIGN")))
    text = {
        "LakeLocked": "The lake guardian waits for the crisis on Mt. Coronet to pass.",
        "Quiet": "Only your reflection stares back.",
        "TempleLocked": "Candice admits only Sinnoh League Champions to the temple.",
        "Keeper": "Candice left her Ancient Key for you. It wakes the giant if the three golems are far away.",
        "Statue": "Regirock, Regice and Registeel can wake the statue, even from your PC. Or ask the keeper for Candice's key.",
        "Sage": "Ask Rowan in Sandgem for both Orbs. Dialga waits to the west and Palkia to the east.",
        "Orbs": "ROWAN: These Orbs belong together. Take them to the two rifts at Spear Pillar.",
        "Full": "Make room in your Bag, then speak to me again.",
        "Portal": "All four outer doors lead inside. Beyond this room, go north or east to advance. The mat leads outside. Enter the rift to the Distortion World?",
        "Shadow": "The stone reflects two shadows. Giratina waits on this side of the rift.",
        "ShadowGone": "One shadow remains. The other walks beside you now.",
        "Eldritch": "ELDRITCH: My boy can't wake up! A Lunar Wing might end his nightmare. Sail to Fullmoon Island with me?",
        "Return": "ELDRITCH: Ready to sail back to Canalave?",
        "Again": "ELDRITCH: Sail to Fullmoon Island? I can take you to Iron Island next.",
        "Wing": "A silver feather floats down. It's the Lunar Wing!",
        "WingFull": "Your Bag is full. Make room and ask Eldritch on the island for the wing.",
        "Home": "ELDRITCH: Take the wing to my house just west of the dock!",
        "Asleep": "Zzz... Dad... It's so dark...",
        "Morning": "I dreamed I was flying over the sea! Dad says I can go sailing again.",
        "Family": "He keeps calling for his dad in his sleep. Please help Eldritch find a Lunar Wing on Fullmoon Island.",
        "Wake": "The wing shines on the boy's pillow. He opens his eyes!\nDad? I dreamed we were sailing under a silver moon.",
        "Awake": "He's up before dawn again, watching his dad sail out of the harbor.",
    }
    for key, value in text.items():
        dialogue.text(PREFIX + key + "Text", value)


def install(tree, palette_budget):
    donor = morti._locate_morti_donor_repo(morti._REPO_ROOT)
    paths = ["data/layouts/layouts.json", "data/layouts/OldChateau_2F/map.bin",
             *(f"data/layouts/{n}" for n in MAPS), *(f"data/maps/{n}/map.json" for n in MAPS)]
    with tempfile.TemporaryDirectory(prefix="horizon-m94-") as work:
        archive = morti.extract_morti_archive(donor, morti.MORTI_COMMIT, Path(work), paths)
        return install_archived(tree, archive, palette_budget)


def install_archived(tree, donor, palette_budget):
    from .world_championship_m5 import replace_once, sign
    rooms = {n: read(tree / "data/maps" / header(n) / "map.json") for n in TOUCHED}
    register_flags(tree)
    from .sinnoh_m94b_battlezone import CHART as northeast
    install_chart(tree, CHART | northeast)
    install_layouts(tree, donor, rooms)
    connect(rooms)
    install_wild(tree)
    dialogue = Dialogue(tree)
    install_rifts(tree)
    install_quests(tree, rooms, dialogue)
    hooks = defaultdict(list)
    scripts = [Path(__file__).with_name("sinnoh_m94_quests.inc").read_text()]
    entries, pickups = {}, []
    for enc in ENCOUNTERS:
        n = enc.header.removeprefix("Sinnoh_")
        room = rooms[n]
        actors = room["object_events"]
        if n in LAKES:
            actor = actors[0]
            if actor["graphics_id"] != "OBJ_EVENT_GFX_" + enc.graphics or (actor["x"], actor["y"]) != enc.position:
                raise ValueError(f"{n}: missing guardian")
            actor["flag"] = enc.object_flag
            anchor = actor["script"] + "::\n"
            old = anchor + f"\tmsgbox {actor['script']}_Text, MSGBOX_SIGN\n\tend\n"
            replace_once(tree / "data/scripts/horizon_m85_sinnoh.inc", old, anchor + f"\tgoto {enc.script}\n")
            lid = 1
        elif n == TV:
            room["bg_events"].append(sign(*enc.position, enc.script))
            lid = None
        else:
            actors.append(dict(object_event(*enc.position, enc.graphics, enc.script), flag=enc.object_flag))
            lid = len(actors)
        entries[enc.name] = dict(map=room["id"], script=enc.script, position=enc.position, tier=enc.tier,
                                 local_id=lid, permanent_flag=enc.receipt, object_flag=enc.hide)
        hooks[n].append(enc.script + "_OnEntry")
        scripts.append(battle_script(enc, dialogue))
    for n, pos, item in PICKUPS:
        script = PREFIX + item
        flag = "FLAG_HORIZON_M94_" + item
        actors = rooms[n]["object_events"]
        actors.append(dict(object_event(*pos, "ITEM_BALL", script), flag=flag))
        scripts.append(f"{script}::\n\tfinditem ITEM_{item}\n\tend\n")
        pickups.append(dict(map=map_id(n), position=pos, local_id=len(actors), item=item, script=script,
                            flag=next(k for k, v in FLAGS.items() if v == flag)))
    for n, room in rooms.items():
        folder = tree / "data/maps" / header(n)
        folder.mkdir(parents=True, exist_ok=True)
        write_json(folder / "map.json", room)
        if n in MAPS:
            (folder / "scripts.inc").write_text(header(n) + "_MapScripts::\n\t.byte 0\n")
        if hooks[n]:
            add_transition(folder / "scripts.inc", header(n), hooks[n], milestone="M94")
    target = "data/scripts/horizon_m94_sinnoh.inc"
    (tree / target).write_text("\t.ifdef HorizonM5Enabled\n" + "\n".join(scripts + dialogue.scripts) + "\n\t.endif\n")
    append(tree / "data/event_scripts.s", "\t.ifdef HorizonM5Enabled\n" + "\n".join(
        f'\t.include "data/maps/{header(n)}/scripts.inc"' for n in MAPS) + f'\n\t.include "{target}"\n\t.endif')
    palettes = palette_budget(tree, rooms)
    if max(palettes.values()) > 14:
        raise ValueError("M9.4a exceeds 14 OBJ palettes")
    return dict(map_count=len(MAPS), maps={map_id(n): FIRST_MAP+i for i, n in enumerate(MAPS)},
                touched=[map_id(n) for n in TOUCHED], morti_commit=morti.MORTI_COMMIT,
                warp_count=sum(len(rooms[n]["warp_events"]) for n in MAPS) + 2, flag_ids=list(FLAGS),
                encounters=entries, pickups=pickups, obj_palettes=palettes,
                text_labels=sorted(dialogue.texts), max_line_px=dialogue.max_width)

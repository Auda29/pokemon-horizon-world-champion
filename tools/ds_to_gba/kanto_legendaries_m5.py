"""M5 integration for the Kanto static encounters on existing linked maps."""

from dataclasses import dataclass
from pathlib import Path
import re
import struct

from .kanto_living_m5 import Dialogue, check_flag_references, flag_values
from .m3 import object_event
from .pilot import append, write_json
from .sinnoh_polish_m5 import read


@dataclass(frozen=True)
class Encounter:
    name: str
    header: str
    position: tuple[int, int]
    graphics: str
    receipt: int
    hide: int
    intro: str
    withdrawal: str = ""
    tier: tuple[int, int, int] = (50, 3, 82)

    @property
    def script(self):
        return "HorizonM91_" + self.name

    @property
    def species(self):
        return self.name.rstrip("12").upper()

    @property
    def permanent_flag(self):
        kind = "CAUGHT" if self.withdrawal else "CLEARED"
        return f"FLAG_HORIZON_{self.name.upper()}_{kind}"

    @property
    def object_flag(self):
        return f"FLAG_TEMP_{self.hide:X}" if self.hide else self.permanent_flag


ENCOUNTERS = (
    Encounter("Mewtwo", "CeruleanCave_B1F_Frlg", (7, 12), "SPECIES(MEWTWO)", 0x4BC, 0xC,
              "The cavern falls silent.\nMEWTWO meets your gaze.",
              "MEWTWO recedes into the cavern.\nIt may return on your next visit.", (70, 10, 88)),
    Encounter("Articuno", "SeafoamIslands_B4F_Frlg", (9, 2), "SPECIES(ARTICUNO)", 0x4BD, 8,
              "Frost gathers on the still water.\nARTICUNO spreads its wings.",
              "ARTICUNO slips into the mist.\nIt may return on your next visit."),
    Encounter("Zapdos", "PowerPlant_Frlg", (5, 11), "SPECIES(ZAPDOS)", 0x4BE, 0xA,
              "Sparks jump between the cables.\nZAPDOS turns toward you.",
              "ZAPDOS vanishes in a flash.\nIt may return on your next visit."),
    Encounter("Moltres", "Johto_VictoryRoad_2F", (6, 10), "SPECIES(MOLTRES)", 0x4BF, 0xB,
              "Heat shimmers against the stone.\nMOLTRES unfurls its wings.",
              "MOLTRES lifts into the shadows.\nIt may return on your next visit."),
    Encounter("Electrode1", "PowerPlant_Frlg", (36, 5), "ITEM_BALL", 0x4FF, 0,
              "The item ball starts to rattle.\nIt's an ELECTRODE!", tier=(30, 0, 65)),
    Encounter("Electrode2", "PowerPlant_Frlg", (30, 38), "ITEM_BALL", 0x468, 0,
              "The item ball starts to rattle.\nIt's an ELECTRODE!", tier=(30, 0, 65)),
)

DUNGEONS = tuple("MAP_" + name for name in (
    "CERULEAN_CAVE_1F", "CERULEAN_CAVE_2F", "CERULEAN_CAVE_B1F",
    "SEAFOAM_ISLANDS_1F", "SEAFOAM_ISLANDS_B1F", "SEAFOAM_ISLANDS_B2F",
    "SEAFOAM_ISLANDS_B3F", "SEAFOAM_ISLANDS_B4F", "POWER_PLANT",
    "JOHTO_VICTORY_ROAD_1F", "JOHTO_VICTORY_ROAD_2F", "JOHTO_VICTORY_ROAD_3F",
))

CERULEAN_WILD = {
    "MAP_CERULEAN_CAVE_1F": ("LOUDRED", "BRONZONG"),
    "MAP_CERULEAN_CAVE_2F": ("MAWILE", "PROBOPASS"),
    "MAP_CERULEAN_CAVE_B1F": ("SABLEYE", "DRAPION"),
}

HINTS = (
    ("horizon_kanto_campaign", "HorizonKanto_Text_CaveGuardOpen",
     "GUARD: Sixteen. Keep to dry stone.\nIf the cave goes quiet, slow down.\n"
     "One climber swears MEWTWO was\nwatching from the deepest ledge."),
    ("horizon_m83_kanto", "HorizonM83_SEAFOAM_ISLANDS_B4F_Resident5_Text",
     "Watch the current outside the Gym.\nTwo boulders might slow it down.\n"
     "They say ARTICUNO roosts above\nthe water on the north side."),
    ("horizon_m83_kanto", "HorizonM83_POWER_PLANT_Resident2_BackupText",
     "We're on backup power until someone\nbrings back the stolen Machine Part.\n"
     "We still see flashes down the hall.\nA coworker thinks it's ZAPDOS."),
    ("horizon_m83_kanto", "HorizonM83_POWER_PLANT_Resident2_Repaired_Text",
     "The generator's humming again.\nLavender can go back on the air.\n"
     "That flash down the hall, though?\nThat's got to be ZAPDOS."),
    ("horizon_m83_kanto", "HorizonM83_ROUTE23_Resident2_Text",
     "Have what you need for the climb.\nThe stone gets warm on the next floor.\n"
     "Some people blame MOLTRES."),
)


def register_flags(tree):
    """Reject live aliases and any existing named or raw flag use before claiming slots."""
    header = tree / "include/constants/flags.h"
    original = header.read_text()
    slots = {f"FLAG_UNUSED_0x{enc.receipt:X}": enc.receipt for enc in ENCOUNTERS}
    slots.update({enc.object_flag: enc.hide for enc in ENCOUNTERS if enc.hide})
    definitions = flag_values(tree)
    owners = {number: [name for name in definitions[number] if name.startswith("FLAG_")] for number in slots.values()}
    for name, number in slots.items():
        if owners[number] != [name]:
            raise ValueError(f"{name} has conflicting owners at {number:#x}: {owners[number]}")
    check_flag_references(tree, owners, slots.values())

    for enc in ENCOUNTERS:
        unused = f"FLAG_UNUSED_0x{enc.receipt:X}"
        replacement = (f"#ifdef HORIZON_M5_WORLD\n#define {enc.permanent_flag} 0x{enc.receipt:X}\n"
                       f"#else\n#define {unused} 0x{enc.receipt:X}\n#endif")
        original, count = re.subn(rf"^#define {unused}\b[^\n]*", replacement, original, flags=re.M)
        if count != 1:
            raise ValueError(f"Missing flag allocation for {enc.name}")
    header.write_text(original)


def enrich_cerulean_encounters(tree):
    path = tree / "src/data/wild_encounters.json"
    data = read(path)
    remaining = set(CERULEAN_WILD)
    for group in data["wild_encounter_groups"]:
        for row in group.get("encounters", ()):
            if row.get("map") not in remaining:
                continue
            slots = row["land_mons"]["mons"]
            # Keep each slot's existing level and encounter rate.
            slots[5]["species"], slots[10]["species"] = (
                "SPECIES_" + species for species in CERULEAN_WILD[row["map"]]
            )
            remaining.remove(row["map"])
    if remaining:
        raise ValueError(f"Cerulean Cave is missing wild encounters: {sorted(remaining)}")
    write_json(path, data)


def install(tree, palette_budget):
    register_flags(tree)
    enrich_cerulean_encounters(tree)
    dialogue = Dialogue(tree)
    scripts = []
    maps = {}
    transitions = {}
    entries = {}
    layouts = {row["id"]: row for row in read(tree / "data/layouts/layouts.json")["layouts"]}
    for enc in ENCOUNTERS:
        directory = tree / "data/maps" / enc.header
        data = maps.setdefault(enc.header, read(directory / "map.json"))
        layout = layouts[data["layout"]]
        x, y = enc.position
        blocks = (tree / layout["blockdata_filepath"]).read_bytes()
        block, = struct.unpack_from("<H", blocks, 2 * (y * int(layout["width"]) + x))
        if block & 0xC00 or any((event["x"], event["y"]) == enc.position
                                for kind in ("object_events", "warp_events", "coord_events", "bg_events")
                                for event in data[kind]):
            raise ValueError(f"{enc.name} has an obstructed perch in {enc.header}")
        obj = object_event(x, y, enc.graphics, enc.script)
        data["object_events"].append(dict(obj, elevation=block >> 12, flag=enc.object_flag))
        entries[enc.name] = dict(map=data["id"], script=enc.script, species=enc.species,
                                 position=enc.position, local_id=len(data["object_events"]),
                                 graphics_id=obj["graphics_id"], permanent_flag=enc.receipt,
                                 object_flag=enc.hide or enc.receipt, tier=enc.tier)

        if enc.withdrawal:
            params = (enc.script, "SPECIES_" + enc.species, *enc.tier, enc.permanent_flag, enc.object_flag)
            scripts.append("\thorizon_legendary " + ", ".join(map(str, params)))
            dialogue.text(enc.script + "_Intro", enc.intro)
            dialogue.text(enc.script + "_Withdrawal", enc.withdrawal)
            transitions[enc.header] = enc.script + "_OnEntry"
        else:
            scripts.append(f"\thorizon_electrode {enc.script}")

    dialogue.text("HorizonM91_Electrode_Intro", ENCOUNTERS[-1].intro)
    for header, data in maps.items():
        directory = tree / "data/maps" / header
        write_json(directory / "map.json", data)
        path = directory / "scripts.inc"
        body = path.read_text()
        # Drop the inactive donor encounter labels while preserving live puzzle code.
        cut = re.search(r"^\w+_OnResume::\n\tend\n", body, re.M)
        if cut:
            body = body[:cut.start()]
        transition = transitions[header]
        if header == "SeafoamIslands_B4F_Frlg":
            target = f"{header}_MapScripts_Seafoam:\n"
            if target not in body:
                raise ValueError("Seafoam current transition changed")
            body = body.replace(target, target + f"\tcall {transition}\n", 1)
        else:
            target = f"{header}_MapScripts::\n\t.byte 0"
            hook = f"{header}_M91Transition"
            if target not in body:
                raise ValueError(f"Map transition changed for {header}")
            body = body.replace(target, f"{header}_MapScripts::\n"
                                f"\tmap_script MAP_SCRIPT_ON_TRANSITION, {hook}\n\t.byte 0", 1)
            body += f"\n{hook}:\n\tcall {transition}\n\tend\n"
        path.write_text(body)

    # Keep the older M8 append boundary and extend it for new M9.1 actors.
    append_headers = (tree / "include/horizon_m83_kanto_objects.h", tree / "include/horizon_m84_johto_objects.h")
    for data in maps.values():
        map_id = data["id"]
        added = sum(row["map"] == map_id for row in entries.values())
        first = len(data["object_events"]) - added
        path = append_headers[1 if map_id.startswith("MAP_JOHTO_") else 0]
        body = path.read_text()
        old_case = re.search(rf"^    case {map_id}: return (.+);$", body, re.M)
        if old_case:
            previous = old_case[1]
            if previous.startswith("count - "):
                first -= int(previous.split()[-1])
            else:
                first = min(first, int(previous))
            path.write_text(body[:old_case.start()] + f"    case {map_id}: return {first};" + body[old_case.end():])
        else:
            append(path, f"    case {map_id}: return {first};")

    for filename, label, value in HINTS:
        dialogue.text(label, value)
        replacement = dialogue.scripts.pop()
        path = tree / "data/scripts" / (filename + ".inc")
        body, count = re.subn(rf'^{label}::\n\t.string "[^\n]*"', lambda _: replacement, path.read_text(), flags=re.M)
        if count != 1:
            raise ValueError(f"Missing hint text {label}")
        path.write_text(body)

    target = tree / "data/scripts/horizon_legendary_m5.inc"
    target.write_text(Path(__file__).with_name("legendary_m5.inc").read_text())
    append(tree / "data/scripts/horizon_m91_kanto.inc",
           "\t.ifdef HorizonM5Enabled\n" + "\n".join(scripts + dialogue.scripts) + "\n\t.endif")
    path = tree / "data/event_scripts.s"
    body = path.read_text()
    path.write_text(body.replace("gStdScripts_End::\n", 'gStdScripts_End::\n'
                                '\t.include "data/scripts/horizon_legendary_m5.inc"\n', 1))
    append(path, '\t.include "data/scripts/horizon_m91_kanto.inc"')
    append(tree / "data/specials.inc", """\t.ifdef HorizonM5Enabled
\tdef_special HorizonM5_PrepareLegendaryBattle
\tdef_special BattleSetup_StartScriptedWildBattle, waitstate=1
\t.endif""")

    palettes = palette_budget(tree, maps)
    if max(palettes.values()) > 14:
        raise ValueError("M9.1 encounter maps exceed the OBJ palette budget")
    return dict(encounters=entries, obj_palettes=palettes, text_labels=sorted(dialogue.texts),
                max_line_px=dialogue.max_width, wild_maps=DUNGEONS)

#!/usr/bin/env python3
"""Audit M5 gates and exercise them with live mGBA controller input.

Run with --bundle pointing at the clean M5 receipt directory. Checkpoints
stage map position, party and progress. Movement, conversations, door checks,
actor paths and battle entry run on the linked cartridge.
"""

import argparse
import json
from pathlib import Path
import struct

from ds_to_gba.johto_m84b_dialogue import GATE_NOTICES as JOHTO_NOTICES
from ds_to_gba.sinnoh_story_m5 import GATE_NOTICES as SINNOH_NOTICES
from gba_m3_verify import A, DOWN, HOENN, JOHTO, KANTO, LEFT, PROFESSORS, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import DIRECTIONS, symbols
from gba_m5_verify import dialogue_lines, live_object, require
from gba_m8_verify import OpeningGame, no_fade, picture
from gba_m83_verify import ROM_START
from gba_m86_verify import cartridge, script_text
from gba_m9_verify import load_bundle
from gba_m102_verify import audit as audit_world


K = "HorizonKanto_Text_"
J = "HorizonM84b_Text_"
S = "HorizonSinnoh_Gate"
H = "HorizonM103_"
VIRIDIAN = "MAP_VIRIDIAN_CITY"
GATEHOUSE = "MAP_JOHTO_VICTORY_ROAD_GATEHOUSE"
SILVER = "MAP_KANTO_ROUTE28_LINK"
CHERRY = "MAP_JOHTO_CHERRYGROVE_CITY"
ROUTE101 = "MAP_ROUTE101"
RESCUE = "Route101_Text_DontLeaveMe"
SKY = "SkyPillar_Outside_Text_DoorIsClosed"
SIGN = "HorizonM83_VIRIDIAN_CITY_Sign5"
OUT = Path(__file__).resolve().parents[1] / ".local/artifacts/m10_3/m103"


def audit(rom, receipt, ids, maps):
    # Reuse the complete map walk, including flag ownership, palette
    # accounting, non-animated doors and the pinned topology digest.
    world = audit_world(rom, receipt, ids, maps)
    require((world["doors"]["maps"], world["doors"]["warp_records"]) == (1338, 3827),
            "World map or warp count changed")
    labels = {K + name for name in (
        "BlueLocked", "BlueBoulder", "BlueMore", "BlueInside", "CutDoor", "PosterDoor", "SilphDoor",
        "SaffronDoor", "SnorlaxAsleep", "SnorlaxDoor", "CaveDoor", "CaveGuard", "BorderRefusal", "KantoEntry", "JohtoEntry",
        "SilverBoth", "SilverJohto", "SilverKanto", "SilverLeague")}
    labels.update(J + name for name in JOHTO_NOTICES)
    labels.update(J + name + "Door" for name in ("Will", "Koga", "Bruno", "Karen", "Lance"))
    labels.update(J + name for name in ("BadgeGuard", "SilverGuard", "LeagueGuard", "SilverClear",
                                       "IndigoClear", "BadgeClear"))
    labels.update(J + f"{region}Need{n}" for region in ("Johto", "Kanto") for n in range(1, 9))
    labels.update(S + name + "Text" for name in SINNOH_NOTICES)
    labels.update("HorizonM83_VIRIDIAN_CITY_" + name + "_Text" for name in ("Resident2", "Sign2", "Sign5"))
    labels.update(name for name in ids if name.startswith(H) and name.endswith("Text"))
    labels.update((RESCUE, SKY, "HorizonM4_Text_LeagueFrontier", "HorizonM4_Text_StoryGate",
                   "HorizonM2b_Text_ReturnToElm"))
    start = ids["gFontNormalLatinGlyphWidths"] - ROM_START
    font = maps.rom[start:start + 256]
    measured = {}
    for label in sorted(labels):
        data = script_text(maps.rom, ids[label])
        require(not {0xfc, 0xfd}.intersection(data), f"Unmeasured dialogue control in {label}")
        widths = [sum(font[c] for c in line) for line in dialogue_lines(data)]
        require(0 < min(widths) <= max(widths) <= 208, f"{label} overflow: {widths}")
        measured[label] = widths
    op, target = struct.unpack_from("<BI", maps.rom, ids[SIGN] - ROM_START)
    require(op == ids["SCR_OP_GOTO"] and target == ids["HorizonKanto_BlueDoor"], "A uses another notice")
    exits = {(x, y) for x, y, _, var, state in maps.rows(ROUTE101)[2] if var == 0x4060 and state == 2}
    require(exits == {(10, 18), (11, 18), (7, 13)} | {(6, y) for y in range(15, 19)}, "Birch exits changed")
    result = dict(world=world, labels=len(labels), lines=sum(map(len, measured.values())),
                  peak_px=max(map(max, measured.values())), widths=measured)
    print(f"PASS {len(labels)} gate texts, {result['lines']} lines, peak {result['peak_px']}px")
    return result


class Gates(OpeningGame):
    def begin(self, home):
        self.new_game(home)
        self.at(PROFESSORS[home])
        self.starter_menu(home, 0)
        self.gba.step(30)

    def place(self, room, x, y, facing=DOWN, *, variables=(), flags=(), clear=()):
        """Only stage location, story progress and initial heading."""
        setup = b"".join(struct.pack("<BHH", self.symbols["SCR_OP_SETVAR"], var, value)
                         for var, value in variables)
        for opcode, bits in (("SCR_OP_SETFLAG", flags), ("SCR_OP_CLEARFLAG", clear)):
            setup += b"".join(struct.pack("<BH", self.symbols[opcode], bit) for bit in bits)
        self.warp(room, x, y, setup)
        self.wait(lambda: self.field_control() and no_fade(self), room, 300)
        self.gba.step(25)
        move = {UP: "Up", DOWN: "Down", LEFT: "Left", RIGHT: "Right"}[facing]
        ids = self.symbols
        self.run_fixture(struct.pack("<BBHIBHB", ids["SCR_OP_LOCKALL"], ids["SCR_OP_APPLYMOVEMENT"], 255,
                                     ids["Common_Movement_Face" + move], ids["SCR_OP_WAITMOVEMENT"], 255,
                                     ids["SCR_OP_RELEASEALL"]))
        self.gba.step(8)
        state = self.field_state()
        require(state["position"] == (x, y) and state["facing"] == DIRECTIONS[facing],
                f"{room} failed initial facing: {state}")
        require(not self.map_entry((x, y)) & 0xC00, f"{room}: solid approach at {(x, y)}")

    def check_actor(self, local_id, direction, position=None):
        actor = live_object(self, local_id)
        require(actor and actor[24] & 15 == DIRECTIONS[direction], f"Actor {local_id} facing at {self.tile()}")
        if position is not None:
            require(self.object_tile(local_id) == position, f"Actor {local_id} stopped at {self.object_tile(local_id)}")

    def show(self, slug, label, key, *, face=None, actor=None, position=None, end=None,
             hold=False, before=False, leave_open=False):
        """Hold the real input through the first printer frame. Read every page,
        including scrolling lines, and require the complete linked literal."""
        start = self.field_state()
        position = position or start["position"]
        face = face or key
        expected = DIRECTIONS[face]
        held = key if hold else 0
        base = self.symbols["gStringVar4"]
        turned = None
        for frame in range(300):
            self.gba.step(keys=key)
            now = self.field_state()
            if now["facing"] == expected and now["position"] == position:
                if turned is None:
                    turned = frame
                if before and frame == turned + 2:
                    picture(self.shot, self.out, slug + "-turned")
            else:
                turned = None
            if self.task("Task_DrawFieldMessage") is not None:
                break
        else:
            raise ValueError(f"{slug} no dialogue: {self.field_state()}")
        require(turned is not None and (not before or frame - turned >= 3),
                f"{slug} text before turn: {now}, turned={turned}, frame={frame}")
        require(self.literal_message_is(label), f"{slug} did not display {label}")
        require(now["object_position"] == position and now["map_id"] == start["map_id"], f"{slug}: moved")
        if actor:
            self.check_actor(*actor)
        text = self.gba.read(base, 1000).split(b"\xff", 1)[0]
        pages = [i + 1 for i, char in enumerate(text) if char in (0xFA, 0xFB)]
        for page, offset in enumerate(pages + [None], 1):
            for _ in range(600):
                printer = self.read("sFirstTextPrinter")
                if offset is None:
                    if self.task("Task_DrawFieldMessage") is None:
                        break
                elif printer and self.gba.read32(self.gba.core, printer) == base + offset:
                    break
                self.gba.step(keys=held)
            else:
                raise ValueError(f"{slug} stalled on page {page}")
            self.gba.step(3, held)
            require(not self.field_control() and self.field_state()["facing"] == expected, f"{slug} lost facing")
            picture(self.shot, self.out, f"{slug}-{page}")
            if offset is not None:
                self.gba.step(2, A | held)
                self.gba.step(2, held)
        if not leave_open:
            self.gba.step(2, A | held)
            for _ in range(180):
                if self.field_control():
                    break
                self.gba.step(keys=held)
            require(self.field_control(), f"{slug} did not return control")
            for _ in range(90 if hold else 8):
                self.gba.step(keys=held)
                require(self.field_control() and self.tile() == (end or position), f"{slug} repeated or moved")
            if hold:
                picture(self.shot, self.out, slug + "-held")
            self.gba.step(5)
        self.results.append(dict(case=slug, text=label, start=start, at_text=now, pages=len(pages) + 1,
                                 held_frames=90 if hold else 0, facing_frame=turned, text_frame=frame))
        print("PASS", slug, flush=True)

    def gate(self, slug, room, x, y, label, key=UP, **kwargs):
        self.place(room, x, y, kwargs["face"] if key == A else LEFT if key == DOWN else DOWN)
        self.show(slug, label, key, **kwargs)


def kanto(g):
    g.begin(KANTO)
    for name, direction in (("east", RIGHT), ("west", LEFT), ("south", DOWN), ("north", UP)):
        g.place(VIRIDIAN, 36, 11, direction)
        picture(g.shot, g.out, f"viridian-{name}-start")
        g.show("viridian-" + name, K + "BlueLocked", UP, hold=True, before=True)
    # Release and press again without reloading the map.
    g.show("viridian-rearmed", K + "BlueLocked", UP)
    g.show("viridian-a", K + "BlueLocked", A, face=UP)
    g.grant_campaign_badges(KANTO, 1)
    g.show("viridian-boulder", K + "BlueBoulder", UP)
    g.show("viridian-boulder-a", K + "BlueBoulder", A, face=UP)
    g.grant_campaign_badges(KANTO, 6)
    g.show("viridian-six", K + "BlueMore", UP)
    g.grant_campaign_badges(KANTO, 7)
    g.show("viridian-open-a", SIGN + "_Text", A, face=UP)
    g.gba.step(20, UP)
    g.wait(lambda: g.map_is(VIRIDIAN + "_GYM") and g.field_control() and no_fade(g), "Blue opens", 600)
    picture(g.shot, g.out, "viridian-open")
    g.grant_campaign_badges(KANTO, 0)
    g.gate("viridian-sign", VIRIDIAN, 32, 11, "HorizonM83_VIRIDIAN_CITY_Sign2_Text", A, face=UP)
    g.place(VIRIDIAN, 35, 11, LEFT)
    g.show("viridian-neighbor", "HorizonM83_VIRIDIAN_CITY_Resident2_Text", A, face=LEFT, actor=(2, RIGHT))
    for slug, room, x, y, key, text in (
        ("vermilion", "VERMILION_CITY", 14, 26, UP, "CutDoor"),
        ("celadon", "CELADON_CITY_GAME_CORNER", 14, 2, RIGHT, "PosterDoor"),
        ("silph", "SAFFRON_CITY", 33, 31, UP, "SilphDoor"),
        ("saffron", "SAFFRON_CITY", 46, 13, UP, "SaffronDoor"),
        ("indigo", "JOHTO_INDIGO_PLATEAU", 10, 18, DOWN, "BorderRefusal"),
        ("route23", "JOHTO_VICTORY_ROAD_GATEHOUSE", 21, 8, DOWN, "BorderRefusal"),
        ("johto-entry", "JOHTO_VICTORY_ROAD_GATEHOUSE", 11, 18, DOWN, "JohtoEntry"),
    ):
        g.gate(slug, "MAP_" + room, x, y, K + text, key, hold=True)
    g.gate("snorlax", "MAP_ROUTE11", 6, 9, K + "SnorlaxAsleep", A, face=UP)
    # The south door's only approach is occupied until Snorlax moves.
    # Hide the actor alone to test the independent story check behind it.
    g.place("MAP_ROUTE11", 6, 8, flags=(0x4CF,))
    g.show("diglett", K + "SnorlaxDoor", UP)
    g.grant_campaign_badges(HOENN, 8)
    g.grant_campaign_badges(SINNOH, 7)
    g.gate("cerulean-fifteen", "MAP_CERULEAN_CITY", 1, 13, K + "CaveGuard", face=RIGHT, actor=(7, LEFT))
    g.grant_campaign_badges(SINNOH, 8)
    g.gba.step(20, UP)
    g.wait(lambda: g.map_is("MAP_CERULEAN_CAVE_1F") and g.field_control() and no_fade(g), "16 badges", 600)
    picture(g.shot, g.out, "cerulean-sixteen")
    for k, j, suffix in ((0, 0, "Both"), (8, 0, "Johto"), (0, 8, "Kanto"), (8, 8, "League")):
        g.grant_campaign_badges(KANTO, k)
        g.grant_campaign_badges(JOHTO, j)
        g.gate("silver-" + suffix.lower(), SILVER, 1, 22, K + "Silver" + suffix, LEFT, hold=True)
    for region in (JOHTO, KANTO, SINNOH, HOENN):
        g.grant_campaign_badges(region, 0)


def johto(g):
    for room, x, y, stages in (
        ("AZALEA_TOWN", 23, 25, [(None, "Bugsy")]),
        ("ECRUTEAK_CITY", 20, 49, [(None, "Morty"), (200, "Beasts")]),
        ("OLIVINE_CITY", 11, 28, [(None, "Jasmine"), (203, "Remedy"), (204, "Amphy")]),
        ("MAHOGANY_TOWN", 10, 20, [(None, "Pryce"), (206, "Petrel"), (207, "Ariana"), (208, "Signal")]),
    ):
        for bit, stage in stages:
            if bit:
                g.campaign_flag(JOHTO, bit, True)
            g.gate(stage.lower(), "MAP_JOHTO_" + room, x, y, J + stage + "Door")
    g.campaign_flag(JOHTO, 206, False)
    g.gate("ilex-tree", "MAP_JOHTO_ILEX_FOREST", 32, 41, J + "IlexDoor", A, face=UP)
    g.gate("sudowoodo-tree", "MAP_JOHTO_ROUTE36", 39, 20, J + "TreeDoor", A, face=UP)
    for slug, room, x, y, key, label in (
        ("ilex", "ILEX_FOREST", 19, 14, UP, "Ilex"),
        ("sudowoodo", "ROUTE36", 35, 0, UP, "Tree"),
        ("hq", "MAHOGANY_TOWN_MART", 8, 5, UP, "Lake"),
        ("tower", "GOLDENROD_CITY", 16, 23, UP, "Radio"),
        ("den", "BLACKTHORN_CITY", 26, 13, UP, "Den"),
    ):
        g.gate(slug, "MAP_JOHTO_" + room, x, y, J + label + "Door", key)
    g.campaign_flag(JOHTO, 198, True)
    g.gate("bottle", "MAP_JOHTO_ROUTE36", 35, 0, J + "BottleDoor")
    g.grant_campaign_badges(JOHTO, 7)
    g.campaign_flag(JOHTO, 209, True)
    g.gate("route44", "MAP_JOHTO_MAHOGANY_TOWN", 43, 12, J + "IceDoor", RIGHT, hold=True)
    g.gate("ice-path", "MAP_JOHTO_ROUTE44", 68, 13, J + "IceDoor")
    g.gate("victory-road", GATEHOUSE, 10, 2, K + "BorderRefusal")
    g.gate("will-entry", "MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F", 32, 3, K + "BorderRefusal")
    g.grant_campaign_badges(KANTO, 5)
    for lid, x, y, direction, other, texts in (
        (1, 9, 15, UP, DOWN, (J + "BadgeGuard", J + "JohtoNeed1", J + "KantoNeed3")),
        (2, 10, 6, LEFT, RIGHT, (J + "SilverGuard", K + "SilverBoth")),
        (3, 11, 6, RIGHT, LEFT, (J + "LeagueGuard",)),
    ):
        g.place(GATEHOUSE, x, y, direction)
        for i, label in enumerate(texts, 1):
            g.show(f"guard-{lid}-{i}", label, A, face=direction, actor=(lid, other), leave_open=i < len(texts))
    g.grant_campaign_badges(JOHTO, 8)
    g.gate("guard-clear", GATEHOUSE, 9, 15, J + "BadgeClear", A, face=UP, actor=(1, DOWN))
    for leader in ("Will", "Koga", "Bruno", "Karen", "Lance"):
        g.gate("indigo-" + leader.lower(), f"MAP_JOHTO_INDIGO_PLATEAU_{leader.upper()}_ROOM",
               6, 3, J + leader + "Door")


def sinnoh(g):
    for slug, room, x, y, key, label in (
        ("route204", "JUBILIFE_CITY", 49, 0, UP, "Jubilife"),
        ("windworks", "VALLEY_WINDWORKS_OUTSIDE", 21, 80, UP, "Works"),
        ("forest-south", "ROUTE_205_SOUTH", 14, 13, UP, "Mars"),
        ("forest-bypass", "ROUTE_205_SOUTH", 22, 0, UP, "Mars"),
        ("forest-north", "ETERNA_FOREST", 69, 26, RIGHT, "Cheryl"),
        ("cycling-north", "ROUTE_206_CYCLING_ROAD_NORTH_GATE", 4, 8, DOWN, "Bike"),
        ("cycling-south", "ROUTE_206_CYCLING_ROAD_SOUTH_GATE", 4, 2, UP, "Bike"),
        ("charm", "ROUTE_210_SOUTH", 26, 0, UP, "Charm"),
        ("depot", "VEILSTONE_CITY_GALACTIC_WAREHOUSE", 14, 3, UP, "Depot"),
        ("galactic", "GALACTIC_HQ_1F", 6, 3, UP, "Galactic"),
        ("control", "GALACTIC_HQ_LABORATORY", 37, 4, UP, "Control"),
        ("spear", "MT_CORONET_6F", 6, 4, UP, "Trio"),
        ("rift", "SPEAR_PILLAR_DISTORTED", 14, 16, UP, "Summit"),
        ("giratina", "DISTORTION_WORLD_GIRATINA_ROOM", 12, 5, UP, "Giratina"),
        ("spring", "SENDOFF_SPRING", 4, 48, DOWN, "Spring"),
        ("rowan", "VALOR_LAKEFRONT", 55, 39, RIGHT, "Rowan"),
        ("league-badges", "POKEMON_LEAGUE", 21, 59, UP, "Refusal"),
    ):
        # Valor advice is progress-specific since M13.1. The Rowan notice
        # follows Cynthia at Sendoff Spring, before the lab debrief.
        if slug == "rowan":
            g.campaign_flag(SINNOH, 198, True)
        g.gate("sinnoh-" + slug, "MAP_SINNOH_" + room, x, y, S + label + "Text", key)
    for bits, label in (((175,), "Boulders"), ((192, 193, 194), "Cyrus"), ((195,), "Cynthia")):
        for bit in bits:
            g.campaign_flag(SINNOH, bit, True)
        g.gate("distortion-" + label.lower(), "MAP_SINNOH_DISTORTION_WORLD_B7F", 12, 5, S + label + "Text")
    g.grant_campaign_badges(SINNOH, 8)
    g.gate("sinnoh-run", "MAP_SINNOH_POKEMON_LEAGUE_NORTH_POKECENTER_1F", 9, 2, S + "LeagueRunText")
    g.place("MAP_SINNOH_POKEMON_LEAGUE_AARON_ROOM", 6, 3, LEFT, variables=((0x40DC, 0x100),))
    g.show("sinnoh-next", S + "NextAaronText", UP)
    g.gate("sinnoh-hall", "MAP_SINNOH_POKEMON_LEAGUE_CHAMPION_ROOM", 6, 3, S + "HallText")


def hoenn(g):
    for x, y, start, key, face, end in (
        (10, 18, (10, 17), DOWN, UP, (10, 17)), (11, 18, (11, 17), DOWN, UP, (11, 17)),
        *((6, y, (7, y), LEFT, UP, (7, y)) for y in range(15, 18)),
        (6, 18, (6, 17), DOWN, UP, (7, 17)), (7, 13, (6, 13), RIGHT, DOWN, (6, 13)),
    ):
        g.place(ROUTE101, *start, key, variables=((0x4060, 2),), clear=(0x2BC, 0x2D0, 0x2EE))
        # Restore the positions after the chase. The map templates contain
        # the initial positions from before Birch runs around the satchel.
        g.run_fixture(b"".join(struct.pack("<BHHH", g.symbols["SCR_OP_SETOBJECTXY"], actor, col, 13)
                               for actor, col in ((2, 4), (4, 5))))
        require(g.object_tile(3) == (7, 14), "Birch's satchel is missing")
        g.show(f"birch-{x}-{y}", RESCUE, key, position=start if (x, y) == (6, 18) else (x, y),
               end=end, face=face, hold=True)
    city = "MAP_SOOTOPOLIS_CITY"
    for state, name, flags in ((0, "Cavern", ()), (2, "Origin", (0x81,)),
                               (4, "Pillar", (0x81, 0x137)), (5, "Return", (0x81, 0x137))):
        g.place(city, 31, 33, RIGHT, variables=((0x405E, state),), clear=(0x9E,), flags=flags)
        g.show("sootopolis-" + name.lower(), H + "Gym" + name + "Text", UP, hold=True)
        g.show("sootopolis-a-" + name.lower(), H + "Gym" + name + "Text", A, face=UP)
    g.place(city, 9, 18, UP, variables=((0x405E, 2),))
    g.show("sootopolis-house", "SootopolisCity_Text_DoorIsClosed", A, face=UP)
    g.grant_campaign_badges(HOENN, 7)
    league = "MAP_EVER_GRANDE_CITY_POKEMON_LEAGUE_1F"
    notice = "HorizonM4_Text_LeagueFrontier"
    g.gate("ever-grande", "MAP_EVER_GRANDE_CITY", 18, 42, notice, hold=True)
    for x, lid, side, facing, other in ((9, 3, 8, LEFT, RIGHT), (10, 4, 11, RIGHT, LEFT)):
        # FLAG_ENTERED_ELITE_FOUR moves both guards away from the door.
        # An imported save may already have the flag but lack the badges.
        g.place(league, x, 3, LEFT, clear=(0x107,))
        g.show(f"ever-grande-guard-{x}", notice, UP, actor=(lid, DOWN, (x, 2)), hold=True)
        g.show(f"ever-grande-talk-{x}", notice, A, face=UP, actor=(lid, DOWN, (x, 2)))
        g.place(league, x, 2, DOWN, flags=(0x107,))
        g.show(f"ever-grande-door-{x}", notice, UP, face=facing, actor=(lid, other, (side, 2)))
    g.grant_campaign_badges(HOENN, 8)
    g.place("MAP_EVER_GRANDE_CITY", 18, 42, UP)
    g.gba.step(20, UP)
    g.wait(lambda: g.map_is("MAP_VICTORY_ROAD_1F") and g.field_control() and no_fade(g), "Ever Grande opens", 600)
    picture(g.shot, g.out, "ever-grande-open")
    for side in ("NORTH", "SOUTH"):
        room = "MAP_ROUTE110_SEASIDE_CYCLING_ROAD_" + side + "_ENTRANCE"
        g.place(room, 6, 4, RIGHT)
        for attempt in (1, 2):
            g.show(f"cycling-{side.lower()}-{attempt}", H + "CycleText", RIGHT, face=UP, position=(7, 4),
                   actor=(1, DOWN), hold=True)
        g.show(f"cycling-{side.lower()}-talk", H + "CycleText", A, face=UP, actor=(1, DOWN))
        g.gba.step(22, LEFT)
        require(g.tile()[0] < 7, "Cannot leave Cycling Road counter")
        g.gba.step(30)
    g.place("MAP_NEW_MAUVILLE_ENTRANCE", 4, 3, UP, variables=((0x40BA, 0),))
    g.show("new-mauville", H + "BasementText", UP, position=(4, 2))
    g.place("MAP_SKY_PILLAR_OUTSIDE", 14, 6, LEFT, variables=((0x405E, 0),), clear=(0x137,))
    g.show("sky-pillar", SKY, UP, hold=True)
    # Mount at the same counter after a refusal. The original BikeCheck
    # must run before the first legal step onto the road.
    g.place("MAP_ROUTE110_SEASIDE_CYCLING_ROAD_NORTH_ENTRANCE", 6, 4, RIGHT)
    g.show("cycling-mount", H + "CycleText", RIGHT, face=UP, position=(7, 4), actor=(1, DOWN))
    g.run_fixture(struct.pack("<BH", g.symbols["SCR_OP_SPECIAL"], g.symbols["SPECIAL_ForcePlayerOntoBike"]))
    g.gba.step(30)
    g.wait(lambda: g.tile()[0] >= 8 and g.field_control(), "Cycling Road clears with bike", 300, RIGHT)
    g.gba.step(25)
    require(g.field_state()["mode"] & 6, "Crossed on foot")
    picture(g.shot, g.out, "cycling-mounted")


def cherry(g, lane):
    g.begin(JOHTO)
    if lane == 8:
        g.gate("kanto-entry", GATEHOUSE, 20, 8, K + "KantoEntry", DOWN)
        g.gate("route30-before", "MAP_JOHTO_ROUTE30", 22, 0, J + "Route30Egg", hold=True)
    g.campaign_flag(JOHTO, 188, True)
    if lane == 8:
        g.gate("route30-egg", "MAP_JOHTO_ROUTE30", 22, 0, J + "Route30Silver", hold=True)
        g.run_fixture(struct.pack("<BH", g.symbols["SCR_OP_SETTRAINERFLAG"], 855))
        g.gate("route30-return", "MAP_JOHTO_ROUTE30", 22, 0, "HorizonM2b_Text_ReturnToElm", hold=True)
        g.run_fixture(struct.pack("<BH", g.symbols["SCR_OP_CLEARTRAINERFLAG"], 855))
    g.place(CHERRY, 64, lane, RIGHT)
    require(g.object_tile(6) == (60, 11), "Wrong Silver origin")
    picture(g.shot, g.out, f"cherry-{lane}-start")
    g.show(f"cherry-{lane}", "HorizonM2b_Text_SilverChallenge", RIGHT, face=LEFT,
           actor=(6, RIGHT, (62 if lane == 8 else 61, lane)), leave_open=True)
    g.wait(lambda: g.callback("CB2_InitBattle"), "Silver battle", 1200, A)
    require(g.read("gTrainerBattleParameter", 16, 2) == 855, "Wrong Silver encounter")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    ids = symbols(rom) | ids
    results = audit(rom, receipt, ids, maps)
    (args.out / "audit.json").write_text(json.dumps(results, indent=2) + "\n")
    if args.audit_only:
        return
    checks = []
    for lane in (None, 8, 9, 10, 11):
        with cartridge(rom, ids, args.out, "gates", Gates) as (game, shot, _):
            game.out, game.shot, game.results = args.out, shot, checks
            if lane is None:
                kanto(game)
                johto(game)
                sinnoh(game)
                hoenn(game)
            else:
                cherry(game, lane)
    (args.out / "live.json").write_text(json.dumps(checks, indent=2) + "\n")
    print(f"PASS {len(checks)} live interactions, {len(list(args.out.glob('*.png')))} 3x captures")


if __name__ == "__main__":
    main()

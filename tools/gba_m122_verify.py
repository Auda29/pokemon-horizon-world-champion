#!/usr/bin/env python3
"""Drive M5 step scenes in libmGBA. Fixtures set up maps, progress and party only."""
import argparse
import json
from pathlib import Path
import struct

from gba_m3_verify import A, DOWN, JOHTO, KANTO, LEFT, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import DIRECTIONS, fresh_process, symbols
from gba_m4_sinnoh_battery import native_save
from gba_m4_sinnoh_campaign_verify import train
from gba_m4_sinnoh_gyms_verify import set_slot, won
from gba_m5_verify import dialogue_lines, live_object, require
from gba_m8_verify import no_fade, picture
from gba_m9_verify import ARTIFACTS, latest_bundle, load_bundle
from gba_m83_verify import ROM_START
from gba_m85_verify import palette_count
from gba_m86_verify import cartridge, script_text
from gba_m103_verify import Gates, GATEHOUSE, J, K, S
from gba_save_restart_test import Game as SaveGame

JO = "MAP_JOHTO_"
SI = "MAP_SINNOH_"
LEAGUE = SI + "POKEMON_LEAGUE_NORTH_POKECENTER_1F"
SUMMIT = SI + "SPEAR_PILLAR"
CYCLE = SI + "ROUTE_206_CYCLING_ROAD_"
FOREST = SI + "ETERNA_FOREST"
MEADOW = SI + "FLOAROMA_MEADOW"
DELTA = {UP: (0, -1), DOWN: (0, 1), LEFT: (-1, 0), RIGHT: (1, 0)}
REVERSE = {UP: DOWN, DOWN: UP, LEFT: RIGHT, RIGHT: LEFT}
WING = 0x884


def plus(point, key):
    dx, dy = DELTA[key]
    return point[0] + dx, point[1] + dy


class Game(Gates):
    def record_case(self, name):
        self.results.append(dict(case=name, map=self.map_id, position=self.tile()))
        print("PASS", name, self.tile(), flush=True)

    def approach(self, room, xy, key, *, flags=(), clear=()):
        self.place(room, *plus(xy, REVERSE[key]), key, variables=((0x4021, 5000),), flags=flags, clear=clear)

    def step(self, key):
        self.face_for_step(key)
        expected = plus(self.tile(), key)
        self.gba.press(key)
        self.gba.step(35)
        require(self.tile() == expected and self.field_control(), f"Open step failed at {expected}")

    def alert(self, name, key, actor, face, label, snap=False):
        for frame in range(360):
            self.gba.step(keys=key)
            if 0 in self.gba.read(self.symbols["sActiveList"], 32):
                break
        else:
            raise ValueError(f"{name}: no ! at {self.tile()}")
        self.gba.step(9, key)
        require(not self.field_control(), f"{name}: field released during !")
        self.check_actor(actor, face)
        require(self.field_state()["facing"] == DIRECTIONS[REVERSE[face]], name + " player facing")
        if snap:
            picture(self.shot, self.out, name)
        for _ in range(120):
            if self.task("Task_DrawFieldMessage") is not None:
                break
            self.gba.step(keys=key)
        require(self.literal_message_is(label), name + " wrong first message " + label)
        self.width(label)

    def width(self, label):
        start = self.symbols["gFontNormalLatinGlyphWidths"] - ROM_START
        font = self.maps.rom[start:start + 256]
        widths = [sum(font[c] for c in row) for row in dialogue_lines(script_text(self.maps.rom, self.symbols[label]))]
        require(0 < min(widths) <= max(widths) <= 208, f"{label} overflow {widths}")
        self.widths[label] = widths

    def stop(self, name, room, xy, key, actor, face, *labels, snap=False, back=None, clear=(), resume=False):
        if not resume:
            self.approach(room, xy, key, clear=clear)
        retreat = back or self.tile()
        require(not self.map_entry(retreat) & 0xC00 and
                all(row[:2] != retreat for row in self.maps.rows(room)[1]) and
                all(row[2:4] != retreat for row in self.maps.rows(room)[0]), name + " unsafe retreat")
        if actor != 224:
            original = live_object(self, actor)
            require(original, f"{name} missing guard {actor}")
        self.alert(name, key, actor, face, labels[0], snap)
        require(self.tile() == xy, name + " wrong trigger cell")
        for label in labels[1:]:
            for frame in range(1200):
                self.gba.step(keys=key | (A if frame % 12 < 2 else 0))
                if self.literal_message_is(label):
                    break
            else:
                raise ValueError(name + " missing " + label)
            self.width(label)
        for frame in range(1600):
            self.gba.step(keys=key | (A if frame % 12 < 2 else 0))
            if self.field_control():
                break
        for _ in range(100):
            self.gba.step(keys=key)
            require(self.field_control() and self.tile() == retreat and self.map_is(room),
                    f"{name}: retreat/held direction failed at {self.tile()}")
        if actor != 224:
            require(live_object(self, actor)[24] & 15 == original[24] & 15, f"{name} guard did not reset")
        else:
            require(not live_object(self, 224), name + " temporary actor leaked")
        self.gba.step(6)
        self.record_case(name)

    def fight(self, name, room, xy, key, actor, face, label, trainer, *, second=None, story=None, at=None,
              destination=None):
        self.prepare_campaign_party()
        self.set_fixture_moves((129 if second else 406, 0, 0, 0))
        self.approach(room, xy, key)
        self.alert(name, key, actor, face, label, True)
        require(self.tile() == (at or xy), name + " wrong staging")
        self.wait(lambda: self.callback("CB2_InitBattle"), name + " battle", 3600, A)
        params = self.gba.read(self.symbols["gTrainerBattleParameter"], 40)
        require(struct.unpack_from("<H", params, 2)[0] == trainer, name + " wrong trainer")
        if second:
            require(struct.unpack_from("<H", params, 17)[0] == second, name + " wrong tag partner")
        if actor == 224 and trainer in (1917, 1918, 1920, 2972):
            after = label + "After" if trainer == 2972 else label.replace("IntroText", "DoneText")
            self.wait(lambda: self.task("Task_DrawFieldMessage") is not None and self.literal_message_is(after),
                      name+" parting line", 30000, A)
            require(live_object(self, actor), name+" vanished during the parting line")
            self.width(after)
            self.wait(lambda: not no_fade(self), name+" departure fade", 1800, A)
        self.settle(name, 30000)
        require(self.read("gBattleOutcome", 8) == 1 and self.map_is(destination or room), name + " battle failed")
        if story:
            require(self.flag(*story), name + " story did not advance")
        if 1917 <= trainer <= 1921:
            require(won(self, trainer - 1903), name + " Barry victory not recorded")
        require(not live_object(self, 224), name + " staged actor leaked")
        self.record_case(name)


def indigo(g, home):
    g.begin(home)
    other = JOHTO if home == KANTO else KANTO
    prefix = "kanto-" if home == KANTO else "johto-"
    for k, j, win in ((0, 0, False), (4, 5, False), (8, 0, False), (0, 8, False), (8, 8, False), (8, 8, True)):
        g.grant_campaign_badges(KANTO, k)
        g.grant_campaign_badges(JOHTO, j)
        g.campaign_flag(JOHTO, 212, win)
        g.campaign_flag(other, 225, False)
        name = f"{prefix}{k}-{j}-" + ("win-" if win else "")
        north, east = 8 in (k, j), home == KANTO
        counts = (J + "BadgeGuard", J + f"JohtoNeed{8-j}", J + f"KantoNeed{8-k}")
        silver = "League" if k == j == 8 else "Johto" if k == 8 else "Kanto" if j == 8 else "Both"
        for slug, xy, key, closed, actor, face, labels in (
            ("south-in", (11, 14), UP, not north and not east, 1, RIGHT, counts),
            ("south-out", (11, 14), DOWN, home == KANTO, 1, RIGHT, (K + "JohtoEntry",)),
            ("north-left", (10, 6), UP, not north, 3, LEFT, counts),
            ("north-right", (11, 6), UP, not north, 3, LEFT, counts),
            ("west", (7, 7), LEFT, not win, 2, LEFT, (K + "Silver" + silver,)),
            ("east", (14, 7), RIGHT, not north and not east, 3, RIGHT, (K + "KantoEntry", *counts)),
            ("route22", (20, 8), DOWN, not east, 224, RIGHT, (K + "KantoEntry",)),
            ("route23", (21, 8), DOWN, not north, 224, RIGHT, counts),
        ):
            if closed:
                snap = (k == j == 0 and ((home == KANTO and slug in ("south-out", "route23"))
                        or (home == JOHTO and slug in ("north-left", "south-in", "west", "east"))))
                g.stop(name + slug, GATEHOUSE, xy, key, actor, face, *labels,
                       snap=snap or (slug == "route22" and j == 8 and not k))
            else:
                g.approach(GATEHOUSE, xy, key)
                g.step(key)
                g.record_case(name + slug)
    for region in (JOHTO, KANTO):
        g.grant_campaign_badges(region, 0)
    g.campaign_flag(other, 225, True)
    for xy, key in (((11, 14), UP), ((11, 14), DOWN), ((14, 7), RIGHT), ((20, 8), DOWN),
                    ((14, 7), LEFT), ((7, 7), RIGHT), ((10, 6), DOWN), ((11, 6), DOWN)):
        g.approach(GATEHOUSE, xy, key)
        g.step(key)
    g.record_case(prefix + "home-and-reverse")
    if home == JOHTO:
        g.campaign_flag(KANTO, 225, False)
        g.grant_campaign_badges(JOHTO, 8)
        g.stop("route22-side", GATEHOUSE, (20, 8), LEFT, 224, RIGHT, K + "KantoEntry", back=(20, 7))
    else:
        g.stop("route23-side", GATEHOUSE, (21, 8), RIGHT, 224, RIGHT, J + "BadgeGuard",
               J + "JohtoNeed8", J + "KantoNeed8", back=(21, 7))


def johto(g):
    g.begin(JOHTO)
    for suffix, room, points, key, lid, face, label, bit in (
        ("mahogany", "MAHOGANY_TOWN", [(30, y) for y in range(12, 15)], RIGHT, 5, DOWN, J + "RadioDoor", 210),
        ("blackthorn", "BLACKTHORN_CITY", [(26, 13)], UP, 7, RIGHT, J + "DenDoor", 211),
        ("rocket", "ROCKET_HQ_B2F", [(x, 19) for x in range(14, 17)], UP, 224, DOWN, J + "ArianaLocked", 207),
    ):
        for i, point in enumerate(points):
            g.stop(suffix + str(i), JO + room, point, key, lid, face, label, snap=i == 0)
        if bit != 207:
            g.campaign_flag(JOHTO, bit, True)
            g.step(key)
    tower = JO + "TIN_TOWER_1F"
    for i, (xy, key) in enumerate((((9, 5), LEFT), ((9, 4), LEFT), ((9, 4), RIGHT), ((9, 4), DOWN))):
        g.stop("tin-tower" + str(i), tower, xy, key, 1, RIGHT, "HorizonM93_RainbowLockedText",
               snap=i == 0, clear=(WING,))
    g.approach(tower, (9, 5), LEFT, flags=(WING,))
    g.step(LEFT)
    g.record_case("tower-open")


def silver(g):
    g.begin(JOHTO)
    train(g)
    g.campaign_flag(JOHTO, 207, True)
    g.fight("ariana", JO + "ROCKET_HQ_B2F", (15, 19), UP, 224, DOWN, "HorizonM4_Text_Ariana", 874,
            story=(JOHTO, 208))
    g.campaign_flag(JOHTO, 196, True)
    for name, room, xy, key, lid, face, label, trainer in (
        ("azalea", "AZALEA_TOWN", (11, 17), LEFT, 6, LEFT, J + "AzaleaSilver", 2970),
        ("burned", "BURNED_TOWER_1F", (16, 12), UP, 1, DOWN, "HorizonM4_Text_BurnedSilver", 2971),
        ("road", "VICTORY_ROAD_3F", (28, 7), UP, 224, DOWN, J + "RoadSilver", 2972),
    ):
        g.fight(name, JO + room, xy, key, lid, face, label, trainer)
        g.approach(JO + room, xy, key)
        g.step(key)
    require(g.flag(JOHTO, 200), "Burned Tower receipt")


def stairs(g):
    g.begin(JOHTO)
    train(g)
    g.fight("burned-stairs", JO + "BURNED_TOWER_1F", (24, 10), UP, 1, RIGHT,
            "HorizonM4_Text_BurnedSilver", 2971, story=(JOHTO, 200))


def sinnoh(g):
    g.begin(KANTO)
    for slug, room, points, key, actor, face, label, bit in (
        ("temple", SI + "SNOWPOINT_CITY", [(16, 8), (17, 8)], UP, 5, LEFT, "HorizonM94_TempleLockedText", 203),
        ("temple-side", SI + "SNOWPOINT_CITY", [(16, 8)], RIGHT, 5, LEFT, "HorizonM94_TempleLockedText", 203),
        ("bridge", SI + "ROUTE_205_SOUTH", [(x, 66) for x in range(14, 17)], UP, 13, LEFT, S + "MarsText", 135),
        ("valor", SI + "VALOR_LAKEFRONT", [(52, y) for y in (39, 57, 58, 59, 60, 61)], RIGHT, 224, LEFT,
         S + "RowanText", 199),
        ("jubilife", SI + "JUBILIFE_CITY", [(x, 4) for x in (47, 48, 49, 50, 52)], UP, 14, RIGHT,
         S + "JubilifeText", 132),
        ("forest", FOREST, [(69, 26), (69, 27)], RIGHT, 224, DOWN, S + "CherylText", 136),
        ("bike-north", CYCLE + "NORTH_GATE", [(4, 7)], DOWN, 2, RIGHT, S + "BikeText", 137),
        ("bike-south", CYCLE + "SOUTH_GATE", [(4, 3), (5, 3)], UP, 2, RIGHT, S + "BikeText", 137),
    ):
        if slug == "valor":
            g.campaign_flag(SINNOH, 198, True)  # Return from Sendoff Spring before the debrief.
        g.campaign_flag(SINNOH, bit, False)
        for i, point in enumerate(points):
            g.stop(slug + str(i), room, point, key, actor, face, label,
                   snap=i == 0 or slug == "valor" and i == 3)
        g.campaign_flag(SINNOH, bit, True)
        g.step(key)
    # The sixth column of the exit has a solid sign on its approach.
    width, _, cells, *_ = g.maps.grid(g.symbols[SI + "JUBILIFE_CITY"])
    require(cells[5 * width + 51] & 0xC00, "Check the Jubilife sign lane")
    g.campaign_flag(SINNOH, 137, False)
    for room, start, key, dest in (
        (SI + "ROUTE_206", (14, 6), UP, CYCLE + "NORTH_GATE"),
        (SI + "ROUTE_206", (12, 95), DOWN, CYCLE + "SOUTH_GATE"),
        (CYCLE + "SOUTH_GATE", (4, 8), DOWN, SI + "ROUTE_206"),
    ):
        g.place(room, *start, key)
        g.gba.step(20, key)
        g.wait(lambda: g.map_is(dest) and g.field_control() and no_fade(g), dest, 1200)
        g.record_case("bike-free-entry-" + dest)


def summit(g):
    g.begin(KANTO)
    train(g)
    g.stop("summit-locked", SUMMIT, (14, 32), UP, 6, RIGHT, "HorizonSinnoh_SummitGruntsLockedText")
    g.campaign_flag(SINNOH, 159, True)
    g.fight("summit-grunts", SUMMIT, (14, 32), UP, 6, RIGHT, "HorizonSinnoh_SummitGruntsIntroText",
            1944, second=1945, story=(SINNOH, 174))
    g.fight("summit-commanders", SUMMIT, (13, 30), UP, 7, DOWN, "HorizonSinnoh_SpearTagIntroText",
            1930, second=1931, story=(SINNOH, 175), at=(14, 23), destination=SUMMIT+"_DISTORTED")
    require(g.tile() == (14, 20), "Rift did not deliver the player to Cynthia")
    picture(g.shot, g.out, "distorted-summit")
    for _ in range(4):
        g.step(UP)
    g.gba.step(20, UP)
    g.wait(lambda: g.map_is(SI+"DISTORTION_WORLD_1F") and g.field_control() and no_fade(g),
           "Direct summit portal", 1800, A)
    g.record_case("summit-portal")
    # A previous-version save can already have won the tag match while
    # standing on the original summit. Barry must offer the same route.
    g.place(SUMMIT, 13, 23, UP)
    g.gba.press(A)
    after = "HorizonSinnoh_SpearBarryAfterText"
    g.wait(lambda: g.literal_message_is(after), "Barry's summit shortcut", 1200)
    g.width(after)
    g.wait(lambda: g.map_is(SUMMIT+"_DISTORTED") and g.field_control() and no_fade(g),
           "post-tag shortcut", 1800, A)
    require(g.tile() == (14, 20), "Old summit shortcut landing")
    g.record_case("summit-post-tag")


def story(g):
    g.begin(KANTO)
    train(g)
    g.campaign_flag(SINNOH, 132, True)
    for i, name in enumerate(("MeadowGrunt", "WorksKey")):
        g.fight(name, MEADOW, (10 + i, 48), UP, 224, DOWN, "HorizonSinnoh_" + name + "IntroText",
                1938 + i, story=(SINNOH, 133 + i))
    g.campaign_flag(SINNOH, 135, True)
    g.approach(FOREST, (17, 79), UP)
    g.alert("cheryl", UP, 224, DOWN, "HorizonSinnoh_CherylIntroText", True)
    g.settle("Cheryl")
    require(g.flag(SINNOH, 136) and not live_object(g, 224), "Cheryl escort not started")
    g.step(UP)
    g.record_case("cheryl")
    g.campaign_flag(SINNOH, 201, True)
    g.fight("cyrus", SI + "GALACTIC_HQ_4F", (9, 12), UP, 2, DOWN, "HorizonSinnoh_HQCyrusIntroText",
            1928, story=(SINNOH, 157), at=(10, 7))
    g.fight("saturn", SI + "GALACTIC_HQ_CONTROL_ROOM", (9, 11), UP, 3, DOWN, "HorizonSinnoh_HQSaturnIntroText",
            1926, story=(SINNOH, 158), at=(11, 8))


def league(g):
    g.begin(KANTO)
    train(g)
    for defeated in (False, True):
        set_slot(g, 18, defeated)
        for i, (xy, key) in enumerate((((9, 2), UP), ((9, 2), RIGHT), ((10, 2), LEFT))):
            g.stop(("registrar" if defeated else "barry") + "-locked" + str(i), LEAGUE, xy, key,
                   3 if defeated else 2, UP, "HorizonSinnoh_" +
                   ("LeagueEntryBadgesText" if defeated else "BarryLeagueLockedText"), snap=i == 0)
            require(g.save_variable(0x40DC) == 0, "Ineligible registration")
    set_slot(g, 18, False)
    g.grant_campaign_badges(SINNOH, 8)
    g.fight("league-barry", LEAGUE, (9, 2), UP, 2, UP, "HorizonSinnoh_BarryLeagueIntroText", 1921)
    require(g.save_variable(0x40DC) == 0x100, "LeagueBegin did not start a run")
    require(g.object_tile(2) == (8, 5), "Barry did not return to the lobby")
    g.step(DOWN)
    g.step(UP)
    g.record_case("league-registered")


def barry(g):
    g.begin(KANTO)
    train(g)
    for bit in (235, 228):
        g.campaign_flag(SINNOH, bit, True)
    for i, (name, room, xy, key, actor, face, badges) in enumerate((
        ("203", "ROUTE_203", (2, 20), RIGHT, 224, LEFT, 0),
        ("Hearthome", "HEARTHOME_CITY", (52, 45), RIGHT, 224, DOWN, 3),
        ("Pastoria", "PASTORIA_CITY", (16, 28), LEFT, 13, DOWN, 4),
        ("Canalave", "CANALAVE_CITY", (14, 25), LEFT, 224, RIGHT, 5),
    )):
        if badges:
            g.approach(SI + room, xy, key)
            g.step(key)
        g.grant_campaign_badges(SINNOH, badges)
        g.fight("barry-" + name, SI + room, xy, key, actor, face, "HorizonSinnoh_Barry" + name + "IntroText",
                1917 + i)
        g.approach(SI + room, xy, key)
        g.step(key)


def side_routes(g):
    g.begin(KANTO)
    train(g)
    g.grant_campaign_badges(SINNOH, 3)
    g.fight("hearthome-north", SI + "HEARTHOME_CITY", (52, 43), RIGHT, 224, UP,
            "HorizonSinnoh_BarryHearthomeIntroText", 1918)
    g.grant_campaign_badges(SINNOH, 4)
    g.fight("pastoria-door", SI + "PASTORIA_CITY", (15, 27), LEFT, 13, RIGHT,
            "HorizonSinnoh_BarryPastoriaIntroText", 1919)


def write_cold(rom, ids, out, room, position):
    with cartridge(rom, ids, out, "writer", Game) as (game, _, private):
        game.begin(JOHTO)
        game.place(room, *position, UP)
        saved = native_save(game)
        return private.with_suffix(".sav").read_bytes(), saved


def read_cold(rom, ids, out, room, position, key, guard, flash, snapshot):
    with cartridge(rom, ids, out, "reader", Game, flash=flash) as (game, shot, _):
        require(SaveGame.continue_game(game) == snapshot, "Cold save changed")
        game.wait(lambda: game.field_control() and no_fade(game), "Continue", 600)
        game.gba.step(100)
        require(game.map_is(room) and game.tile() == position and game.field_control(), "Continue triggered a scene")
        require(live_object(game, guard), f"Missing guard {guard} on Continue in {room}")
        game.step(key)
        return position


CASES = dict(kanto=lambda g: indigo(g, KANTO), indigo=lambda g: indigo(g, JOHTO),
             johto=johto, silver=silver, stairs=stairs, sinnoh=sinnoh, summit=summit,
             story=story, league=league, barry=barry, side_routes=side_routes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--previous", type=Path, help="Also resume a pre-M12.2 cartridge by each new sentry")
    parser.add_argument("--out", type=Path, default=ARTIFACTS / "m12_2")
    parser.add_argument("--case", choices=[*CASES, "cold"])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle or latest_bundle())
    ids = symbols(rom) | ids
    results, widths = [], {}
    for name, run in CASES.items():
        if args.case in (None, name):
            with cartridge(rom, ids, args.out, name, Game) as (game, shot, _):
                game.out, game.shot, game.maps, game.results, game.widths = args.out, shot, maps, results, widths
                for label in ("HorizonM122_OpenText", "HorizonSinnoh_LeagueEntryText", "HorizonSinnoh_BarryLeagueDoneText"):
                    game.width(label)
                for region in ("Johto", "Kanto"):
                    for n in range(1, 9):
                        game.width(J + f"{region}Need{n}")
                run(game)
    if args.case in (None, "cold"):
        def resume(source, old_ids, room, position, key, guard):
            saved = fresh_process(write_cold, source, old_ids, args.out, room, position)
            fresh_process(read_cold, rom, ids, args.out, room, position, key, guard, *saved)
            print("PASS cold Continue", room, position, flush=True)
            results.append(dict(case="cold", room=room, position=position, upgrade=source != rom))

        for position in ((10, 7), (10, 6), (10, 5)):
            resume(rom, ids, GATEHOUSE, position, DOWN, 3)
        if args.previous:
            old, _, previous, _ = load_bundle(args.previous)
            previous = symbols(old) | previous
            for room, position, key, guard in (
                (JO + "MAHOGANY_TOWN", (31, 12), LEFT, 5),
                (JO + "BLACKTHORN_CITY", (26, 13), DOWN, 7),
                (JO + "TIN_TOWER_1F", (9, 5), RIGHT, 1),
                (SI + "ROUTE_205_SOUTH", (15, 65), DOWN, 13),
                (SI + "JUBILIFE_CITY", (48, 3), DOWN, 14),
            ):
                resume(old, previous, room, position, key, guard)
    if args.case is None:
        peak = max(map(max, widths.values()))
        palettes = {}
        # Count each simultaneous temporary cast against the entire map.
        for room, casts in (
            (GATEHOUSE, ("MAN_2",)), (SI + "VALOR_LAKEFRONT", ("MAN_2",)),
            (FOREST, ("HORIZON_CHERYL", "EXPERT_M")), (MEADOW, ("HORIZON_GALACTIC_GRUNT_M",)),
            (JO + "VICTORY_ROAD_3F", ("HORIZON_SILVER",)), (JO + "ROCKET_HQ_B2F", ("HORIZON_ARIANA",)),
            (SI + "ROUTE_203", ("HORIZON_BARRY",)), (SI + "HEARTHOME_CITY", ("HORIZON_BARRY",)),
            (SI + "CANALAVE_CITY", ("HORIZON_BARRY",)),
        ):
            objects = maps.rows(room)[0]
            palettes[room] = max(palette_count(maps.rom, ids, objects + [(224, ids["OBJ_EVENT_GFX_" + cast])])
                                 for cast in casts)
            require(palettes[room] <= 14, f"{room} temporary cast uses {palettes[room]} palettes")
        shots = sorted(args.out.glob("*.png"))
        for path in shots:
            require(struct.unpack_from(">II", path.read_bytes(), 16) == (720, 480), f"{path.name} is not a 3× capture")
        (args.out / "screenshots.txt").write_text("".join(str(path.resolve()) + "\n" for path in shots))
        (args.out / "m122.json").write_text(json.dumps(
            dict(sha256=receipt["sha256"], live=results, widths=widths, peak_px=peak, scene_palettes=palettes), indent=2) + "\n")
        print(f"PASS {len(results)} live checks, peak {peak}px")


if __name__ == "__main__":
    main()

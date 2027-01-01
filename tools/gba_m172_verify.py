#!/usr/bin/env python3
"""Verify M17.2 on the linked M5 ROM. Supply --previous M17.1 for an original Wing save."""

import argparse
from pathlib import Path
import struct
import subprocess
import sys

from ds_to_gba.johto_m92_expansion import map_id
from ds_to_gba.johto_m93_legendaries import BOX_ENCOUNTERS, WINGS
from ds_to_gba.kanto_legendaries_m5 import ENCOUNTERS as KANTO_ENCOUNTERS
from gba_gen_m5 import LEAGUE, campaign_rosters, constant_name, league_rosters, read_data
from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, HOENN, JOHTO, KANTO, UP
from gba_m4_kanto_verify import symbols
from gba_m4_sinnoh_campaign_verify import train
from gba_m5_verify import SEED, STATE, dialogue_bytes, dialogue_lines, encoded, linked_trainer_count, target_level
from gba_m9_verify import CAUGHT, CAVE_B, RAN, WON, encounter as static_encounter, event_flag, load_bundle, read, require
from gba_m86_verify import cartridge, script_text, text_width
from gba_m95_verify import setvar
from gba_m121_verify import Game
from gba_m132_verify import passed
from gba_m161_verify import save
from gba_m162_verify import barry, checkpoint, trainer_fixture
from gba_m164_verify import add_item
from gba_m165_verify import abi
from gba_m171_verify import audit as audit_abi
from gba_save_restart_test import Game as Restart, HZSV_OFFSET

ROOT = Path(__file__).resolve().parents[1]
LABS = {"Oak": "Route 15", "Elm": "Route 30", "Birch": "Devon Corp.", "Rowan": "Route 206"}
SAGE = map_id("EcruteakCity_SageOffice2")
DESCENT = map_id("WhirlIslands_Descent")
CHAMBER = map_id("WhirlIslands_LugiaChamber")
RADIO, INDIGO = 210, 212


def audit(receipt, ids, maps):
    audit_abi(receipt, ids, maps)
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    lines = {"HorizonM172_"+prof+"Source": place for prof, place in LABS.items()}
    lines.update(HorizonM172_ShareText="Exp. Share in your Bag",
                 HorizonM5_HillManText="Trainer Hill closed", HorizonM5_HillGirlText="No races today",
                 HorizonM93_WingsAward="RAINBOW WING", HorizonM93_RainbowDirections="Indigo League",
                 HorizonM93_SilverAward="SILVER WING", HorizonM93_SilverLockedText="Indigo League",
                 HorizonM93_RainbowLockedText="Radio Tower", HorizonWorld_RulesText="Lv. 76")
    for label, fragment in lines.items():
        raw = b"\0".join(dialogue_lines(script_text(maps.rom, ids[label])))
        width = text_width(maps.rom, widths, ids, label)
        needle = b"".join(encoded(c) if c.isdigit() else dialogue_bytes(c) for c in fragment)
        require(needle in raw and 0 < width <= 208, (label, width))
        passed(label, width, "px")
    for prof in LABS:
        call = struct.pack("<BI", ids["SCR_OP_CALL"], ids["HorizonM172_"+prof+"Share"])
        require(maps.rom.count(call) == 1, prof+" lab call")
    lab = "LittlerootTown_ProfessorBirchsLab_"
    require(read(maps.rom, "<BBHBI", ids[lab+"EventScript_GiveStarterEvent"]) ==
            (ids["SCR_OP_LOCKALL"], ids["SCR_OP_SPECIAL"], ids["SPECIAL_HorizonEntry_BufferHoennStarterSpecies"],
             ids["SCR_OP_MESSAGE"], ids[lab+"Text_LikeYouToHavePokemon"]), "Birch greeting before Exp. Share")
    require(read(maps.rom, "<BBIBBBI", ids[lab+"EventScript_AgreeToSeeRival"]) ==
            (ids["SCR_OP_LOAD_WORD"], 0, ids[lab+"Text_GetRivalToTeachYou"], ids["SCR_OP_CALL_STD"],
             ids["MSGBOX_DEFAULT"], ids["SCR_OP_CALL"], ids["HorizonM172_BirchShare"]),
            "Birch Exp. Share after rival advice")
    passed("Birch greets first and gives the Exp. Share hint after rival advice")
    for who in ("Man", "Girl"):
        # The very first command is the closure message, even after game clear.
        pc = ids["TrainerHill_Entrance_EventScript_"+who]
        require(read(maps.rom, "<BBI", pc) ==
                (ids["SCR_OP_LOAD_WORD"], 0, ids["HorizonM5_Hill"+who+"Text"]), who)
    for tid in (2970, 2971, 2972):
        flags, = read(maps.rom, "<Q", ids["gTrainers"] + (linked_trainer_count(ids) + tid)*52)
        require(flags & 7 == 7, (tid, flags))
    passed("Both Hill bystanders and Silver AI bits 0–2 on all three late battles")


def curve(g, reset):
    reset()
    ids = g.symbols
    command = struct.pack("<BH", ids["SCR_OP_SPECIAL"], ids["SPECIAL_HorizonM5_SpecialQualificationNumbers"])
    for badges in range(33):
        for region in range(4):
            g.grant_campaign_badges(region, max(0, min(8, badges - region*8)))
        for q in range(4):
            g.set_qualifications((1 << q) - 1)
            g.run_fixture(command)
            for var, value in enumerate((badges, target_level(badges, q)), 1):
                expected = encoded(str(value)) + b"\xff"
                require(g.gba.read(ids[f"gStringVar{var}"], len(expected)) == expected, (badges, q, var))
    passed("132 Envoy readings including 66, 70, 74, 78 at 32 badges")


def opponents(g, reset):
    fight = trainer_fixture(g, g.maps, reset)
    barry(fight)
    for tid, ace in ((1922, 432), (1924, 435)):
        for badges in (0, 4, 8, 16, 24):
            team = [mon[0] for mon in fight(tid, badges)]
            require(team[-1] == ace and len(team) == len(set(team)) and all(1 <= s <= 493 for s in team),
                    (tid, badges, team))
            passed(tid, badges, "badges, unique team with live attacks", team)
    # The last missing badge is Volkner's. Sinnoh reuses its leader IDs.
    for tid, badges, q, expected in ((1911, 19, 2, 60), (1911, 20, 2, 63),
                                     (1911, 21, 2, 65), (1911, 22, 2, 66), (1911, 23, 2, 67),
                                     (1911, 24, 0, 60), (1911, 24, 2, 68),
                                     (1911, 31, 0, 68), (1911, 31, 2, 72),
                                     (1911, 32, 2, 76), (1911, 32, 1, 73),
                                     (1912, 16, 0, 54), (1916, 16, 0, 58),
                                     (261, 24, 1, 67), (335, 24, 1, 71),
                                     (893, 32, 2, 80), (1912, 32, 2, 81),
                                     (1916, 32, 2, 85), (1916, 32, 3, 85)):
        team = fight(tid, badges, qualifications=q)
        require(team[-1][1] == expected, (tid, badges, q, team))
        passed(tid, badges, "badges", q, "qualifications, ace", expected)
    gyms = (*range(2973, 2981), *range(1392, 1400), *range(770, 802, 4), *range(1904, 1912))
    for tid in gyms:
        team = fight(tid, 32, qualifications=3)
        require(team[-1][1] == 76, (tid, team))
    passed("32 Gym rematch aces at Lv. 76")


def league(g, reset):
    """Inspect actual encrypted parties after the scaled battle setup has run."""
    _, hoenn = read_data(ROOT)
    rosters = league_rosters(campaign_rosters(), hoenn)
    ids = g.symbols
    trainers = (*range(261, 265), 335, *range(876, 881), *range(1912, 1917), 893)
    highlights = {1916: 407, 335: 272, 893: 6}
    # Sample the three League roster thresholds, the Stadium approach, and
    # a completed career on each difficulty. Inspect every actual PP slot.
    cases = [(8, 2, 0, 0), (16, 3, 0, 0), (24, 4, 1, 0), (32, 4, 2, 0)]
    cases.extend((32, 4, 3, mode) for mode in range(4))
    for symbol, tid in zip(LEAGUE, trainers, strict=True):
        trainer = rosters[symbol]
        sets = {row["dex"]: row for row in trainer["league_sets"]}
        for badges, tier, seals, mode in cases:
            def restore():
                reset()
                g.write(g.blocks()[0] + HZSV_OFFSET + 406, bytes([mode]))

            team = trainer_fixture(g, g.maps, restore)(tid, badges, qualifications=seals)
            require([m[0] for m in team] == trainer["teams"][tier], (tid, badges, team))
            for slot, (dex, level, moves, item) in enumerate(team, start=6):
                row = sets[dex]
                expected = tuple(ids["MOVE_" + constant_name(m)] for m in row["moves"])
                require(tuple(moves) == expected and item == ids["ITEM_" + constant_name(row["item"])],
                        (tid, dex, level, moves, item, row))
                _, _, data, _, attacks, *_ = unpack_mon(g.party(slot))
                require(all(data[attacks+8:attacks+12]), (tid, dex, "empty PP slot"))
                types = read(g.maps.rom, "<BB", ids["gSpeciesInfo"] + 264*dex + 6)
                flags = [read(g.maps.rom, "<H", ids["gMovesInfo"] + 64*m + 10)[0] for m in moves]
                attacks = {f & 31 for f in flags if (f >> 5) & 3 in (1, 2) and f >> 7 > 1}
                require(len(attacks) >= 2 and attacks.intersection(types), (tid, dex, types, attacks, row))
                if seals == 3 and dex == highlights.get(tid):
                    passed(tid, dex, "mode", mode, "Lv.", level, row["moves"], row["item"])
        passed(symbol, tid, "all League tiers and difficulties, held items, PP, STAB and coverage")


def defenses(g, reset):
    world, _ = read_data(ROOT)
    ids = g.symbols
    for trainer in world["trainers"]:
        if trainer["round"] < 3:
            continue
        tid = trainer["trainer_id"]
        for champion, seed in ((False, 0), (True, 0), (True, 1)):
            reset()
            g.campaign_flag(HOENN, 200, champion)
            g.campaign_flag(HOENN, 208, champion)
            g.run_fixture(setvar(ids, STATE, trainer["round"]) + setvar(ids, SEED, seed))
            team = trainer_fixture(g, g.maps, lambda: None)(tid, 32, qualifications=3)
            changes = {r["dex"]: r for r in trainer["defense_sets"]} if seed else {}
            for base, (dex, level, moves, item) in zip(trainer["team"], team, strict=True):
                row = changes.get(dex, base)
                expected = tuple(ids["MOVE_" + constant_name(m)] for m in row["moves"])
                require(dex == base["dex"] and level == 90 - base["level_offset"] and tuple(moves) == expected
                        and item == ids["ITEM_" + constant_name(row["item"])],
                        (tid, champion, seed, dex, level, moves, item, row))
            passed(trainer["name"], "champion", champion, "bracket", seed, "changed sets", sorted(changes))


def labs(g, reset):
    ids = g.symbols
    for prof in LABS:
        for owns in (False, True):
            reset()
            if owns:
                add_item(g, "EXP_SHARE")
            g.start_fixture(struct.pack("<BBIB", ids["SCR_OP_LOCKALL"], ids["SCR_OP_CALL"],
                                        ids["HorizonM172_"+prof+"Share"], ids["SCR_OP_RELEASEALL"]))
            g.wait(lambda: g.task("Task_DrawFieldMessage") is not None, prof, 600)
            first = "HorizonM172_ShareText" if owns else "HorizonM172_"+prof+"Source"
            require(g.literal_message_is(first), (prof, owns))
            g.wait(lambda: g.literal_message_is("HorizonM172_ShareText"), prof, 1200, A)
            g.settle(prof)
        passed(prof, "Exp. Share source only when missing, Bag tip in both branches")


def encounter(g, name, level):
    g.gba.press(A)
    g.wait(lambda: g.callback("CB2_InitBattle"), name, 2400, A)
    g.gba.step(40)
    mon = g.party(enemy=True)
    require((unpack_mon(mon)[5], mon[84]) == (g.symbols["SPECIES_"+name], level), (name, mon[84]))
    passed(name, "battle at Lv.", level)


def legends(g, reset):
    for badges, seals, lugia, mewtwo in ((8, 0, 45, None), (16, 0, 52, 53), (32, 3, 70, 70)):
        for mode in range(4):
            for name, level, room, x, y in (("LUGIA", lugia, CHAMBER, 29, 19),
                                             ("MEWTWO", mewtwo, CAVE_B, 7, 13)):
                if level is None:
                    continue
                reset()
                for region in range(4):
                    g.grant_campaign_badges(region, max(0, min(8, badges - 8*region)))
                g.set_qualifications((1 << seals) - 1)
                g.campaign_flag(JOHTO, RADIO, True)
                g.campaign_flag(JOHTO, INDIGO, True)
                g.write(g.blocks()[0] + HZSV_OFFSET + 406, bytes([mode]))
                g.place(room, x, y, UP, flags=(WINGS["Silver"],))
                encounter(g, name, level)
        passed(badges, "badges,", seals, "seals, permanent encounter levels on all four difficulties")


def retries(g, reset):
    for enc, room, level in ((BOX_ENCOUNTERS[1], CHAMBER, 45), (KANTO_ENCOUNTERS[0], CAVE_B, 53)):
        reset()
        g.grant_campaign_badges(JOHTO, 8)
        if room == CAVE_B:
            g.grant_campaign_badges(KANTO, 8)
        g.campaign_flag(JOHTO, RADIO, True)
        g.campaign_flag(JOHTO, INDIGO, True)
        add_item(g, "MASTER_BALL")
        x, y = enc.position
        lid, = [o[0] for o in g.maps.rows(room)[0] if o[2:4] == enc.position]
        for outcome in (RAN, WON, CAUGHT):
            g.place(room, x, y+1, UP, flags=(WINGS["Silver"],))
            static_encounter(g, None, None, enc, {"local_id": lid}, enc.name, level,
                             finish=outcome, capture=False)
            g.place(SAGE, 6, 9, UP)
        mon = g.party(1)
        require((unpack_mon(mon)[5], mon[84]) == (g.symbols["SPECIES_"+enc.species], level), enc.name+" catch")
        g.place(room, x, y+1, UP)
        require(g.object_tile(lid) is None and event_flag(g, enc.receipt), enc.name+" retirement")
        passed(enc.name, "escape, KO, retry, capture at Lv.", level, "and permanent retirement")


def sage_setup(g):
    g.grant_campaign_badges(JOHTO, 7)
    g.place(SAGE, 6, 9, UP)
    require(not g.flag(JOHTO, INDIGO), "Unexpected Indigo victory")


def wings(g, reset):
    reset()
    sage_setup(g)
    g.talk("HorizonM93_WingsLocked")
    require(not any(event_flag(g, flag) for flag in WINGS.values()), "Wings before Radio")
    g.campaign_flag(JOHTO, RADIO, True)
    g.talk("HorizonM93_WingsAward")
    g.talk("HorizonM93_RainbowDirections", forbidden="HorizonM93_SilverAward")
    require(event_flag(g, WINGS["Rainbow"]) and not event_flag(g, WINGS["Silver"]), "Pre-Indigo Wings")
    after_radio = checkpoint(g)
    g.place(map_id("TinTower_RoofDay"), 10, 8, UP)
    encounter(g, "HO_OH", 45)
    after_radio()
    g.place(DESCENT, 35, 86, UP)
    g.gba.press(UP)
    g.wait(lambda: g.literal_message_is("HorizonM93_SilverLockedText"), "Silver refusal", 900)
    g.settle("Silver refusal")
    require(g.map_is(DESCENT) and g.tile() == (35, 86), "Passed Silver gate")
    g.campaign_flag(JOHTO, INDIGO, True)
    g.place(SAGE, 6, 9, UP)
    g.talk("HorizonM93_SilverAward")
    g.talk("HorizonM93_WingsDirections", forbidden="HorizonM93_SilverAward")
    require(all(event_flag(g, flag) for flag in WINGS.values()), "Post-Indigo Wings")
    passed("Radio, Rainbow Wing, Silver refusal, Indigo, Silver Wing and repeat visits")
    g.place(DESCENT, 35, 86, UP)
    g.cross(UP, CHAMBER)
    g.place(CHAMBER, 29, 19, UP)
    encounter(g, "LUGIA", 45)


def cold_continue(previous, rom, ids, maps, out):
    old, _, old_ids, _ = load_bundle(previous) if previous else (rom, None, ids, None)
    with cartridge(old, symbols(old) | old_ids, out, "silver-writer", Game) as (g, _, private):
        g.begin(KANTO)
        sage_setup(g)
        g.campaign_flag(JOHTO, RADIO, True)
        g.talk("HorizonM93_WingsAward")
        if not previous:
            g.run_fixture(struct.pack("<BH", ids["SCR_OP_SETFLAG"], WINGS["Silver"]))
        require(event_flag(g, WINGS["Silver"]), "Missing old Silver Wing")
        g.place(DESCENT, 35, 86, UP)
        flash = save(g, private)
    with cartridge(rom, ids, out, "silver-reader", Game, flash=flash) as (g, _, _):
        g.maps = maps
        Restart.continue_game(g)
        g.gba.step(60)
        abi(g)
        require(g.map_is(DESCENT) and event_flag(g, WINGS["Silver"]) and not g.flag(JOHTO, INDIGO),
                "Cold Continue lost the pre-Indigo Silver Wing")
        g.cross(UP, CHAMBER)
        g.place(CHAMBER, 29, 19, UP)
        encounter(g, "LUGIA", 45)
        passed("Cold Continue from", previous or "staged M5 receipt", "through the pre-Indigo Silver gate")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    cases = (curve, labs, opponents, league, defenses, legends, retries, wings)
    parser.add_argument("--case", choices=["audit", "cold", *(fn.__name__ for fn in cases)])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    if args.case in (None, "audit"):
        subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests",
                        "-p", "test_gba_m172_balance.py"], cwd=ROOT, check=True)
        audit(receipt, ids, maps)
    ids = symbols(rom) | ids
    if args.case not in ("audit", "cold"):
        with cartridge(rom, ids, args.out, "m172", Game) as (g, _, _):
            g.maps = maps
            g.begin(KANTO)
            train(g)
            abi(g)
            reset = checkpoint(g)
            for fn in cases:
                if args.case in (None, fn.__name__):
                    fn(g, reset)
    if args.case in (None, "cold"):
        cold_continue(args.previous, rom, ids, maps, args.out)


if __name__ == "__main__":
    main()

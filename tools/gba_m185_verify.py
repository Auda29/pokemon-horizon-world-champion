#!/usr/bin/env python3
"""Check M18.5 dialogue, native battles, Pallet exits and the first Hall save."""

import argparse
from pathlib import Path
import tempfile

from ds_to_gba.dungeons_m165 import FINAL, RIFT
from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, DOWN, UP
from gba_m4_kanto_verify import symbols
from gba_m5_verify import GRAND, HALL, HOENN, LOBBY, STATE, dialogue_bytes, encoded
from gba_m8_verify import KANTO_1F, no_fade, picture
from gba_m9_verify import load_bundle, read, require
from gba_m15_verify import fill
from gba_m86_verify import cartridge, script_text, text_width
from gba_m94a_verify import progress
from gba_m95_verify import GIRATINA
from gba_m132_verify import passed
from gba_m161_verify import save
from gba_m162_verify import checkpoint
from gba_m167_verify import Finale, prepare
from gba_save_restart_test import FLASH_BYTES, Game as Restart


def audit(ids, maps):
    fonts = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    warning = dialogue_bytes("Lv. ") + encoded("70") + b"\x2e"
    for label, fragments in {
        "HorizonM93_SilverAward": ("LUGIA", warning),
        "HorizonM93_WingsDirections": ("SILVER WING", "LUGIA", warning),
        "HorizonM186_MeteorText": ("Birth Island", "DEOXYS", warning),
        "HorizonKanto_Text_CaveGuard": ("MEWTWO", warning),
        "HorizonKanto_Text_CaveGuardOpen": ("MEWTWO", warning),
        "HorizonWorld_RulesText": ("held items", "status", "hazards", "switching"),
        "HorizonWorld_RewardFullText": ("Lobby registrar", "both gifts"),
        "HorizonWorld_SealGreeting": ("seal",),
        "Route111_Text_TrainerHillSign": ("closed", "Gym rematches", "World Stadium"),
        "sHorizonText_OakHome": ("Chikorita", "Cyndaquil", "Totodile", "Bulbasaur",
                                "Charmander", "Squirtle", "all four regions"),
    }.items():
        raw = script_text(maps.rom, ids[label]).replace(b"\xfe", b" ").replace(b"\xfb", b" ")
        width = text_width(maps.rom, fonts, ids, label)
        require(0 < width <= 208, (label, width))
        for word in fragments:
            require((word if isinstance(word, bytes) else dialogue_bytes(word)) in raw, (label, word))
        passed(label, width, "px")


def battle(g, colors, name, out):
    g.gba.press(A)
    g.wait(lambda: g.callback("CB2_InitBattle"), name+" entry", 2400, A)
    g.wait(lambda: g.read("gBattlerControllerFuncs") & ~1 in g.symbols["battle_action_handlers"],
           name+" command menu", 4800, A)
    g.gba.step(20)
    expected = tuple(r | green << 5 | b << 10 for r, green, b in colors)*3
    require(g.gba.read(g.symbols["gPlttBufferUnfaded"]+64, 96) ==
            b"".join(c.to_bytes(2, "little") for c in expected), name+" palette")
    picture(g.shot, out, name)
    passed(name, "live command menu and three palette banks")


def pallet(g, out):
    town = "MAP_PALLET_TOWN"
    g.place(town, 6, 15, UP)
    for x in (5, 4):
        g.face_for_step(UP)
        g.gba.press(UP)
        g.wait(lambda: g.map_is(KANTO_1F) and g.field_control() and no_fade(g), "Pallet entry", 1200)
        g.gba.step(30)
        require(g.tile() == (5, 8), ("Pallet landing", g.tile()))
        require(all(g.map_entry((col, 8)) & 0xFFF == 10 for col in (4, 5)), "Mat graphics or collision")
        if x == 5:
            picture(g.shot, out, "pallet-doormat")
        else:
            g.walk_to((4, 8))
        g.face_for_step(DOWN)
        g.gba.press(DOWN)
        g.wait(lambda: g.map_is(town) and g.field_control() and no_fade(g), "south exit", 1200)
        require(g.tile() == (6, 15), ("Pallet exit", g.tile()))
        passed("Pallet re-entry and exit", x, 8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("/tmp/hz185/screens"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    audit(ids, maps)
    ids = symbols(rom) | ids
    with tempfile.TemporaryDirectory(dir=args.out) as temp:
        out = Path(temp)
        with cartridge(rom, ids, args.out, "m185", Finale) as (g, shot, private):
            prepare(g, shot, maps, receipt["conversion"]["m5_world"], out)
            reset = checkpoint(g)
            progress(g, 159, 174, 175, 192, 193, 194, 195, 200)
            g.place(GIRATINA, 12, 11, UP)
            battle(g, RIFT, "distortion-battle", args.out)
            require(unpack_mon(g.party(0, enemy=True))[5] == ids["SPECIES_GIRATINA_ORIGIN"], GIRATINA)
            reset()
            g.place(GRAND, 7, 6, UP, variables=((STATE, 4),))
            g.verify_contender("Red")
            battle(g, FINAL, "grand-final-battle", args.out)
            reset()
            pallet(g, args.out)
            reset()
            for row in g.world["envoys"][:4]:
                g.set_qualifications(1)
                g.envoy(row, walk=False)
                g.refusal(1)
                passed("One seal recognized at", row["map"])
                reset()
            g.place(HALL, 7, 6, UP, variables=((STATE, 5),))
            g.podium()
            fill(g, "ITEMS", "ITEM_POTION")
            fill(g, "POKE_BALLS", "ITEM_POKE_BALL")
            g.crown(1, pending=True)
            (out / "salute-1.png").replace(args.out / "coronation-full-bag.png")
            # In-memory claims after the Hall autosave were never saved.
            flash = private.with_suffix(".sav").read_bytes()[:FLASH_BYTES]
        for claimed in (False, True):
            with cartridge(rom, ids, args.out, "claim", Finale, flash) as (g, _, private):
                Restart.continue_game(g)
                g.gba.step(90)
                require(g.map_is(LOBBY) and g.titles() == 1 and g.flag(HOENN, 200)
                        and g.save_variable(STATE) == 0 and g.flag(HOENN, 201) == claimed
                        and g.rewards() == [int(claimed)]*2, "Wrong title or gifts on Continue")
                if not claimed:
                    for pocket in ("ITEMS", "POKE_BALLS"):
                        g.free_prize_slot(ids["POCKET_"+pocket])
                g.claim_prizes([0, 0])
                if not claimed:
                    flash = save(g, private)
                passed("Continue with", "claimed" if claimed else "pending", "gifts, exactly one pair")


if __name__ == "__main__":
    main()

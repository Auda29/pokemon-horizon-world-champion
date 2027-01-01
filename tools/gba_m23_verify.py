#!/usr/bin/env python3
"""Exercise the five M23 scenes on a receipt-checked EN or DE M5 bundle.

Run once per language with --bundle DIR --out DIR. Only starting positions,
progress and parties are staged. Controller input drives the events, battles
and native Save. Continue runs in a new libmGBA process.
"""
import argparse
import json
from pathlib import Path
import struct

from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, DOWN, JOHTO, KANTO, LEFT, RIGHT, UP
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m4_sinnoh_campaign_verify import train
from gba_m5_verify import FOLLOWER, dialogue_bytes, dialogue_lines, encoded, linked_trainer_count
from gba_m8_verify import picture
from gba_m9_verify import continue_johto_checkpoint, load_bundle, read, save_fixture, travel
from gba_m86_verify import cartridge, script_text
from gba_m121_verify import Game
from gba_m132_verify import passed
from gba_m162_verify import checkpoint, party
from gba_m163_verify import lead, talk
from gba_m164_verify import storage
from gba_m186_verify import ledger, special
from gba_save_restart_test import HZSV_OFFSET, require

DEN = "MAP_JOHTO_DRAGONS_DEN_SHRINE"
CENTER = "MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F"
ILEX = "MAP_JOHTO_ILEX_FOREST"
FALLS = "MAP_JOHTO_TOHJO_FALLS"
LAB = "MAP_JOHTO_RUINS_OF_ALPH_LAB"
ALPH = "MAP_JOHTO_RUINS_OF_ALPH_OUTSIDE"
EXTERIOR = "MAP_JOHTO_SINJOH_RUINS_EXTERIOR"
STAGE = "MAP_JOHTO_SINJOH_RUINS_MYSTRI_STAGE"
TAG, PAST, CREATION, SPIKY = (1 << bit for bit in range(15, 19))
DRAGONS = (("DIALGA", "ADAMANT_ORB"), ("PALKIA", "LUSTROUS_ORB"), ("GIRATINA", "GRISEOUS_ORB"))
MOVES = ("VOLT_TACKLE", "HELPING_HAND", "SWAGGER", "PAIN_SPLIT")
FATHER = 4


def audit_names(ids, maps, lang):
    de = lang == "de"
    names = ("Sinjoh-Ruinen", "Trysteriumaltar") if de else ("SINJOH RUINS", "MYSTRI STAGE")
    for section, (room, name) in enumerate(zip((EXTERIOR, STAGE), names), 443):
        require(read(maps.rom, "<H", maps.header(room)+20) == (section,), f"{room} met location")
        ptr, = read(maps.rom, "<I", ids["gRegionMapEntries"] + 8*section + 4)
        require(script_text(maps.rom, ptr) == dialogue_bytes(name), f"{room} location name")
    lance, clair, silver = ("Siegfried", "Sandra", "Silber") if de else ("Lance", "Clair", "Silver")
    for table, count, start, names in (
        ("gTrainers", linked_trainer_count(ids), 3152, (lance, clair, silver, "Giovanni")),
        ("gBattlePartners", 6, 5, (silver,)),
    ):
        for slot, name in enumerate(names, start):
            # struct Trainer is 52 bytes and trainerName follows trainerPic.
            entry = ids[table] + (count + slot)*52
            require(script_text(maps.rom, entry+33) == dialogue_bytes(name), f"{table} {slot}: expected {name}")


def catalog_dialogue(lang):
    """Match the exact emitted language, including page breaks and Kurt's updated hint."""
    catalog = Path(__file__).resolve().parents[1] / "l10n/de/campaign_inc.json"
    for row in json.loads(catalog.read_text())["entries"].values():
        key = row["symbol"]
        if key.startswith("HorizonM23_") or key == "HorizonM186_KurtText":
            value = row["tr" if lang == "de" else "en"].removesuffix("$")
            value = value.replace(r"\n", "\n").replace(r"\p", "\r")
            yield key, b"\xfd\x02".join(
                b"".join(encoded(c) if c.isdigit() else dialogue_bytes(c) for c in part)
                for part in value.split("{STR_VAR_1}"))


def audit(ids, maps, lang):
    # The on-frame script has no talking NPC. The early-rival opcode takes
    # LOCALID_NONE and relies on the preceding assignment for RevealTrainer.
    start = ids["HorizonM23_Past"]
    script, = read(maps.rom, f"<{ids['HorizonM23_Return'] - start}s", start)
    guard = struct.pack("<BHHBBBH", ids["SCR_OP_SETVAR"], 0x800F, FATHER,
                        ids["SCR_OP_TRAINERBATTLE"], 0x54, 0, 3155)
    require(script.count(guard) == 1, "Giovanni reveal lacks the adjacent VAR_LAST_TALKED assignment")
    require((ids["MAPSEC_JOHTO_SINJOH_RUINS"], ids["MAPSEC_JOHTO_MYSTRI_STAGE"]) == (443, 444),
            "Sinjoh met locations moved")
    audit_names(ids, maps, lang)
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    names = [script_text(maps.rom, ids["HorizonM23_"+key.title()+"Text"]) for key, _ in DRAGONS]
    labels = dict(catalog_dialogue(lang))
    linked = {k for k in ids if k.startswith("HorizonM23_") and k.endswith("Text")}
    require(linked | {"HorizonM186_KurtText"} == labels.keys(), "M23 ROM and catalog labels differ")
    peak = 0
    for label, expected in labels.items():
        raw = script_text(maps.rom, ids[label])
        require(raw == expected, f"{label} does not match the {lang} catalog")
        for name in names:
            text = raw.replace(b"\xfd\x02", name)
            require(b"\xfd" not in text and all(page.count(b"\xfe") <= 1 for page in text.split(b"\xfb")),
                    f"{label} has an unexpected placeholder or a third line")
            width = max(sum(widths[c] for c in line) for line in dialogue_lines(text))
            require(width <= 208, f"{label} overflows at {width}px")
            peak = max(peak, width)
    passed("Linked reveal, map sections and", len(labels), "texts, peak", peak, "px")


def message(g, key, frames=3600):
    label = "HorizonM23_" + key + "Text"
    g.wait(lambda: g.task("Task_DrawFieldMessage") is not None and g.literal_message_is(label), label, frames, A)


def capture(g, name):
    g.gba.step(400)
    picture(g.shot, g.out, name)


def battle(g, trainer, roster):
    g.wait(lambda: g.callback("CB2_InitBattle"), f"trainer {trainer}", 2400, A)
    g.gba.step(60)
    require(g.read("gTrainerBattleParameter", 16, 2) == trainer, f"Wrong opponent for {trainer}")
    require([m[0] for m in party(g, g.maps)] == roster, f"Wrong party for {trainer}")


def tag(g, win):
    if win:
        train(g)
    g.write(g.symbols["gParties"], g.party()*3)
    g.write(g.symbols["gPartiesCount"], bytes([3]))
    g.visible_actor(5, (5, 11))
    g.gba.press(A)
    if win:
        message(g, "Clair")
        capture(g, "dragons-den")
    g.yes("Silver's invitation", advance=True)
    g.gba.step(210)
    for i in range(3):
        g.gba.press(A, 30)
        g.gba.press(A, 35)
        if i < 2:
            g.gba.press(DOWN, 20)
    battle(g, 3152, [130, 6, 149])
    # Packed TrainerBattleParameter.opponentB is unaligned.
    clair, = struct.unpack("<H", g.gba.read(g.symbols["gTrainerBattleParameter"]+17, 2))
    multi = 1 | (1 << 3) | (1 << 6) | (1 << 15) | (1 << 22)
    require(g.read("gBattleTypeFlags") & multi == multi and clair == 3153
            and [m[0] for m in party(g, g.maps, 18)] == [148, 149, 230], "Missing Clair in 2v2")
    require(g.read("gPartnerTrainerId", 16) == linked_trainer_count(g.symbols) + 5
            and [m[0] for m in party(g, g.maps, 12)] == [461, 94, 6], "Wrong Silver partner for Kanto start")
    if win:
        g.wait(lambda: g.read("gBattlerControllerFuncs") & ~1 in g.symbols["battle_action_handlers"],
               "tag command menu", 4800, A)
        g.gba.step(20)
        picture(g.shot, g.out, "tag-battle")
    else:
        for slot in (1, 2):
            g.wait(lambda: g.task("Task_HandleChooseMonInput") is not None, "replacement", 10000, A)
            g.gba.step(42)
            g.gba.press(RIGHT, 20)
            if slot == 2:
                g.gba.press(DOWN, 20)
            g.gba.press(A, 25)
            g.gba.press(A, 60)
    message(g, "Trust3" if win else "Try", 25000)
    g.settle("Den aftermath")
    require(g.map_is(DEN) and g.read("gBattleOutcome", 8) == (1 if win else 2)
            and ledger(g) == (TAG if win else 0), "Den battle outcome or receipt")
    require(g.read("gPartiesCount", 8) == 3 and all(g.object_tile(i) is None for i in (6, 7)),
            "Den cleanup failed")
    if not win:
        for i in range(3):
            hp, maximum = struct.unpack_from("<HH", g.party(i), 86)
            require(hp == maximum > 0, "Defeat did not restore the party")
    passed("Den 2v2", "victory" if win else "defeat and heal")


def silver(g):
    g.grant_campaign_badges(JOHTO, 8)
    g.campaign_flag(JOHTO, 212, True)
    # Victory Road Silver's Johto trainer defeat slot.
    index = 512 + JOHTO*128 + 939//8
    g.write(g.blocks()[0]+HZSV_OFFSET+index, bytes([g.record()[index] | (1 << (939 % 8))]))
    g.set_qualifications(g.record()[13])
    g.place(DEN, 5, 12, UP)
    tag(g, False)
    tag(g, True)  # Retry without a warp or checkpoint restore.
    require(g.object_tile(5) is None, "Silver remained in the Den")
    g.place(CENTER, 23, 14, UP)
    for attempt in (1, 2):
        g.visible_actor(6, (23, 13))
        g.gba.press(A)
        g.yes("Silver rematch", advance=True)
        battle(g, 3154, [461, 94, 462, 65, 169, 6])
        message(g, "After", 25000)
        g.settle("Indigo aftermath")
        require(g.map_is(CENTER) and ledger(g) == TAG and g.read("gBattleOutcome", 8) == 1, "Silver rematch")
        passed("Indigo rematch", attempt)


def gift(raw, ids, species, item, level):
    pid, _, data, growth, attacks, actual, moves = unpack_mon(raw)
    held = struct.unpack_from("<H", data, growth + 2)[0] & 1023
    require(actual == ids["SPECIES_"+species] and held == ids["ITEM_"+item] and raw[84] == level
            and not raw[19] & 4, f"Wrong {species} gift: species={actual}, item={held}, level={raw[84]}")
    if species == "PICHU_SPIKY_EARED":
        require(pid & 255 < 127, "Expected a female Pichu")
        require(moves == tuple(ids["MOVE_"+key] for key in MOVES) and all(data[attacks+8:attacks+12]),
                "Wrong Pichu moves or empty PP")


def pichu(g):
    lead(g, "PICHU")
    g.place(ILEX, 32, 37, UP)
    g.gba.press(A)
    message(g, "Mouse")
    capture(g, "pichu")
    g.settle("Pichu gift", 4000)
    require(ledger(g) == SPIKY and g.read("gPartiesCount", 8) == 2, "Pichu receipt")
    gift(g.party(1), g.symbols, "PICHU_SPIKY_EARED", "ZAP_PLATE", 30)
    species = g.symbols["SPECIES_PICHU_SPIKY_EARED"]
    info = g.symbols["gSpeciesInfo"] + 264*species
    require(read(g.maps.rom, "<B", info+18) == (127,) and read(g.maps.rom, "<I", info+160) == (0,),
            "Spiky-eared Pichu gender ratio or evolution pointer")
    g.write(g.symbols["gParties"], g.party(1)+g.party())
    g.place(ILEX, 32, 37, UP)
    g.gba.step(38, LEFT)
    g.gba.step(28)
    obj = g.visible_actor(FOLLOWER, (31, 37))
    gfx, = struct.unpack_from("<H", obj, 4)
    require(g.tile() == (30, 37) and obj[35] < 64 and gfx & 0x4FFF == 0x4000 | species,
            "Wrong Pichu follower or spacing")
    picture(g.shot, g.out, "pichu-follower")
    passed("Spiky-eared Pichu, moves, PP, non-evolution and visible follower")


def visit(g):
    talk(g, LAB, 1)
    g.yes("visit Sinjoh", advance=True)
    g.arrived(EXTERIOR)
    require(g.tile() == (14, 22), "Wrong Sinjoh arrival")
    travel(g, g.maps, goal=(24, 9), stairs=True)
    g.cross(UP, STAGE)
    require(g.tile() == (18, 33), "Wrong Mystri arrival")
    g.walk((18, 25))
    g.face_for_step(UP)
    g.visible_actor(1, (18, 24))


def choose(g, choice, screenshot=False):
    g.gba.press(A)
    message(g, "Bond")
    if screenshot:
        capture(g, "mystri-stage")
    message(g, "ThreeSeals")
    g.menu(choice, "Creation trio", advance=True)
    g.yes("welcome the dragon", advance=True)


def sinjoh(g, private):
    lead(g, "ARCEUS")
    visit(g)
    reset = checkpoint(g, 2)
    storage(g, True)
    choose(g, 0)
    message(g, "Full")
    g.settle("full storage")
    require(not ledger(g) and g.read("gPartiesCount", 8) == 6, "Lost choice on PC refusal")
    passed("Full PC refusal")
    g.write(g.read("gPokemonStoragePtr")+4, bytes(80))
    choose(g, 1)
    message(g, "Box")
    g.settle("PC delivery")
    require(ledger(g) == CREATION and unpack_mon(g.gba.read(g.read("gPokemonStoragePtr")+4, 80))[5] == 484,
            "Palkia not sent to reopened PC slot")
    passed("Retry to PC")
    for choice, (species, item) in enumerate(DRAGONS):
        reset()
        choose(g, choice, screenshot=choice == 0)
        message(g, "Farewell", 4000)
        g.settle("creation")
        require(ledger(g) == CREATION and g.read("gPartiesCount", 8) == 2, "Creation receipt")
        gift(g.party(1), g.symbols, species, item, 1)
        passed("Lv. 1", species, item)
    saved = save_fixture(g, private, g.out, "sinjoh")
    g.walk((18, 33))
    g.cross(DOWN, EXTERIOR)
    require(g.tile() == (24, 9), "Wrong return from Mystri Stage")
    travel(g, g.maps, goal=(14, 22), stairs=True)
    g.face_for_step(UP)
    g.gba.press(A)
    g.yes("return to Alph", advance=True)
    g.arrived(ALPH)
    require(g.tile() == (36, 17), "Wrong Alph return")
    visit(g)
    g.gba.press(A)
    message(g, "Farewell")
    g.settle("revisit")
    require(ledger(g) == CREATION and g.read("gPartiesCount", 8) == 2, "Duplicate creation")
    passed("Reciprocal temple, guide return and revisit")
    return saved


def time_hint(g):
    g.run_fixture(special(g, "HorizonM5_SetMythicalFlag", 18) + special(g, "HorizonM5_SetMythicalFlag", 1))
    require(ledger(g) == SPIKY | 2 and unpack_mon(g.party())[5] != 251, "Wrong Celebi hint fixture")
    g.place(ILEX, 32, 37, UP)
    g.gba.press(A)
    message(g, "TimeHint")
    capture(g, "celebi-hint")
    g.settle("Celebi hint")
    require(ledger(g) == SPIKY | 2, "Shrine hint consumed a receipt")
    passed("Celebi hint after Pichu without Celebi in party")


def check_reveal(g, stale):
    require(g.map_is(FALLS) and g.read("gSpecialVar_LastTalked", 16) == stale, "Stale ID did not reach Falls")
    father = g.visible_actor(FATHER, (46, 18))
    require(father[35] < 64 and g.object_tile(5) is None, "Missing Giovanni or lingering Silver")
    # An invalid local ID indexes object 16. Watch its direction byte and
    # both sprite fields (animCmdIndex at +0x2B and data[1] at +0x30)
    # addressed by the localized dialogue's bogus sprite ID at +35.
    alias = g.symbols["gObjectEvents"] + 16*36
    before = g.gba.read(alias, 36)
    anim = g.symbols["gSprites"] + 68*before[35] + 0x2B
    original = g.gba.read(anim, 7)
    # ScriptContext.scriptPtr after applymovement (7) and waitmovement (3).
    wait_pc = g.symbols["EventSnippet_RevealTrainer"] + 10
    g.wait(lambda: g.read("sGlobalScriptContext", offset=8) == wait_pc, "trainer reveal", 1800, A)
    require(g.read("gSpecialVar_LastTalked", 16) == FATHER and g.read("sMovingNpcId", 16) == FATHER,
            f"Giovanni reveal used stale local ID {stale}")
    require(g.gba.read(alias, 36) == before and (before[35] < 64 or g.gba.read(anim, 7) == original),
            f"Trainer reveal changed object 16 or sprite {before[35]} outside the array")


def past(g, stale, win):
    lead(g, "CELEBI")
    if win:
        train(g)
    g.place(ILEX, 32, 37, UP)
    g.write(g.symbols["gSpecialVar_LastTalked"], struct.pack("<H", stale))
    g.gba.press(A)
    g.yes("time travel", advance=True)
    # ProcessPlayerFieldInput clears LastTalked before the on-frame hook.
    # Seed it at the initial lockall, before the first flashback instruction
    # that changes variables, and verify the value again at the challenge.
    g.wait(lambda: g.read("sGlobalScriptContext", offset=8) == g.symbols["HorizonM23_Past"]+1,
           "flashback entry", 1200)
    g.write(g.symbols["gSpecialVar_LastTalked"], struct.pack("<H", stale))
    message(g, "Past")
    message(g, "PastChallenge", 4800)
    if win:
        capture(g, "giovanni")
    check_reveal(g, stale)
    battle(g, 3155, [34, 31, 430, 115, 464])
    if win:
        message(g, "Silence", 15000)
    g.settle("return to shrine", 15000)
    require(g.map_is(ILEX) and g.tile() == (32, 37) and g.read("gBattleOutcome", 8) == (1 if win else 2)
            and ledger(g) == (PAST if win else 0), "Giovanni outcome, receipt or return warp")
    hp, maximum = struct.unpack_from("<HH", g.party(), 86)
    require(0 < hp <= maximum and (win or hp == maximum), "Party not healed after defeat")
    passed("Giovanni", "win" if win else "loss", "and clean reveal from", stale)


def verify(bundle, out, case=None):
    out.mkdir(exist_ok=True, parents=True)
    rom, receipt, ids, maps = load_bundle(bundle)
    lang = receipt["lang"]
    audit(ids, maps, lang)
    if case == "audit":
        return
    ids = symbols(rom) | ids
    saved = None
    with cartridge(rom, ids, out, "m23", Game) as (g, shot, private):
        g.maps, g.shot, g.out = maps, shot, out
        g.begin(KANTO)
        reset = checkpoint(g)
        if case in (None, "silver"):
            silver(g)
        if case in (None, "past"):
            reset()
            time_hint(g)
            for stale in (0, 2, 9):
                reset()
                past(g, stale, win=stale == 9)
        if case in (None, "sinjoh"):
            reset()
            saved = sinjoh(g, private)
        if case in (None, "pichu"):
            reset()
            pichu(g)
    if saved:
        fresh_process(continue_johto_checkpoint, rom, ids, out, "sinjoh-continue", STAGE, (18, 25), *saved)
        passed("Cold Continue on Mystri Stage with Giratina")
    print(f"M23 {lang}: {case or '5/5 scenes'} passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case", choices=("audit", "silver", "past", "sinjoh", "pichu"))
    args = parser.parse_args()
    verify(args.bundle, args.out, args.case)


if __name__ == "__main__":
    main()

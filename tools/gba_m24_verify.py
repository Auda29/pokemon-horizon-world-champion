#!/usr/bin/env python3
"""Exercise the M24 Battle Zone on an audited M5 bundle with libmGBA.

Run once per language with --bundle DIR --swap-bundle OTHER_DIR --out DIR.
Only starting positions, progress, parties and stale object origins are staged.
Controller input drives events, battles and native Save. Cold Continue always
runs in a new process. Omit --swap-bundle for a single-language smoke test.
"""
import argparse
import json
from pathlib import Path
import struct

from ds_to_gba.regional_music_m189 import SONGS
from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, B, DOWN, KANTO, LEFT, RIGHT, UP
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m4_sinnoh_campaign_verify import train
from gba_m5_verify import (FOLLOWER, OBJECT_TEMPLATES_OFFSET, OBJECT_TEMPLATE_SIZE, dialogue_bytes, dialogue_lines,
                           encoded, linked_trainer_count, select_tag_party)
from gba_m8_verify import no_fade, picture
from gba_m9_verify import event_flag, load_bundle, read, save_fixture
from gba_m86_verify import cartridge, script_text
from gba_m121_verify import Game
from gba_m132_verify import passed
from gba_m162_verify import checkpoint, playing
from gba_m163_verify import talk
from gba_m182_verify import audit_build_log
from gba_m186_verify import ledger
from gba_save_restart_test import Game as SaveGame, SECTOR_BYTES, SECTORS_PER_SLOT, require

FIGHT = "MAP_SINNOH_FIGHT_AREA"
SURVIVAL = "MAP_SINNOH_SURVIVAL_AREA"
CLUB = "MAP_SINNOH_SURVIVAL_AREA_BATTLEGROUND"
FIRST = "MAP_SINNOH_STARK_MOUNTAIN_ROOM1"
CHAMBER = "MAP_SINNOH_STARK_MOUNTAIN_ROOM3"
TAG, EPILOGUE = 1 << 19, 1 << 20
CAUGHT, HIDE, MET, STONE, RETURNED = range(0x3020, 0x3025)
# Independent of the conversion receipt. Include both pre-existing objects
# whose visibility changed and Looker, who only appears during the arrest.
ACTORS = {
    FIGHT: {13: (24, 18), 14: (23, 16), 15: (25, 16)},
    SURVIVAL: {6: (15, 20)},
    CLUB: {2: (7, 6), 5: (1, 3), 6: (12, 3), 7: (12, 6), 8: (4, 6)},
    CHAMBER: {1: (5, 7), 2: (6, 4), 5: (5, 6), 6: (7, 6), 7: (6, 5), 8: (8, 5)},
}
# Trainer order 3156..3165, then partners 6 and 7.
EN = ("Flint", "Volkner", "Barry", "Mars", "Jupiter", "Cheryl", "Riley", "Mira", "Marley", "Buck", "Barry", "Buck")
DE = ("Ignaz", "Volkner", "Barry", "Mars", "Jupiter", "Raissa", "Urs", "Orisa", "Charlie", "Avenaro", "Barry", "Avenaro")
TEAMS = {
    3156: (392, 467, 78), 3157: (466, 135, 405), 3158: (398, 419, 78, 214, 143, 395),
    3159: (437, 42, 432), 3160: (437, 42, 435), 3161: (242, 426, 202, 297, 321),
    3162: (448, 217, 376, 373, 359), 3163: (65, 474, 94, 468, 462),
    3164: (59, 461, 101, 169, 291), 3165: (344, 213, 197, 324, 477),
}
PARTNERS = {3156: (6, (398, 214, 395)), 3159: (7, (344, 213, 324))}
MUSIC = {3156: "SINNOH_ELITE", 3158: "SINNOH_RIVAL", 3159: "COMMANDER"}
BASELINE = dict(iwram_used_bytes=27240, ewram_used_bytes=224534, save_block1_bytes=14144, hzsv_v3_bytes=1024)


def catalog_dialogue(lang):
    root = Path(__file__).resolve().parents[1] / "l10n/de"
    for file in ("campaign_inc.json", "campaign_py_1.json"):
        for row in json.loads((root / file).read_text())["entries"].values():
            key = row["symbol"]
            if key.startswith("HorizonM24_") or key == "HorizonM94_BuckText":
                value = row["tr" if lang == "de" else "en"].removesuffix("$")
                value = value.replace(r"\n", "\n").replace(r"\p", "\r")
                yield key, b"".join(encoded(c) if c.isdigit() else dialogue_bytes(c) for c in value)


def audit_names(ids, rom, names):
    for table, count, start, group in (("gTrainers", linked_trainer_count(ids), 3156, names[:10]),
                                       ("gBattlePartners", 8, 6, names[10:])):
        for slot, name in enumerate(group, start):
            # struct Trainer is 52 bytes, trainerName follows trainerPic.
            entry = ids[table] + (count + slot)*52
            require(script_text(rom, entry+33) == dialogue_bytes(name), f"{table} {slot}: expected {name}")


def audit(receipt, ids, maps):
    lang = receipt["lang"]
    require(lang in ("en", "de"), "Expected EN or DE")
    for field, expected in BASELINE.items():
        require(receipt["measured"][field] == expected, f"{field} changed from M23")
    masks = {room: sum(1 << (lid-1) for lid in actors) for room, actors in ACTORS.items()}
    require(receipt["conversion"]["m5_world"]["m24"]["continue_masks"] == masks, "Wrong Continue masks")
    audit_names(ids, maps.rom, DE if lang == "de" else EN)
    labels = dict(catalog_dialogue(lang))
    linked = {k for k in ids if k.startswith("HorizonM24_") and k.endswith("Text")}
    require(len(linked) == 45 and linked | {"HorizonM94_BuckText"} == labels.keys(), "M24 labels differ")
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    peak = 0
    for label, expected in labels.items():
        raw = script_text(maps.rom, ids[label])
        require(raw == expected, f"{label} does not match the {lang} catalog")
        require(all(page.count(b"\xfe") <= 1 for page in raw.split(b"\xfb")), f"{label} third line")
        width = max(sum(widths[c] for c in line) for line in dialogue_lines(raw))
        require(width <= 208, f"{label} overflows at {width}px")
        peak = max(peak, width)
    passed(lang, "M23 RAM/save sizes, masks, 12 names and", len(labels), "texts, peak", peak, "px")


def actors(g, room, visible):
    require(g.map_is(room), f"Left {room}")
    for lid, point in ACTORS[room].items():
        if lid in visible:
            obj = g.visible_actor(lid, point)
            require(struct.unpack_from("<hh", obj, 12) == (point[0]+7, point[1]+7),
                    f"{room} #{lid} stale origin")
        else:
            require(g.object_tile(lid) is None, f"{room} #{lid} still present")


def save(g, room, slug, visible):
    """Simulate stale residents without changing their current tiles or flags.

    A normal same-build save already has correct actor positions, even if a
    Continue mask is missing. Change only initialCoords in the native save,
    then require the ROM to respawn each affected actor on cold load.
    """
    actors(g, room, visible)
    base = g.symbols["gObjectEvents"]
    origins = {}
    for i in range(16):
        addr = base + i*36
        obj = g.gba.read(addr, 36)
        if obj[0] & 1 and obj[8] in visible:
            origins[addr+12] = obj[12:16]
            g.write(addr+12, bytes(4))
    require(len(origins) == len(visible), f"Missing {slug} residents")
    saved = save_fixture(g, g.private, g.out, slug)
    flash, snapshot, _ = saved
    # Native Save rotates sectors. Confirm that these stale origins reached
    # the current generation on FLASH, not just the transient field array.
    slot = snapshot["save_counter"] % 2
    first = slot * SECTORS_PER_SLOT * SECTOR_BYTES
    sector, = (i for i in range(first, first + SECTORS_PER_SLOT * SECTOR_BYTES, SECTOR_BYTES)
               if struct.unpack_from("<H", flash, i + SECTOR_BYTES - 12) == (1,))
    objects = sector + OBJECT_TEMPLATES_OFFSET - 16*36
    for addr, data in origins.items():
        offset = objects + addr - base
        require(flash[offset-4:offset+4] == g.gba.read(addr-4, 4)+bytes(4), f"{slug} stale origin not saved")
        g.write(addr, data)
    g.saves.append((room, slug, visible, g.tile(), *saved))


def templates(g, room):
    """Check all masked entries, including hidden actors and language-specific script pointers."""
    events = g.read("gMapHeader", offset=4)
    compiled = g.gba.read32(g.gba.core, events+4)
    saved = g.blocks()[0] + OBJECT_TEMPLATES_OFFSET
    for lid in ACTORS[room]:
        offset = (lid-1) * OBJECT_TEMPLATE_SIZE
        template = g.gba.read(compiled+offset, OBJECT_TEMPLATE_SIZE)
        require(template[0] == lid and g.gba.read(saved+offset, OBJECT_TEMPLATE_SIZE) == template,
                f"{room} #{lid} stale Continue template")


def resume(rom, ids, out, room, slug, visible, point, flash, snapshot, party):
    with cartridge(rom, ids, out, slug, Game, flash=flash) as (g, shot, _):
        actual = SaveGame.continue_game(g)
        g.wait(lambda: g.field_control() and no_fade(g), "cold fade", 1200)
        require(actual == snapshot and g.tile() == point and g.gba.read(ids["gParties"], 600) == party,
                f"{slug}: cold Continue changed save, position or party")
        actors(g, room, visible)
        templates(g, room)
        g.gba.step(80)
        picture(shot, out, slug)
        # Leave the restored tile after the map popup clears. Each save has
        # two walkable tiles to the east, including both chamber states.
        g.gba.step(150)
        x, y = point
        g.face_for_step(RIGHT)
        g.gba.step(25, RIGHT)
        g.gba.step(45)
        g.visible_actor(FOLLOWER, (x+1, y))
        require(g.tile() == (x+2, y) and g.follower() == unpack_mon(g.party())[5],
                f"{slug}: wrong follower or spacing")
        picture(shot, out, slug+"-follower")
        passed(slug, "cold Continue and follower")


def message(g, key, shot=None, *, m94=False, frames=3600):
    label = ("HorizonM94_" if m94 else "HorizonM24_") + key + "Text"
    g.wait(lambda: g.task("Task_DrawFieldMessage") is not None and g.literal_message_is(label), label, frames, A)
    if shot:
        g.gba.step(400)
        picture(g.shot, g.out, shot)


def roster(g, offset):
    # Wobbuffet has only reactive moves, so do not require a fixed-power attack.
    return tuple(s for i in range(offset, offset+6) if (s := unpack_mon(g.party(i))[5]))


def opponents(g, trainer):
    require(g.read("gTrainerBattleParameter", 16, 2) == trainer and roster(g, 6) == TEAMS[trainer],
            f"Wrong opponent or party for {trainer}")
    theme = MUSIC.get(trainer, "SINNOH_TRAINER")
    require(playing(g, SONGS["MUS_HORIZON_VS_"+theme]), f"{trainer} expected {theme}")
    if trainer in PARTNERS:
        slot, team = PARTNERS[trainer]
        # Packed TrainerBattleParameter.opponentB is unaligned.
        other, = struct.unpack("<H", g.gba.read(g.symbols["gTrainerBattleParameter"]+17, 2))
        multi = 1 | (1 << 3) | (1 << 6) | (1 << 15) | (1 << 22)
        require(g.read("gBattleTypeFlags") & multi == multi and other == trainer+1
                and roster(g, 18) == TEAMS[trainer+1], "Wrong second opponent or missing 2v2 flags")
        require(g.read("gPartnerTrainerId", 16) == linked_trainer_count(g.symbols)+slot
                and roster(g, 12) == team, "Wrong tag partner")


def partner_sprite(g, name):
    """Check the partner's first displayed frame in OBJ VRAM and palette RAM."""
    ids = g.symbols
    image = ids["gTrainerBackPic_Horizon"+name]
    for i in range(64):
        sprite = g.gba.read(ids["gSprites"] + i*68, 68)
        images, = struct.unpack_from("<I", sprite, 12)
        if sprite[62] & 5 == 1 and images and g.gba.read(images, 4) == struct.pack("<I", image):
            attr, = struct.unpack_from("<H", sprite, 4)
            require(struct.unpack_from("<hh", sprite, 32) == (90, 80), name+" partner position")
            # Hoenn opens on frame 3, Kanto on frame 0.
            first = image + (3*2048 if name == "Buck" else 0)
            require(g.gba.read(0x06010000 + (attr & 1023)*32, 2048) == g.gba.read(first, 2048),
                    name+" back pixels")
            require(g.gba.read(0x05000202 + (attr >> 12)*32, 30) ==
                    g.gba.read(ids["gTrainerBackPicPalette_Horizon"+name]+2, 30), name+" back palette")
            return
    raise ValueError(f"{name} missing partner back sprite")


def challenge_text(trainer, names):
    """Expected expanded trainer classes, names and grammar before line wrapping."""
    de = names == DE
    classes = ("Top Vier", "Arenaleiter", "RIVALE", "Commander", "Commander") if de else (
        "ELITE FOUR", "LEADER", "RIVAL", "COMMANDER", "COMMANDER")

    def title(index):
        cls = classes[index] if index < 5 else ("PKMN Trainer" if de else "PKMN TRAINER")
        return cls + " " + names[index]

    label = title(trainer-3156)
    if trainer in PARTNERS:
        label += (" und " if de else " and ") + title(trainer-3155)
    if de:
        text = label + (" möchten kämpfen!" if trainer in PARTNERS else " möchte kämpfen!")
    else:
        text = "You are challenged by " + label + "!"
    return dialogue_bytes(text).replace(dialogue_bytes("PKMN"), b"\x53\x54")


def battle(g, trainer, shot=None):
    g.wait(lambda: g.callback("CB2_InitBattle"), f"trainer {trainer}", 2400, A)
    g.gba.step(60)
    opponents(g, trainer)
    if shot:
        expected = challenge_text(trainer, g.names)

        def challenge():
            raw = g.gba.read(g.symbols["gDisplayedStringBattle"], 160).split(b"\xff", 1)[0]
            lines = [line.replace(b"\x39", b"\x00") for line in dialogue_lines(raw) if line]
            return b"\x00".join(lines) == expected

        g.wait(challenge, f"localized challenge {trainer}", 4800)
        g.gba.step(400)
        if trainer in PARTNERS:
            partner_sprite(g, "Barry" if trainer == 3156 else "Buck")
        picture(g.shot, g.out, shot)


def team(g, strong=True):
    # Synchronize boxed hpLost with the healed diagnostic party before Save.
    g.run_fixture(struct.pack("<BH", g.symbols["SCR_OP_SPECIAL"], g.symbols["SPECIAL_HealPlayerParty"]))
    if strong:
        train(g)
    g.write(g.symbols["gParties"], g.party()*3)
    g.write(g.symbols["gPartiesCount"], b"\x03")


def fight(g):
    g.place(SURVIVAL, 15, 21, UP)
    actors(g, SURVIVAL, ())
    g.place(FIGHT, 24, 19, UP)
    save(g, FIGHT, "fight-area", (13, 14, 15))
    g.gba.press(A)
    message(g, "Late", "fight-area-tag")
    g.yes("too few", advance=True)
    message(g, "Three")
    g.settle("too few")
    team(g, strong=False)
    g.gba.press(A)
    g.yes("choose then cancel", advance=True)
    g.wait(lambda: g.task("Task_HandleChooseMonInput") is not None, "party picker", 1800)
    g.gba.step(40)
    g.gba.press(B)
    g.settle("cancel party picker")
    require(not ledger(g) and g.read("gPartiesCount", 8) == 3, "Cancel consumed the tag or party")
    actors(g, FIGHT, (13, 14, 15))
    for win in (False, True):
        if win:
            team(g)
        g.gba.press(A)
        g.yes("Barry's invitation", advance=True)
        select_tag_party(g)
        battle(g, 3156, "fight-area-battle" if win else None)
        if not win:
            for slot in (1, 2):
                g.wait(lambda: g.task("Task_HandleChooseMonInput") is not None, "replacement", 10000, A)
                g.gba.step(42)
                g.gba.press(RIGHT, 20)
                if slot == 2:
                    g.gba.press(DOWN, 20)
                g.gba.press(A, 25)
                g.gba.press(A, 60)
        message(g, "Challenge" if win else "Retry", frames=25000)
        g.settle("tag aftermath")
        require(g.read("gBattleOutcome", 8) == (1 if win else 2) and ledger(g) == (TAG if win else 0)
                and g.read("gPartiesCount", 8) == 3, "Fight Area outcome, party or bit 19")
        actors(g, FIGHT, () if win else (13, 14, 15))
        if not win:
            for i in range(3):
                hp, maximum = struct.unpack_from("<HH", g.party(i), 86)
                require(hp == maximum > 0, "Defeat did not restore the party")
        passed("Fight Area", "retry victory" if win else "cancel and loss")
    g.place(SURVIVAL, 15, 21, UP)
    save(g, SURVIVAL, "survival", (6,))
    rematches(g, SURVIVAL, 6, 3158, "Lap", "barry-rematch")


def rematches(g, room, lid, trainer, after, shot):
    # Native tag healing caps Ice Beam at 10 PP. Stage enough for both
    # wins before the first invitation, without touching the party between them.
    g.set_fixture_moves((58, 0, 0, 0))
    before = ledger(g)
    for attempt in (1, 2):
        g.visible_actor(lid, ACTORS[room][lid])
        g.gba.press(A)
        g.yes(shot, advance=True)
        battle(g, trainer, shot if attempt == 1 else None)
        message(g, after, frames=25000)
        g.settle(shot)
        require(g.map_is(room) and ledger(g) == before and g.read("gBattleOutcome", 8) == 1,
                f"{shot} attempt {attempt}")
    passed(shot, "two consecutive victories")


def heatran(g, awake, prior=0):
    actors(g, CHAMBER, (2,) if awake else ())
    require(event_flag(g, HIDE) != awake and ledger(g) == prior | EPILOGUE, "Heatran visibility or bit 20")
    if awake:
        gfx, = struct.unpack_from("<H", g.visible_actor(2, (6, 4)), 4)
        require(gfx == 0x4000 | 485, "Wrong Heatran graphics")


def stark(g, legacy=False, caught=False):
    prior = ledger(g)
    require(prior in (0, TAG), "Unexpected pre-epilogue progress")
    team(g)
    if not legacy:
        talk(g, FIRST, 1)
        message(g, "Buck", "stark-hint", m94=True)
        g.settle("Room 1 hint")
        require(event_flag(g, MET) and not event_flag(g, STONE) and g.object_tile(1) is None,
                "Room 1 Buck did not leave for the chamber")
    flags = (MET, STONE, RETURNED, CAUGHT) if caught else (MET, STONE, RETURNED) if legacy else ()
    g.place(CHAMBER, 6, 7, LEFT, flags=flags)
    require(ledger(g) == prior and event_flag(g, HIDE) and event_flag(g, RETURNED) == legacy,
            "Wrong pre-arrest state")
    actors(g, CHAMBER, (1, 5, 6, 7))
    if not legacy:
        save(g, CHAMBER, "stark", (1, 5, 6, 7))
    g.gba.press(A)
    message(g, "Scheme", None if legacy else "stark-epilogue")
    g.yes("Buck's invitation", advance=True)
    select_tag_party(g)
    battle(g, 3159, None if legacy else "stark-battle")
    message(g, "Quit", frames=25000)
    require(g.read("gBattleOutcome", 8) == 1 and ledger(g) == prior, "Premature arrest or tag defeat")
    message(g, "Arrest", None if legacy else "stark-arrest")
    g.visible_actor(8, (7, 5))
    g.visible_actor(7, (6, 5))
    require(all(g.object_tile(i) is None for i in (2, 5, 6)) and ledger(g) == prior, "Wrong arrest actors or bit 20")
    message(g, "Escort")
    if legacy:
        message(g, "Safe")
        message(g, "QuietMountain" if caught else "Awake")
    else:
        message(g, "Stone", m94=True)
    g.settle("Stark departure")
    require(event_flag(g, MET) and event_flag(g, STONE) and event_flag(g, RETURNED) == legacy
            and event_flag(g, CAUGHT) == caught, "M94 quest state changed incorrectly")
    # Inspect before any warp. A map reload would conceal a missing addobject.
    heatran(g, legacy and not caught, prior)
    if legacy:
        if not caught:
            picture(g.shot, g.out, "stark-restored")
        passed("Legacy arrest", "after capture" if caught else "with immediate Heatran")
        return
    g.place(CLUB, 6, 6, RIGHT)
    g.visible_actor(2, (7, 6))
    g.gba.press(A)
    message(g, "ReturnStone", "battleground-return", m94=True)
    g.settle("stone return")
    require(event_flag(g, RETURNED), "Buck did not return the Magma Stone")
    g.place(CHAMBER, 6, 7, LEFT)
    heatran(g, True, prior)
    save(g, CHAMBER, "heatran", (2,))
    passed("Fresh arrest, Magma Stone return and awake Heatran")


def club(g, standalone=False):
    if standalone:
        team(g)
    g.place(CLUB, 7, 4, DOWN, flags=(MET, STONE, RETURNED) if standalone else ())
    save(g, CLUB, "battleground", (2, 5, 6, 7, 8))
    picture(g.shot, g.out, "battleground-overview")
    for tid, (lid, after) in enumerate(((5, "Rest"), (6, "Aura"), (7, "Learn"), (8, "Speed"), (2, "Defense")), 3161):
        x, y = ACTORS[CLUB][lid]
        g.place(CLUB, x, y+1, UP)
        rematches(g, CLUB, lid, tid, after, "battleground-"+EN[tid-3156].lower())


def verify(bundle, out, case=None, swap_bundle=None, build_log=None):
    out.mkdir(exist_ok=True, parents=True)
    rom, receipt, ids, maps = load_bundle(bundle)
    lang = receipt["lang"]
    audit(receipt, ids, maps)
    if build_log:
        audit_build_log(build_log, receipt["measured"])
    if case == "audit":
        return
    ids = symbols(rom) | ids
    saves = []
    with cartridge(rom, ids, out, "m24", Game) as (g, shot, private):
        g.maps, g.shot, g.out, g.private, g.saves = maps, shot, out, private, saves
        g.names = DE if lang == "de" else EN
        g.begin(KANTO)
        reset = checkpoint(g)
        if case in (None, "fight"):
            fight(g)
        # Keep native Save generations monotonic across the two arcs. A core
        # checkpoint restores RAM but leaves newer FLASH slots on disk.
        if case in (None, "stark", "club"):
            if case != "club":
                stark(g)
            if case != "stark":
                club(g, standalone=case == "club")
        if case in (None, "legacy"):
            for caught in (False, True):
                reset()
                stark(g, legacy=True, caught=caught)
    if case is None:
        require({row[0] for row in saves} == ACTORS.keys(), "Missing cold Continue location")
    targets = [(rom, ids, "continue")]
    if saves and swap_bundle:
        other, report, swapped, linked = load_bundle(swap_bundle)
        require(report["lang"] != lang, "Swap bundle must be the opposite language")
        audit(report, swapped, linked)
        targets.append((other, symbols(other) | swapped, "swap-"+report["lang"]))
    for target, table, suffix in targets:
        for room, slug, *args in saves:
            fresh_process(resume, target, table, out, room, slug+"-"+suffix, *args)
    print(f"M24 {lang}: {case or '4/4 scenes'} passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--swap-bundle", type=Path)
    parser.add_argument("--build-log", type=Path, help="Check diagnostics and linked size for --bundle")
    parser.add_argument("--case", choices=("audit", "fight", "stark", "legacy", "club"))
    args = parser.parse_args()
    verify(args.bundle, args.out, args.case, args.swap_bundle, args.build_log)


if __name__ == "__main__":
    main()

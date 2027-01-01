#!/usr/bin/env python3
"""Exercise M5 party construction, battle music and script fanfares in libmGBA."""

import argparse
import ctypes
from pathlib import Path
import struct

from ds_to_gba.regional_music_m189 import SONGS
from ds_to_gba.sinnoh_campaign import EVENTS
from ds_to_gba.sinnoh_gyms import GYMS
from ds_to_gba.sinnoh_story import GIFTS
from gba_m5_verify import linked_trainer_count
from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, JOHTO, KANTO, SINNOH
from gba_m4_kanto_verify import symbols
from gba_m4_sinnoh_campaign_verify import train
from gba_m4_sinnoh_gyms_verify import set_slot
from gba_m9_verify import load_bundle, read, require
from gba_m14_verify import start_region
from gba_m56_playtest import _elf_symbols
from gba_m86_verify import cartridge
from gba_m95_verify import open_floor, setvar
from gba_save_restart_test import HZSV_OFFSET

# Existing song table indices. The player pointer is checked against the
# cartridge's song header, including victory music started outside map BGM.
HEAL, ITEM, TMHM = 368, 370, 372
GYM, KANTO_GYM, DEOXYS, LEGEND = 477, 508, 551, 553
JOHTO_GYM, ROCKET, LANCE_RED, HO_OH, LUGIA = 620, 621, 622, 623, 624
GALACTIC, CYRUS, CYNTHIA, DIALGA_PALKIA = 634, 635, 636, 637


def checkpoint(game, slot=1):
    """Reuse an isolated post-starter checkpoint in the temporary cartridge directory."""
    save, load = game.gba.lib.mCoreSaveState, game.gba.lib.mCoreLoadState
    for func in (save, load):
        func.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
        func.restype = ctypes.c_bool
    require(save(game.gba.core, slot, 0), "Cannot checkpoint the field")

    def restore():
        require(load(game.gba.core, slot, 0) and game.field_control(), "Cannot restore the field")

    return restore


def playing(game, number):
    song = game.read("gSongTable", offset=number * 8)
    player = game.read("gSongTable", 16, number * 8 + 4)
    info = game.read("gMPlayTable", offset=player * 12)
    status = game.gba.read32(game.gba.core, info + 4)
    return (game.gba.read32(game.gba.core, info) == song and status & 0xFFFF
            and not status & 0x80000000)


def start_label(game, address):
    ids = game.symbols
    if isinstance(address, str):
        address = ids[address]
    game.start_fixture(struct.pack("<BBI", ids["SCR_OP_LOCKALL"], ids["SCR_OP_GOTO"], address))


def party(game, maps, offset=6):
    result = []
    for slot in range(offset, offset + 6):
        raw = game.party(slot)
        _, _, data, growth, attacks, species, moves = unpack_mon(raw)
        if not species:
            continue
        item = struct.unpack_from("<H", data, growth + 2)[0] & 1023
        # MoveInfo packs type, category and power into the halfword at +10.
        damaging = []
        for i, move in enumerate(moves):
            if not move:
                continue
            flags, = read(maps.rom, "<H", game.symbols["gMovesInfo"] + 64 * move + 10)
            if (flags >> 5) & 3 in (1, 2) and flags >> 7 > 1 and data[attacks + 8 + i]:
                damaging.append(move)
        require(damaging, f"No live attack for {species} L{raw[84]} moves {moves}")
        result.append((species, raw[84], moves, item))
    require(result, "Missing party")
    return result


def trainer_fixture(game, maps, restore):
    ids = game.symbols
    # Trainerbattle_no_intro, including the skip-flag and continue bits.
    # Only substitute the opponent ID in the linked Lake Verity command.
    start = ids["HorizonM3_LakeChallenge"] - 0x08000000
    at = maps.rom.index(struct.pack("<BBBH", ids["SCR_OP_TRAINERBATTLE"], 0x94, 0, 864), start, start + 80)
    command = maps.rom[at:at+41]
    require(len(command) == 41, "Trainer command truncated")

    def fight(tid, badges, track=None, *, qualifications=0, choice=1):
        restore()
        for region in range(4):
            game.grant_campaign_badges(region, max(0, min(8, badges - 8*region)))
        game.campaign_flag(SINNOH, 229, choice & 1)
        game.campaign_flag(SINNOH, 230, choice & 2)
        game.set_qualifications((1 << qualifications) - 1)
        if tid == 893:
            game.campaign_flag(JOHTO, 212, True)
        if tid == 864:
            start_label(game, "HorizonM3_LakeChallenge")
        else:
            if tid == 271:
                game.write(ids["gParties"] + 100, game.campaign_party)
                game.write(ids["gPartiesCount"], b"\x02")
            game.start_fixture(bytes([ids["SCR_OP_LOCKALL"]]) + command[:3] + struct.pack("<H", tid)
                               + command[5:] + bytes([ids["SCR_OP_RELEASEALL"]]))
        game.wait(lambda: game.callback("CB2_InitBattle"), f"trainer {tid}", 2400, A)
        require(game.read("gTrainerBattleParameter", 16, 2) == tid, f"Wrong trainer {tid}")
        game.gba.step(40)
        if track:
            require(playing(game, track), f"Trainer {tid} expected song {track}, got {game.read('sCurrentMapMusic', 16)}")
        return party(game, maps)

    return fight


def barry(fight):
    for choice, starter in enumerate((390, 393, 387), 1):
        for badges, level, stage in ((0, 7, 0), (4, 23, 1), (8, 39, 2), (24, 66, 2)):
            team = fight(864, badges, choice=choice, qualifications=2 if badges == 24 else 0)
            require(len(team) == 1 and team[0][:2] == (starter + stage, level), f"Barry {choice}: {team}")
            print("PASS Lake Verity", choice, team)


def battles(game, maps, restore):
    ids = game.symbols
    fight = trainer_fixture(game, maps, restore)
    for name, tid, badges, target, level, ace, moves, song in (
        ("Will", 876, 8, 178, 41, None, (), JOHTO_GYM),
        ("Tate & Liza", 271, 10, 178, 41, 338, ("PSYCHIC",), GYM),
        ("Roxanne", 265, 8, 345, 39, 299, ("ROCK_TOMB",), GYM),
        ("Phoebe", 262, 24, 354, 82, 477, (), None),
        ("Misty", 882, 4, 121, 28, 121, ("WATER_PULSE",), KANTO_GYM),
        ("Surge", 883, 4, 26, 28, 26, ("SHOCK_WAVE",), KANTO_GYM),
        ("Bugsy", 865, 1, 14, None, 123, ("U_TURN",), JOHTO_GYM),
        ("Steven", 804, 24, 376, None, 376, ("METEOR_MASH", "EARTHQUAKE", "PSYCHIC", "SHADOW_BALL"), None),
        ("Lance", 880, 8, 149, None, 149, ("OUTRAGE",), LANCE_RED),
        ("Red", 893, 16, 25, None, 25, ("VOLT_TACKLE", "THUNDERBOLT"), LANCE_RED),
        ("Blue", 888, 7, 59, None, 59, ("FLAMETHROWER",), KANTO_GYM),
        ("Blaine", 887, 6, 59, None, 59, ("FLAMETHROWER",), KANTO_GYM),
        ("Clair", 871, 7, 230, None, 230, ("DRAGON_PULSE",), JOHTO_GYM),
        ("Morty", 867, 3, 94, None, 94, ("SHADOW_BALL",), JOHTO_GYM),
        ("Wattson", 267, 6, 310, 36, 310, ("THUNDERBOLT",), GYM),
        ("Falkner", 856, 4, 17, None, 17, ("ROOST",), JOHTO_GYM),
        ("Cynthia", 1916, 8, 445, None, 445, ("EARTHQUAKE", "DRAGON_CLAW"), CYNTHIA),
        ("Roark", 1904, 0, 408, None, 408, ("ROCK_SLIDE",), SONGS["MUS_HORIZON_VS_SINNOH_GYM"]),
    ):
        team = fight(tid, badges, song, qualifications=3 if tid == 262 else 0)
        # Check the formerly passive party members directly, including those
        # that are not the last member of their team.
        repair = {178: "PSYCHIC", 345: "ROCK_SLIDE", 354: "SHADOW_BALL", 14: "POISON_STING"}.get(target)
        require(any(s == target and (not level or lv == level)
                    and (not repair or ids["MOVE_" + repair] in known)
                    for s, lv, known, _ in team), f"{name}: {team}")
        require(not ace or team[-1][0] == ace, f"{name} ace: {team}")
        require(all(ids["MOVE_" + m] in team[-1][2] for m in moves), f"{name} signature: {team}")
        if tid in (887, 888):
            require(all(s != 58 for s, *_ in team), name + " still has Growlithe")
        if tid == 893:
            require(len(team) == 6 and {s for s, *_ in team} == {25, 131, 143, 3, 6, 9}
                    and team[-1][3] == ids["ITEM_LIGHT_BALL"]
                    and all(m[1] < team[-1][1] for m in team[:-1]), f"Red: {team}")
        print("PASS", name, "song", song, "party", team)
    barry(fight)
    for tid in range(1392, 1400):
        team = fight(tid, 8, KANTO_GYM)
        print("PASS Kanto rematch", tid, KANTO_GYM, team[-1])
    for tid in (*range(872, 876), *range(890, 893), *range(1922, 1932), 1936):
        if tid < 1904:
            song, victory = ROCKET, SONGS["MUS_HORIZON_JOHTO_VICTORY_TRAINER"]
        elif 1927 <= tid <= 1929:
            song, victory = CYRUS, SONGS["MUS_HORIZON_VICTORY_CYRUS"]
        else:
            song = GALACTIC if tid == 1936 else SONGS["MUS_HORIZON_VS_COMMANDER"]
            victory = SONGS["MUS_HORIZON_VICTORY_GALACTIC"]
        team = fight(tid, 6, song)
        if tid == 875:
            require(team[-1][0] == 229, f"Archer: {team}")
        if tid == 1929:
            require([m[0] for m in team] == [229, 430, 130, 169, 461], f"Cyrus: {team}")
        game.wait(lambda: playing(game, victory), f"villain victory {tid}", 18000, A)
        require(game.read("gBattleOutcome", 8) == 1, f"Expected victory against {tid}")
        print("PASS villain", tid, "songs", song, victory, team)


def legends(game, maps, restore):
    ids = game.symbols
    giratina = SONGS["MUS_HORIZON_VS_GIRATINA"]
    guardian = SONGS["MUS_HORIZON_VS_LAKE_GUARDIAN"]
    legendary = SONGS["MUS_HORIZON_VS_SINNOH_LEGENDARY"]
    for label, species, song in (
        ("M94_Regigigas", 486, SONGS["MUS_HORIZON_VS_REGIGIGAS"]), ("M94_Dialga", 483, DIALGA_PALKIA), ("M94_Palkia", 484, DIALGA_PALKIA),
        ("M94_Giratina", 487, giratina), ("Sinnoh_Giratina", 1071, giratina), ("M91_Mewtwo", 150, DEOXYS),
        ("M93_Lugia", 249, LUGIA), ("M93_HoOh", 250, HO_OH), ("M91_Articuno", 144, LEGEND),
        ("M91_Zapdos", 145, LEGEND), ("M91_Moltres", 146, LEGEND), ("M92_Lapras", 131, SONGS["MUS_HORIZON_VS_JOHTO_WILD"]),
        ("M93_Raikou", 243, SONGS["MUS_HORIZON_VS_RAIKOU"]), ("M93_Entei", 244, SONGS["MUS_HORIZON_VS_ENTEI"]),
        ("M93_Suicune", 245, SONGS["MUS_HORIZON_VS_SUICUNE"]),
        ("M94_Uxie", 480, guardian), ("M94_Mesprit", 481, guardian), ("M94_Azelf", 482, guardian),
        ("M94_Heatran", 485, legendary), ("M94_Cresselia", 488, legendary), ("M94_Rotom", 479, legendary),
    ):
        restore()
        # Enter the actual encounter macro after its map-specific story gate.
        start = ids["Horizon" + label] - 0x08000000
        pc = maps.rom.index(setvar(ids, 0x8004, species), start, start + 120)
        start_label(game, 0x08000000 + pc)
        game.wait(lambda: game.callback("CB2_InitBattle"), label, 2400, A)
        require(unpack_mon(game.party(enemy=True))[5] == species and playing(game, song), f"{label} song {song}")
        print("PASS", label, "species", species, "song", song)


def handoffs(game, maps, restore):
    def stage(room):
        restore()
        # A Gym trainer can intercept the player on the first frame after
        # a warp. Mark ordinary Sinnoh trainers defeated in this checkpoint.
        first = 1932 - 1903
        bank = bytearray(game.record()[896:1024])
        for slot in range(first, len(bank) * 8):
            bank[slot // 8] |= 1 << (slot % 8)
        game.write(game.blocks()[0] + HZSV_OFFSET + 896, bank)
        name = "MAP_SINNOH_" + room
        game.warp(name, *open_floor(maps, name))

    def fanfare(label, song, address=None):
        start_label(game, address or label)
        game.wait(lambda: game.task("Task_Fanfare") is not None and playing(game, song), label, 4800, A)
        print("PASS", label, "fanfare", song)

    for index, (name, _, room, *_) in enumerate(GYMS):
        stage(room)
        game.grant_campaign_badges(SINNOH, index)
        set_slot(game, index + 1, True)
        fanfare("HorizonSinnoh_Leader" + name + "Reward", TMHM)
        require(game.flag(SINNOH, 176 + index), name + " missing TM receipt")
    for index, (name, room, *_) in enumerate(GIFTS):
        stage(room)
        game.grant_campaign_badges(SINNOH, 8)
        game.campaign_flag(SINNOH, 138, True)
        set_slot(game, 24, True)
        label = "HorizonSinnoh_Gift" + name
        fanfare(label, TMHM)
        require(game.flag(SINNOH, 184 + index), name + " missing gift receipt")
        if index == 0:
            game.settle(label, 2400)
            game.campaign_flag(SINNOH, 184, False)
            fanfare(label, ITEM)
            require(game.read("gSpecialVar_0x8005", 16) == game.symbols["ITEM_RARE_CANDY"], "Duplicate gift")
    for name, room, _, _, bit, pre, _, trainer, *_ in EVENTS:
        if bit in (134, 141, 143, 151, 156):
            stage(room)
            game.campaign_flag(SINNOH, pre, True)
            if trainer:
                set_slot(game, trainer - 1903, True)
            fanfare("HorizonSinnoh_" + name + "Complete", ITEM)
            require(game.flag(SINNOH, bit), name + " missing key receipt")
    restore()
    game.write(game.symbols["gParties"] + 86, b"\x01\x00")
    fanfare("HorizonM8_HomeHeal", HEAL)
    game.settle("home heal")
    require(game.party()[86:88] == game.party()[88:90], "Party did not heal")
    restore()
    fanfare("HorizonM5_FinishGuestGreeting", HEAL)
    restore()
    fanfare("HorizonM8_KantoGuest", HEAL)
    stage("ETERNA_FOREST")
    game.campaign_flag(SINNOH, 135, True)
    fanfare("HorizonSinnoh_CherylComplete", HEAL)
    # Enter the closing heal after the scripted camera movements and rift.
    start = game.symbols["HorizonSinnoh_SpearTagComplete"] - 0x08000000
    end = game.symbols["HorizonSinnoh_SpearTagLocked"] - 0x08000000
    heal = struct.pack("<BH", game.symbols["SCR_OP_PLAYFANFARE"], HEAL)
    restore()
    fanfare("Spear Pillar", HEAL, 0x08000000 + maps.rom.index(heal, start, end))
    restore()
    game.set_qualifications(7)
    game.run_fixture(setvar(game.symbols, 0x8004, 0))
    # M16.7 addresses the live Registrar (local ID 3) and plays the
    # Frontier Symbol fanfare for registration. Round wins still use Heal.
    game.warp("MAP_HORIZON_WORLD_STADIUM_LOBBY", 8, 4)
    fanfare("HorizonWorld_StartBracket", 466 if "HorizonWorld_AnnouncementText" in game.symbols else HEAL)


def partners(game, maps, restore):
    for label, partner, fixed, starters in (("JubilifeTag", 2, [35], (393, 387, 390)),
                                            ("SpearTag", 3, [446, 398], (392, 395, 389))):
        for choice, starter in enumerate(starters, 1):
            restore()
            game.grant_campaign_badges(SINNOH, 1 if partner == 2 else 7)
            game.campaign_flag(SINNOH, 229, choice & 1)
            game.campaign_flag(SINNOH, 230, choice & 2)
            start_label(game, "HorizonSinnoh_" + label + "Battle")
            game.wait(lambda: game.callback("CB2_InitBattle"), label, 2400, A)
            game.gba.step(40)
            team = party(game, maps, 12)
            require(game.read("gPartnerTrainerId", 16) == linked_trainer_count(game.symbols) + partner
                    and [m[0] for m in team] == fixed + [starter]
                    and all(sum(bool(move) for move in mon[2]) >= 3 for mon in team),
                    f"{label} partner {team}")
            print("PASS", label, "starter choice", choice, "partner", team)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, _, ids, maps = load_bundle(args.bundle)
    ids = symbols(rom) | ids
    require(any(name == "gMovesInfo" and size == ids["MOVES_COUNT_ALL"] * 64
                for name, _, size, _ in _elf_symbols(maps.elf)), "Unexpected MoveInfo layout")
    with cartridge(rom, ids, args.out, "m162") as (game, _, _):
        start_region(game, KANTO)
        train(game)
        restore = checkpoint(game)
        for suite in (battles, legends, handoffs, partners):
            suite(game, maps, restore)


if __name__ == "__main__":
    main()

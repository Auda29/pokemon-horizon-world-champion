#!/usr/bin/env python3
"""Verify regional routing and follow every m4a part through two native loops."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import struct
import tempfile

if __package__:
    from .ds_to_gba.regional_music_m189 import FRLG_KEYS, MIXED, PLATINUM, RS_KEYS, SONGS
    from .ds_to_gba.sinnoh_campaign import EVENTS, LEAGUE
    from .ds_to_gba.sinnoh_gyms import BARRY
    from .gba_m9_verify import read, require
else:
    from ds_to_gba.regional_music_m189 import FRLG_KEYS, MIXED, PLATINUM, RS_KEYS, SONGS
    from ds_to_gba.sinnoh_campaign import EVENTS, LEAGUE
    from ds_to_gba.sinnoh_gyms import BARRY
    from gba_m9_verify import read, require


def song(name):
    return SONGS["MUS_HORIZON_" + name]


TRAINERS = {
    856: "JOHTO_GYM", 2973: "JOHTO_GYM", 876: "JOHTO_GYM", 875: "ROCKET", 890: "ROCKET",
    880: "LANCE_RED", 893: "LANCE_RED", 863: "JOHTO_TRAINER", 2933: "JOHTO_TRAINER", 3004: "JOHTO_TRAINER",
    855: "JOHTO_RIVAL", 977: "JOHTO_RIVAL", 2972: "JOHTO_RIVAL",
    1904: "SINNOH_GYM", 1911: "SINNOH_GYM", 1912: "SINNOH_ELITE", 1915: "SINNOH_ELITE",
    2000: "SINNOH_TRAINER", 864: "SINNOH_RIVAL", 1917: "SINNOH_RIVAL", 1921: "SINNOH_RIVAL",
    1936: "GALACTIC", 1922: "COMMANDER", 1927: "CYRUS", 1928: "CYRUS", 1929: "CYRUS", 1916: "CYNTHIA",
    2929: "LANCE_RED", 2931: "CYNTHIA", 2932: "LANCE_RED",
}
VICTORIES = {
    856: "JOHTO_VICTORY_GYM_LEADER", 863: "JOHTO_VICTORY_TRAINER",
    1904: "SINNOH_VICTORY_GYM_LEADER", 2000: "SINNOH_VICTORY_TRAINER",
    1912: "VICTORY_ELITE", 1916: "VICTORY_CHAMPION", 1922: "VICTORY_GALACTIC", 1929: "VICTORY_CYRUS",
}
ENCOUNTERS = {
    855: "RIVAL", 857: "SAGE", 875: "ROCKET", 863: "BOY_1", 2933: "BOY_2", 2934: "GIRL_1", 2936: "GIRL_2",
    2943: "SUSPICIOUS_1", 3004: "SUSPICIOUS_2", 1917: "BARRY", 1936: "GALACTIC", 2000: "SINNOH_BOY",
    1985: "SINNOH_GIRL", 1912: "ELITE", 1916: "CHAMPION",
}
SCENES = {
    "HorizonM84b_DenTrial": "CLAIR",
    "HorizonM84b_BeastsReady": "EUSINE",
    "HorizonM84b_KimonoLore": "KIMONO_GIRL",
    "HorizonM84b_AzaleaSilver": "RIVAL_EXIT",
    "HorizonM94_Dialga": "LEGEND_APPEARS",
    "HorizonM94_Palkia": "LEGEND_APPEARS",
    "HorizonM3_Report": "TV",
    # These use trainerbattle_no_intro or partner battles. They bypass the
    # overworld trainer music special and must cue music in their own scripts.
    "HorizonM3_LakeChallenge": "ENCOUNTER_BARRY",
    **{f"HorizonSinnoh_Barry{name}Battle": "ENCOUNTER_BARRY" for name, *_ in BARRY},
    **{f"HorizonSinnoh_{row[0]}": "ENCOUNTER_GALACTIC" for row in EVENTS if row[7]},
    **{f"HorizonSinnoh_League{name}Challenge": "ENCOUNTER_CHAMPION" if name == "Cynthia"
       else "ENCOUNTER_ELITE" for name in LEAGUE},
}
LEGENDS = {
    **{species: species for species in ("HO_OH", "LUGIA", "ARCEUS", "RAIKOU", "ENTEI", "SUICUNE",
                                       "GIRATINA", "REGIGIGAS")},
    "DIALGA": "DIALGA_PALKIA", "PALKIA": "DIALGA_PALKIA", "GIRATINA_ORIGIN": "GIRATINA",
    "CELEBI": "JOHTO_WILD", "LAPRAS": "JOHTO_WILD",
    **{species: "LAKE_GUARDIAN" for species in ("UXIE", "MESPRIT", "AZELF")},
    **{species: "SINNOH_LEGENDARY" for species in ("HEATRAN", "CRESSELIA", "DARKRAI", "SHAYMIN", "ROTOM")},
}


def budgets(measured):
    pin = Path(__file__).resolve().parents[1] / "config/release-beta-3.0.0.json"
    baseline = json.loads(pin.read_text())["measured"]
    require(measured["rom_used_bytes"] < 25*1024*1024, "Linked ROM exceeds regional music budget")
    # Pin the M5 save and PC buffer changes independently of the expanded score.
    for key, delta in {"ewram_used_bytes": -4, "iwram_used_bytes": -404}.items():
        expected = baseline[key] + delta
        require(measured[key] == expected, f"{key}: expected {expected}, got {measured[key]}")
    for key in ("save_block1_bytes", "save_block2_bytes", "save_block3_bytes", "hzsv_v3_bytes",
                "save_block1_headroom_after_hzsv_bytes"):
        require(measured[key] == baseline[key], f"{key} changed from beta-3.0.0")
    print("PASS linked ROM, RAM and save budgets", measured, flush=True)


def audit(maps, ids, manifest):
    rom = maps.rom
    group = ids["voicegroup_horizon_gm"]
    require(ids["voicegroup_horizon_gm_end"] - group == 1536, "Native group extent")
    require(read(rom, "<B3xI", group) == (64, ids["voicegroup_piano_keysplit"]), "Program zero")
    samples = {address for name, address in ids.items() if name.startswith("DirectSoundWaveData_")
               and not name.endswith("_wind")}
    splits = {ids["voicegroup_"+name+"_keysplit"]: ids["keysplit_"+name]
              for name in ("piano", "strings", "trumpet", "french_horn", "tuba")}
    for slot in range(MIXED):
        kind, data, tail = read(rom, "<B3xII", group + 12*slot)
        require((kind == 0 and data in samples) or (kind == 64 and splits.get(data) == tail)
                or (kind in (1, 2) and data == 2) or (kind == 11 and data == ids["ProgrammableWaveData_7"]),
                f"Invalid native voice {slot}")
    for slot, kit in ((MIXED, "horizon_drums"), (126, "rs_drumset"), (127, "frlg_drumset")):
        require(read(rom, "<B3xI", group + 12*slot) == (128, ids[f"voicegroup_{kit}"]), kit)
    for kit, keys in (("rs", RS_KEYS), ("frlg", FRLG_KEYS)):
        for key in keys:
            tone = read(rom, "<3I", ids["voicegroup_horizon_drums"] + 12*key)
            require(tone == read(rom, "<3I", ids[f"voicegroup_{kit}_drumset"] + 12*key)
                    and tone[1] in samples, f"Native drum {key}")
    info, tracks, capacity = read(rom, "<IIB", ids["gMPlayTable"])
    require((info, tracks, capacity) == (ids["gMPlayInfo_BGM"], ids["gMPlayTrack_BGM"], 10), "BGM player")
    require(set(manifest) == {name.lower() for name in SONGS}, "Regional song roster")
    require({row["path"] for row in manifest.values() if row["donor"] == "sinnoh"}
            == {f"res/sound/SEQ/{seq}.mid" for seq in PLATINUM.values()}, "Platinum sources")
    for name, number in SONGS.items():
        name = name.lower()
        row = manifest[name]
        ptr, player, reserved = read(rom, "<IHH", ids["gSongTable"] + number*8)
        require((ptr, player, reserved, row["id"]) == (ids[name], 0, 0, number), name)
        count, blocks, priority, reverb, bank = read(rom, "<4BI", ptr)
        require(1 <= count <= capacity and (count, blocks, priority, reverb, bank)
                == (row["tracks"], 0, 0, 168, group), name + " header")
        require(sorted(i for part in row["groups"] for i in part) == list(range(row["original"]))
                and len(row["groups"]) == count, name+" lost or repeated source part")
        starts = read(rom, f"<{count}I", ptr+8)
        for i, start in enumerate(starts, 1):
            label = f"{name}_{i}"
            target, after = ids[label+"_B1"], ids[label+"_B2"]
            require(start == ids[label] and start <= target < after <= ptr
                    and read(rom, "<BI", after-5) == (0xB2, target), label+" GOTO")
        print("PASS linked", number, name, row["original"], "->", count, "parts,",
              ptr + 8 + count*4 - starts[0], "bytes", flush=True)


def audible(g, count):
    """Require a BGM-owned Direct Sound envelope and nonconstant mixer output."""
    base = g.symbols["gMPlayTrack_BGM"]
    for i in range(g.read("gSoundInfo", 8, 6)):
        offset = 0x50 + i*64
        owner = g.read("gSoundInfo", 32, offset+44)
        if (base <= owner < base + 80*count and g.read("gSoundInfo", 8, offset)
                and g.read("gSoundInfo", 16, offset+10)):
            # SoundInfo.pcmBuffer follows twelve 64-byte Direct Sound channels.
            pcm = 0x50 + 12*64
            return any(len(set(struct.pack("<I", g.read("gSoundInfo", 32, pcm+pos)))) > 1
                       for pos in (0, 396, 792, 1188, 1584, 1980, 2376, 2772))
    return False


def has_voice(g, part):
    """Check actual allocation, including the monophonic PSG oscillators.

    SoundChannel and CgbChannel share status, L/R volumes and owner offsets.
    A running sequence with a permanently stolen voice is still in the mask.
    """
    channel = g.read("gMPlayTrack_BGM", 32, part*80 + 32)
    if not channel:
        return False
    gba = g.gba
    return (gba.read32(gba.core, channel+44) == g.symbols["gMPlayTrack_BGM"] + part*80
            and gba.read8(gba.core, channel) & 0xC7 and gba.read16(gba.core, channel+2) != 0)


@contextmanager
def battle_intro(g, number):
    """Observe the transition before CB2_InitBattle and the party checks.

    Rocket's opening chords can already be over when the trainer fixture
    returns. Count a voice only while this battle's own header is active.
    """
    header = g.read("gSongTable", offset=number*8)
    count = g.gba.read8(g.gba.core, header)
    run_frame = g.gba.run_frame
    heard = set()

    def observe(core):
        run_frame(core)
        if (len(heard) < count and g.read("gMPlayInfo_BGM") == header
                and g.read("gMPlayInfo_BGM", 32, 4) == (1 << count) - 1):
            heard.update(i for i in range(count) if i not in heard and has_voice(g, i))

    g.gba.run_frame = observe
    try:
        yield heard
    finally:
        g.gba.run_frame = run_frame


def track_position(g, part, jump):
    """Include progress within the terminal wait or pattern at a GOTO.

    mid2agb may encode an entire loop as W96 or one PATT. In that case
    the outer cursor always points at GOTO between mixer ticks. The inner
    cursor wraps or the wait counter reloads when the loop runs again.
    """
    offset = 80 * part
    depth = g.read("gMPlayTrack_BGM", 8, offset+2)
    outer = g.read("gMPlayTrack_BGM", 32, offset + (68 if depth else 64))
    if outer != jump:
        return outer, 0, 0
    inner = g.read("gMPlayTrack_BGM", 32, offset+64) if depth else outer
    return outer, inner, -g.read("gMPlayTrack_BGM", 8, offset+1)


def playback(g, number, manifest, seen, opening=()):
    """Observe every track crossing its linked backward jump twice."""
    name = next(key.lower() for key, value in SONGS.items() if value == number)
    row = manifest[name]
    count = row["tracks"]
    expected = g.symbols[name]
    mask = (1 << count) - 1
    require(g.read("gSoundInfo", 8, 6) == 6, f"{name} regional mixer")
    pending = set(range(count)).difference(opening) if number not in seen else set()
    jumps = [0]*count
    targets = [g.symbols[f"{name}_{i+1}_B2"]-5 for i in range(count)]
    previous = [(0, 0, 0)]*count
    sounding = set()
    # m4a uses 24 ticks per quarter. mid2agb truncates fractional ticks.
    intro, end = (t*24 // row["division"] for t in row["loop"])
    length = end - intro
    limit = end + length + 96
    frames = 0
    while frames < 144000:
        # A part can consist of just one brief accent in the introduction.
        step = 1 if pending else 12
        g.gba.step(step)
        frames += step
        current = g.read("gMPlayInfo_BGM")
        active = g.read("gMPlayInfo_BGM", 32, 4)
        if current != expected or active != mask:
            raise ValueError(f"{name} interrupted at frame {frames}, "
                             f"song {current:#x} vs {expected:#x}, mask {active:#x} vs {mask:#x}")
        clock = g.read("gMPlayInfo_BGM", 32, 12)
        cycle = (clock-intro) // length
        if (number in seen or cycle in (0, 1)) and cycle not in sounding and audible(g, count):
            if number in seen:
                return
            sounding.add(cycle)
        for i in range(count):
            if i in pending and has_voice(g, i):
                pending.remove(i)
            cursor = track_position(g, i, targets[i])
            if cursor < previous[i]:
                due = end + jumps[i]*length
                require(due-2 <= clock <= due+48, f"{name} part {i+1} jumped at {clock}, expected {due}")
                jumps[i] += 1
            previous[i] = cursor
        if min(jumps) >= 2 and {0, 1} <= sounding:
            require(not pending, f"{name} parts without mixer voices: {sorted(i+1 for i in pending)}")
            seen.add(number)
            return
        if number not in seen and clock > limit:
            break
    raise ValueError(f"{name} clock {clock}, sounding {sounding}, jumps {jumps}")


def set_hour(g, hour):
    # Shift the save's local clock and request a normal field RTC update.
    offset = g.blocks()[1]+0x30
    day, shift = struct.unpack("<hb", g.gba.read(offset, 3))
    carry, shift = divmod(shift+g.read("gLocalTime", 8, 2)-hour, 24)
    g.write(offset, struct.pack("<hb", day+carry, shift))
    g.write(g.symbols["gTimeUpdateCounter"], b"\x01\0")
    g.gba.step(3)
    require(g.read("gTimeOfDay", 8) == (1 if hour == 12 else 3), "field RTC update")


def locations(world, maps):
    from gba_m95_verify import GIRATINA, open_floor

    # Favor town exteriors and avoid story triggers. Several themes also
    # cover transition corridors which have no free standing tile.
    candidates = {}
    for region in ("Johto", "Sinnoh"):
        for row in world["regional_bgm"][region]["maps"].values():
            candidates.setdefault(row["song_id"], []).append(row)
    preferred = {"MAP_SINNOH_HALL_OF_ORIGIN": (8, 28), GIRATINA: (12, 11),
                 "MAP_JOHTO_INDIGO_PLATEAU_HALL_OF_FAME": (5, 9),
                 "MAP_SINNOH_OREBURGH_CITY_GYM": (6, 13),
                 # Stay out of rotating trainers' sight for both complete loops.
                 "MAP_JOHTO_ROUTE26": (17, 41), "MAP_JOHTO_ROUTE34": (31, 46),
                 "MAP_SINNOH_ROUTE_206": (19, 61),
                 "MAP_JOHTO_RADIO_TOWER_1F": (12, 10)}
    for number, choices in sorted(candidates.items()):
        for row in sorted(choices, key=lambda r: (r["map"] not in preferred, len(r["map"]), r["map"])):
            room = row["map"]
            if room == "MAP_SINNOH_CAFE":
                continue  # The attendant takes control on this warp.
            try:
                point = preferred.get(room) or open_floor(maps, room)
            except ValueError as exc:
                if "no dry checkpoint" not in str(exc):
                    raise
                continue
            yield room, point, number, row.get("night_song_id")
            break
        else:
            raise ValueError(f"No live location for {number}")


def live(rom, ids, maps, world, out):
    from gba_m2b_verify import unpack_mon
    from gba_m3_verify import A, DOWN, JOHTO, KANTO, SINNOH, UP
    from gba_m4_sinnoh_campaign_verify import train
    from gba_m56_playtest import _set_hzsv_field_actions
    from gba_m86_verify import cartridge
    from gba_m9_verify import CAUGHT, escape_or_catch
    from gba_m95_verify import open_floor
    from gba_m121_verify import Game
    from gba_m162_verify import checkpoint, playing, start_label, trainer_fixture

    roster, seen = world["regional_music"], set()
    with cartridge(rom, ids, out, "music", Game) as (g, _, _):
        g.maps = maps
        g.begin(KANTO)
        require(g.read("gSoundInfo", 8, 6) == 5, "Native Kanto mixer")
        starter = g.party()  # Needs room to earn EXP for the wild victory cue.
        train(g)
        reset = checkpoint(g)

        def hear(number, context, opening=()):
            g.wait(lambda: playing(g, number), f"{context} expected BGM {number}", 600)
            playback(g, number, roster, seen, opening)
            print("PASS", context, number, flush=True)

        def field(number, context):
            g.wait(lambda: g.read("sCurrentMapMusic", 16) == number, context+" field music", 600)
            hear(number, context)

        for room, point, day, night in locations(world, maps):
            reset()
            set_hour(g, 12)
            if day == song("ROCKET_TAKEOVER"):
                g.grant_campaign_badges(JOHTO, 7)
            if day in (song("JOHTO_HALL_OF_FAME"), song("SINNOH_HALL_OF_FAME")):
                # Observe Hall of Fame arrivals during the automatic scene.
                group, number = divmod(ids[room], 256)
                g.start_fixture(struct.pack("<BBBBhhB", ids["SCR_OP_WARP"], group, number,
                                            0xFF, *point, ids["SCR_OP_WAITSTATE"]))
                g.wait(lambda: g.map_is(room), room+" entry", 900)
            else:
                g.place(room, *point)
            field(day, "day "+room)
            if night:
                set_hour(g, 22)
                field(night, "dusk in place "+room)
                g.place(room, *point)
                field(night, "night "+room)
                set_hour(g, 12)
                field(day, "dawn in place "+room)
            elif day == song("ROCKET_TAKEOVER"):
                g.campaign_flag(JOHTO, 210, True)
                g.place(room, *point)
                field(song("GOLDENROD"), "tower after Rocket withdrawal")
            elif day == song("NEW_BARK"):
                g.place("MAP_PALLET_TOWN", 8, 16)
                g.wait(lambda: g.read("gSoundInfo", 8, 6) == 5, "restore native mixer after Johto", 600)
                print("PASS restored native mixer on return to Kanto", flush=True)

        wild = struct.pack("<BHBH5xB", ids["SCR_OP_SETWILDBATTLE"], ids["SPECIES_CATERPIE"],
                           2, 0, ids["SCR_OP_DOWILDBATTLE"])
        for region, town, shore, x, y, facing in (
                (JOHTO, "MAP_JOHTO_NEW_BARK_TOWN", "MAP_JOHTO_LAKE_OF_RAGE", 32, 35, UP),
                (SINNOH, "MAP_SINNOH_JUBILIFE_CITY", "MAP_SINNOH_ROUTE219", 17, 8, DOWN)):
            name = "JOHTO" if region == JOHTO else "SINNOH"
            reset()
            g.grant_campaign_badges(region, 8)
            _set_hzsv_field_actions(g, 1 << 2)
            g.place(shore, x, y, facing)
            g.gba.press(A)
            g.wait(lambda: g.field_control() and g.read("gPlayerAvatar", 8) & 8, name+" Surf", 2400, A)
            field(song(name+"_SURF"), name+" shore to Surf")
            reset()
            g.write(ids["gParties"], starter)
            g.grant_campaign_badges(region, 8)
            g.place(town, *open_floor(maps, town))
            g.run_fixture(struct.pack("<BH", ids["SCR_OP_SPECIAL"], ids["SPECIAL_ForcePlayerOntoBike"]))
            field(song(name+"_CYCLING"), name+" bike")
            set_hour(g, 22)
            g.gba.step(120)
            field(song(name+"_CYCLING"), name+" cycling through dusk")
            number = song("VS_"+name+"_WILD")
            with battle_intro(g, number) as opening:
                g.start_fixture(wild)
                g.wait(lambda: g.callback("CB2_InitBattle"), name+" wild", 2400, A)
            hear(number, name+" wild battle", opening)
            victory = song(name+"_VICTORY_WILD")
            g.wait(lambda: playing(g, victory), name+" wild victory", 12000, A)
            hear(victory, name+" wild victory")
            g.wait(g.field_control, name+" battle return", 6000, A)
            field(song(name+"_CYCLING"), name+" saved cycling override")

        # The catch message plays its own BGM via the text printer. Make
        # a real throw and hold the message while the native player loops.
        for town, number in (("MAP_JOHTO_NEW_BARK_TOWN", song("JOHTO_CAUGHT")),
                             ("MAP_SINNOH_JUBILIFE_CITY", song("SINNOH_VICTORY_WILD")),
                             ("MAP_PALLET_TOWN", 352), ("MAP_LITTLEROOT_TOWN", 352)):
            reset()
            g.place(town, *open_floor(maps, town))
            g.run_fixture(struct.pack("<BHH", ids["SCR_OP_ADDITEM"], 4, 1))  # One Master Ball.
            g.start_fixture(wild)
            g.wait(lambda: g.callback("CB2_InitBattle"), town+" wild", 2400, A)
            g.wait(lambda: g.read("gBattle_BG0_Y", 16) == 160, town+" action menu", 4800, A)
            escape_or_catch(g, CAUGHT)
            g.wait(lambda: playing(g, number), f"{town} capture BGM {number}", 3600, A)
            if number == 352:
                require(g.read("gSoundInfo", 8, 6) == 5, town+" native capture mixer")
            else:
                playback(g, number, roster, seen)
            g.settle(town+" capture return", 12000)
            require(g.read("gBattleOutcome", 8) == CAUGHT and unpack_mon(g.party(1))[5] == ids["SPECIES_CATERPIE"],
                    town+" missing catch")
            print("PASS capture", town, number, flush=True)

        for tid, cue in ENCOUNTERS.items():
            reset()
            g.write(ids["gTrainerBattleParameter"]+2, struct.pack("<H", tid))
            g.run_fixture(struct.pack("<BH", ids["SCR_OP_SPECIAL"], ids["SPECIAL_PlayTrainerEncounterMusic"]))
            field(song("ENCOUNTER_"+cue), f"trainer approach {tid}")

        for label, cue in SCENES.items():
            reset()
            number = song(cue)
            # Start at the linked dialogue's own non-persistent playbgm.
            # Bypass the preceding campaign gates and the rival battle.
            start = ids[label] - 0x08000000
            command = struct.pack("<BHB", ids["SCR_OP_PLAYBGM"], number, 0)
            offset = maps.rom.index(command, start, start + 192)
            start_label(g, offset + 0x08000000)
            field(number, label)

        fight = trainer_fixture(g, maps, reset)
        for tid, cue in TRAINERS.items():
            number = song("VS_"+cue)
            with battle_intro(g, number) as opening:
                fight(tid, 8, number)
            hear(number, f"trainer {tid}", opening)
            if tid in VICTORIES:
                victory = song(VICTORIES[tid])
                g.wait(lambda: playing(g, victory), f"trainer victory {tid}", 18000, A)
                require(g.read("gBattleOutcome", 8) == 1, f"expected win over {tid}")
                hear(victory, f"trainer victory {tid}")
        for tid, number in ((882, 508), (265, 477)):
            fight(tid, 8, number)
            require(g.read("gSoundInfo", 8, 6) == 5, f"Native leader {tid} mixer")
            print("PASS native leader", tid, number, flush=True)
        for species, cue in LEGENDS.items():
            reset()
            target = ids["SPECIES_"+species]
            number = song("VS_"+cue)
            with battle_intro(g, number) as opening:
                g.start_fixture(struct.pack("<BHBH5xBHB", ids["SCR_OP_SETWILDBATTLE"], target, 50, 0,
                                            ids["SCR_OP_SPECIAL"], ids["SPECIAL_BattleSetup_StartLegendaryBattle"],
                                            ids["SCR_OP_WAITSTATE"]))
                g.wait(lambda: g.callback("CB2_InitBattle"), species, 2400, A)
            require(unpack_mon(g.party(enemy=True))[5] == target, species)
            hear(number, "legendary "+species, opening)
    require(seen == set(SONGS.values()), f"Unplayed songs {set(SONGS.values())-seen}")
    print(f"PASS all {len(seen)} songs audible, all parts voiced and active through two loops")


def main():
    from gba_m4_kanto_verify import symbols
    from gba_m9_verify import load_bundle
    from gba_m95_verify import audit_bgm

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    rom, receipt, ids, maps = load_bundle(args.bundle)
    budgets(receipt["measured"])
    world = receipt["conversion"]["m5_world"]
    audit(maps, ids, world["regional_music"])
    audit_bgm(maps, ids, world["regional_bgm"], [])
    if not args.audit_only:
        with tempfile.TemporaryDirectory(prefix="m189-") as work:
            live(rom, symbols(rom) | ids, maps, world, Path(work))


if __name__ == "__main__":
    main()

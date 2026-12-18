#!/usr/bin/env python3
"""Check M5 song headers, then follow native map and battle playback through a loop."""

import argparse
from pathlib import Path
import struct
import tempfile

if __package__:
    from .ds_to_gba.regional_music_m189 import SONGS
    from .gba_m9_verify import read, require
else:
    from ds_to_gba.regional_music_m189 import SONGS
    from gba_m9_verify import read, require


MAPS = {
    "MAP_JOHTO_NEW_BARK_TOWN": 610, "MAP_JOHTO_ECRUTEAK_CITY": 615,
    "MAP_JOHTO_GOLDENROD_CITY": 614, "MAP_SINNOH_TWINLEAF_TOWN": 625,
    "MAP_SINNOH_JUBILIFE_CITY": 626, "MAP_SINNOH_SNOWPOINT_CITY": 629,
    "MAP_SINNOH_SPEAR_PILLAR": 638, "MAP_SINNOH_HALL_OF_ORIGIN": 640,
}
TRAINERS = {
    856: 620, 2973: 620, 875: 621, 890: 621, 880: 622, 893: 622,
    1936: 634, 1922: 634, 1927: 635, 1928: 635, 1929: 635, 1916: 636,
    2929: 622, 2931: 636, 2932: 622, 882: 508, 265: 477,
}
LEGENDS = {"HO_OH": 623, "LUGIA": 624, "DIALGA": 637, "PALKIA": 637, "ARCEUS": 639}


def audit(maps, ids, manifest):
    rom = maps.rom
    group = ids["voicegroup_horizon_gm"]
    require(ids["voicegroup_horizon_gm_end"] - group == 1536, "Native group extent")
    require(read(rom, "<B3xI", group) == (64, ids["voicegroup_piano_keysplit"]), "Program zero")
    samples = {address for name, address in ids.items() if name.startswith("DirectSoundWaveData_")
               and not name.endswith("_wind")}
    splits = {ids["voicegroup_"+name+"_keysplit"]: ids["keysplit_"+name]
              for name in ("piano", "strings", "trumpet", "french_horn", "tuba")}
    for slot in range(126):
        kind, data, tail = read(rom, "<B3xII", group + 12*slot)
        require((kind == 0 and data in samples) or (kind == 64 and splits.get(data) == tail)
                or (kind == 1 and data == 2) or (kind == 11 and data == ids["ProgrammableWaveData_7"]),
                f"Invalid native voice {slot}")
    for slot, kit in ((126, "rs"), (127, "frlg")):
        require(read(rom, "<B3xI", group + 12*slot) == (128, ids[f"voicegroup_{kit}_drumset"]), kit)
    info, tracks, capacity = read(rom, "<IIB", ids["gMPlayTable"])
    require((info, tracks, capacity) == (ids["gMPlayInfo_BGM"], ids["gMPlayTrack_BGM"], 10), "BGM player")
    require(set(manifest) == {name.lower() for name in SONGS}, "Regional song roster")
    for name, number in SONGS.items():
        name = name.lower()
        row = manifest[name]
        ptr, player, reserved = read(rom, "<IHH", ids["gSongTable"] + number*8)
        require((ptr, player, reserved, row["id"]) == (ids[name], 0, 0, number), name)
        count, blocks, priority, reverb, bank = read(rom, "<4BI", ptr)
        require(1 <= count <= capacity and (count, blocks, priority, reverb, bank)
                == (row["tracks"], 0, 0, 168, group), name + " header")
        starts = read(rom, f"<{count}I", ptr+8)
        for i, start in enumerate(starts, 1):
            label = f"{name}_{i}"
            target, after = ids[label+"_B1"], ids[label+"_B2"]
            require(start == ids[label] and start <= target < after <= ptr
                    and read(rom, "<BI", after-5) == (0xB2, target), label+" GOTO")
        print("PASS linked", number, name, row["original"], "->", count, "parts,",
              ptr + 8 + count*4 - starts[0], "bytes", flush=True)


def audible(g, count):
    """Check a live Direct Sound envelope owned by this BGM, excluding SE and cries."""
    base = g.symbols["gMPlayTrack_BGM"]
    for i in range(g.read("gSoundInfo", 8, 6)):
        offset = 0x50 + i*64
        owner = g.read("gSoundInfo", 32, offset+44)
        if (base <= owner < base + 80*count and g.read("gSoundInfo", 8, offset)
                and g.read("gSoundInfo", 16, offset+10)):
            return True
    return False


def playback(g, number, manifest, seen):
    """Observe all track cursors crossing the backward jump. Pattern calls
    temporarily redirect cmdPtr, so follow the outer return address there.
    """
    name = next(key.lower() for key, value in SONGS.items() if value == number)
    row = manifest[name]
    count = row["tracks"]
    expected = g.symbols[name]
    mask = (1 << count) - 1
    looped = set()
    previous = [0]*count
    sounding = False
    # m4a counts 24 ticks per quarter note. Allow two bars of rounding.
    limit = row["loop"][1] * 24 // row["division"] + 192
    for _ in range(6000):
        g.gba.step(12)
        require(g.read("gMPlayInfo_BGM") == expected and g.read("gMPlayInfo_BGM", 32, 4) == mask,
                f"{name} stopped or lost a part")
        clock = g.read("gMPlayInfo_BGM", 32, 12)
        sounding |= audible(g, count)
        if number in seen and sounding:
            return
        for i in range(count):
            depth = g.read("gMPlayTrack_BGM", 8, i*80+2)
            cursor = g.read("gMPlayTrack_BGM", 32, i*80 + (68 if depth else 64))
            if cursor < previous[i]:
                looped.add(i)
            previous[i] = cursor
        if len(looped) == count and sounding:
            require(clock >= limit-240, f"{name} looped early at {clock}")
            seen.add(number)
            return
        if clock > limit:
            break
    raise ValueError(f"{name} clock {clock}, sounding {sounding}, looped {sorted(looped)}")


def live(rom, ids, maps, world, out):
    from gba_m2b_verify import unpack_mon
    from gba_m3_verify import A, KANTO
    from gba_m4_sinnoh_campaign_verify import train
    from gba_m86_verify import cartridge
    from gba_m95_verify import open_floor
    from gba_m121_verify import Game
    from gba_m162_verify import checkpoint, trainer_fixture

    roster = world["regional_music"]
    seen = set()
    locations = {**MAPS, "MAP_SINNOH_ETERNA_CITY": 628, "MAP_SINNOH_HEARTHOME_CITY": 627,
                 "MAP_JOHTO_VIOLET_CITY": 612, "MAP_SINNOH_LAKE_VERITY": 632}
    for region in ("Johto", "Sinnoh"):
        for row in world["regional_bgm"][region]["maps"].values():
            if row["song_id"] in SONGS.values() and row["song_id"] not in locations.values():
                locations[row["map"]] = row["song_id"]
    with cartridge(rom, ids, out, "music", Game) as (g, _, _):
        g.maps = maps
        g.begin(KANTO)
        train(g)
        reset = checkpoint(g)
        for hour, rooms in ((12, locations), (22, MAPS)):
            for room, number in rooms.items():
                reset()
                offset = g.blocks()[1]+0x30
                day, shift = struct.unpack("<hb", g.gba.read(offset, 3))
                carry, shift = divmod(shift+g.read("gLocalTime", 8, 2)-hour, 24)
                g.write(offset, struct.pack("<hb", day+carry, shift))
                # Refresh the native RTC before the warp, including indoor destinations.
                g.write(ids["gTimeUpdateCounter"], b"\x01\0")
                g.gba.step(3)
                require(g.read("gTimeOfDay", 8) == (1 if hour == 12 else 3), "Pre-warp clock")
                point = (8, 28) if number == 640 else open_floor(maps, room)
                g.place(room, *point)
                require(g.read("gTimeOfDay", 8) == (1 if hour == 12 else 3), "RTC setup")
                require(g.read("sCurrentMapMusic", 16) == number, room+" current BGM")
                playback(g, number, roster, seen)
                print("PASS map", hour, room, number, flush=True)
        fight = trainer_fixture(g, maps, reset)
        for trainer, number in TRAINERS.items():
            fight(trainer, 8, number)
            if number >= 610:
                playback(g, number, roster, seen)
            print("PASS trainer", trainer, number, flush=True)
        for species, number in LEGENDS.items():
            reset()
            target = ids["SPECIES_"+species]
            g.start_fixture(struct.pack("<BHBH5xBHB", ids["SCR_OP_SETWILDBATTLE"], target, 50, 0,
                                        ids["SCR_OP_SPECIAL"], ids["SPECIAL_BattleSetup_StartLegendaryBattle"],
                                        ids["SCR_OP_WAITSTATE"]))
            g.wait(lambda: g.callback("CB2_InitBattle"), species, 2400, A)
            require(unpack_mon(g.party(enemy=True))[5] == target, species)
            playback(g, number, roster, seen)
            print("PASS legendary", species, number, flush=True)
    require(seen == set(SONGS.values()), f"Unplayed songs {set(SONGS.values())-seen}")
    print("PASS all 31 songs active and looping")


def main():
    from gba_m4_kanto_verify import symbols
    from gba_m9_verify import load_bundle
    from gba_m95_verify import audit_bgm

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    rom, receipt, ids, maps = load_bundle(args.bundle)
    world = receipt["conversion"]["m5_world"]
    audit(maps, ids, world["regional_music"])
    audit_bgm(maps, ids, world["regional_bgm"], [])
    if not args.audit_only:
        with tempfile.TemporaryDirectory(prefix="m189-") as work:
            live(rom, symbols(rom) | ids, maps, world, Path(work))


if __name__ == "__main__":
    main()

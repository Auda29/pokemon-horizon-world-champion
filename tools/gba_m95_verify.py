"""Audit the M9.5 cartridge and exercise native BGM, encounters, and Continue."""

from collections import Counter
from hashlib import sha256
from itertools import permutations
import json
import os
import struct

from ds_to_gba import hoenn_legendaries_m5 as legends, regional_bgm_m5 as bgm
from ds_to_gba.sinnoh_m94_expansion import BASE, CAVE, map_id as sinnoh_map
from gba_build import private_paths
from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, HOENN, JOHTO, KANTO, LEFT, REGIONS, RIGHT, SINNOH, UP, region_offset
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m4_sinnoh_campaign_verify import train
from gba_m5_verify import KEY_ITEMS, PROFESSORS, WorldMapGame, add, verify_gold_master_warp_collision
from gba_m56_playtest import _elf_symbols, _patch_hzsv, parse_all_elf_map_symbols
from gba_m85_verify import linked_text
from gba_m86_verify import audit_placeholders, cartridge
from gba_m8_verify import no_fade, picture
from gba_m9_verify import (
    CAUGHT, MON_TELEPORTED, PLAYER_TELEPORTED, RAN, RELEASE_SHA, ROM_START, ROOT, WON, audit_budgets,
    audit_map_ids, escape_or_catch, event_flag, expect_level, flag_uses, latest_bundle, linked_header_names,
    linked_maps, linked_withdrawals, load_bundle, outcome_branch, read, require, save_fixture,
    setup_career, stage_badges, travel, walk_portal,
)
from gba_m94a_verify import LAB, progress
from gba_save_restart_test import Game, HZSV_OFFSET

# Linked M9.4b campaign topology, independent of symbol addresses and build path.
# M9.4b with just the three Resort Area door lanes and their four interior exits corrected.
M96_TOPOLOGY = "150497315852d34eee15b6a616db0d4255371e7c89285c9d3a32a5c6d52a3c4c"
# Same IDs and warps, plus 32 appended map-local Cut tree flags.
M121_TOPOLOGY = "e33f624487bf6a70a160fafa91bc05f92bd83aed756388e6b0d9289c56447a4b"
# M12.3 preserves all linked IDs and warps. Only temporary field flag owners change.
M123_TOPOLOGY = "ae9d0d0ed9704bf7f669a01527a2b503360ce5dea01033e02c3e746a9a31f1c0"
# M18.6 appends four maps and replaces five encounter visibility owners.
M186_TOPOLOGY = "b146e00421da920f66479c34d0b06ae8398fbd7dd3feab331ee939a40d904a18"
M23_TOPOLOGY = "9c667c0808371d6288cfa3d152f02a12a12abac2b93d057e331516e0d9df43be"
# M24 adds eight temporary flag owners and moves chamber Buck from 0x3023 to FLAG_TEMP_2.
M24_TOPOLOGY = "2547f405e134a459700601b3b370798b1060e24e186fd617afd29667feccd96a"
# M15.3 adds 240 visible owners and 221 hidden events to M15.2.
# M16.4 appends the Wayward Cave ball and a temporary rock at the Ruins of Alph.
# M16.4 roster plus Ice Path B1F IDs 4..7, hide flags 0x11B0..0x11B3.
M166_TOPOLOGY = "84325dbf1203a7a670e6f6f2d543a8cac9c51195bcaa4c94a9586da23140ec2c"
M165_TOPOLOGY = "200fb812078284aab36ade53673f288bf2bd34795007ee4b22b349b873b8fb18"
M164_TOPOLOGY = "fd610d17e2ebb320ab23c3174df432e37088ce30561ad6911bff798c59d0d8ba"
M163_TOPOLOGY = "14cf2fb14646f80d565b7888fdad017b6dac4082f1913a9a01b8c7a93a9f8504"
M153_TOPOLOGY = "0a45abd04bfc8c6e243db0faef71a3df0c33bb8663102d3227e5bb3261ef5b6d"
# Projected from M14's roster and the frozen M15.1 manifest (72 balls and 99 BG events).
M152_TOPOLOGY = "a9cb29b55718990f3f6b08eebc5655d911a787508f839b30785a49d4bcf31b00"
M151_TOPOLOGY = "d7f398407b1d952adcc93daa6315ec7c75c6214850565425164e699b107e551e"
HOENN_HIDDEN = "985e23b5cead84c9433a5bc29a06f99f0bc8a4eaf0524d9db5a3e09d5f40255b"
HOENN_FLAGS = {
    "Rayquaza": (0x1C0, 0x50),
    "Kyogre": (0x1BE, 0x30E),
    "Groudon": (0x1BF, 0x30F),
    "Regirock": (0x1BB, 0x3A7),
    "Regice": (0x1BC, 0x3A8),
    "Registeel": (0x1BD, 0x3A9),
    "Lati": (0x1C9, 0x38F),
}
WITHDRAWALS = (WON, RAN, PLAYER_TELEPORTED, MON_TELEPORTED)
GAME_CLEAR, EON_FERRY, EON_SHOWN, ROAMER_CHOSEN = 0x864, 0x8B3, 0x1AE, 0xFF
ROAMER_SAVE_OFFSET = 0x3150
SUBSTRUCTURES = tuple(permutations(range(4)))
HARBOR, EXTERIOR, ISLAND = "MAP_LILYCOVE_CITY_HARBOR", "MAP_SOUTHERN_ISLAND_EXTERIOR", "MAP_SOUTHERN_ISLAND_INTERIOR"
GIRATINA = "MAP_SINNOH_DISTORTION_WORLD_GIRATINA_ROOM"
SPRING = "MAP_SINNOH_SENDOFF_SPRING"
TURNBACK = sinnoh_map(CAVE[0])
SHADOW_ROOM = sinnoh_map(CAVE[-1])

# A selection of different themes. Checkpoints enter via the game's warp script;
# the city service and gym routes also use physical doors in both directions.
BGM_CHECKPOINTS = (
    "MAP_JOHTO_NEW_BARK_TOWN", "MAP_JOHTO_GOLDENROD_CITY", "MAP_JOHTO_ROUTE29",
    "MAP_JOHTO_UNION_CAVE_1F", "MAP_JOHTO_SPROUT_TOWER_1F", "MAP_JOHTO_INDIGO_PLATEAU",
    "MAP_JOHTO_MT_SILVER_OUTSIDE", "MAP_JOHTO_MT_SILVER_SUMMIT",
    "MAP_SINNOH_TWINLEAF_TOWN", "MAP_SINNOH_ROUTE_202", "MAP_SINNOH_OREBURGH_MINE_B1F",
    "MAP_SINNOH_ROUTE_209_LOST_TOWER_1F", "MAP_SINNOH_POKEMON_LEAGUE",
    "MAP_SINNOH_DISTORTION_WORLD_1F", "MAP_SINNOH_FIGHT_AREA", "MAP_SINNOH_ROUTE224",
)
CITY_DOORS = (
    ("MAP_JOHTO_VIOLET_CITY", "MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_1F"),
    ("MAP_JOHTO_VIOLET_CITY", "MAP_JOHTO_VIOLET_CITY_MART"),
    ("MAP_JOHTO_VIOLET_CITY", "MAP_JOHTO_VIOLET_CITY_GYM"),
    ("MAP_SINNOH_JUBILIFE_CITY", "MAP_SINNOH_JUBILIFE_CITY_POKECENTER_1F"),
    ("MAP_SINNOH_JUBILIFE_CITY", "MAP_SINNOH_JUBILIFE_CITY_MART"),
    ("MAP_SINNOH_OREBURGH_CITY", "MAP_SINNOH_OREBURGH_CITY_GYM"),
)

LEGACY_POINTS = (("MAP_JOHTO_NEW_BARK_TOWN", (10, 10)), ("MAP_PALLET_TOWN", (10, 9)),
                 ("MAP_LITTLEROOT_TOWN", (8, 11)), ("MAP_SINNOH_ROUTE_202", (15, 27)))


def hidden_events(maps):
    """Include elevation and the full packed event, including item and quantity."""
    constants = {v: k for k, v in parse_all_elf_map_symbols(maps.elf).items()}
    native, imported = [], []
    for packed in sorted(linked_header_names(maps)):
        events, = read(maps.rom, "<I", maps.header(constants[packed]) + 4)
        count, table = read(maps.rom, "<B12xI", events + 3)
        for i in range(count):
            x, y, elev, kind, value = read(maps.rom, "<HHBB2xI", table + 12 * i)
            if kind == 7:
                flag = 0x1F4 + ((value >> 11) & 8191)
                if flag < 0x264:
                    native.append((packed, i, x, y, elev, value))
                else:
                    imported.append((constants[packed], x, y, elev, value))
    require(len(native) == 112 and sha256(json.dumps(native, separators=(",", ":")).encode()).hexdigest()
            == HOENN_HIDDEN, "Changed Hoenn hidden item, order, elevation or flag")
    print("PASS 112 unchanged Hoenn hidden items at 0x1F4 through 0x263")
    return imported


def world_totals(ids):
    if "HorizonM23_Silver" in ids:
        return 1360, 3878
    if "HorizonM186_Kurt" in ids:
        return 1358, 3876
    return (1354, 3876) if "HorizonM166_Kurt" in ids else (1338, 3827)


def expected_topology(ids):
    if "HorizonM24_Barry" in ids:
        return M24_TOPOLOGY
    if "HorizonM23_Silver" in ids:
        return M23_TOPOLOGY
    if "HorizonM186_Kurt" in ids:
        return M186_TOPOLOGY
    if "HorizonM166_Kurt" in ids:
        return M166_TOPOLOGY
    if "HorizonM165_Ice0" in ids:
        return M165_TOPOLOGY
    if "HorizonM164_Wayward" in ids:
        return M164_TOPOLOGY
    if "HorizonM163_League" in ids:
        return M163_TOPOLOGY
    if "HorizonM15_Route207Aide" in ids:
        return M153_TOPOLOGY
    if "HorizonM15_Ecruteak" in ids:
        return M152_TOPOLOGY
    if "HorizonM15_Offer" in ids:
        return M151_TOPOLOGY
    if "HorizonM5_CanStartClimb" in ids:
        return M123_TOPOLOGY
    return M121_TOPOLOGY if "HorizonSinnoh_GateChampion" in ids else M96_TOPOLOGY


def topology(maps):
    """Fingerprint every linked ID, warp, and map object/hidden-item flag owner."""
    constants = parse_all_elf_map_symbols(maps.elf)
    names = {packed: name for name, packed in constants.items()}
    roster = []
    for packed, header in sorted(linked_header_names(maps).items()):
        objects, warps, _, signs, _ = maps.rows(names[packed])
        owners = [(row[0], row[-1]) for row in objects if row[-1]]
        hidden = [(x, y, value >> 11) for x, y, kind, value in signs if kind == 7]
        roster.append((packed, header, warps, owners, hidden))
    payload = (sorted(constants.items()), roster)
    return sha256(json.dumps(payload, separators=(",", ":")).encode()).hexdigest()


# Independent donor expectations. A rule change in track_for must not silently
# change both the linked header and the verifier's expected result.
LANDMARK_CUES = {
    "MAP_JOHTO_GOLDENROD_CITY_DEPARTMENT_STORE_B1F": (614, None),
    "MAP_JOHTO_MT_SILVER_OUTSIDE": (661, None),
    "MAP_JOHTO_MT_SILVER_SUMMIT": (0xFFFF, None),
    "MAP_SINNOH_VEILSTONE_CITY_GALACTIC_WAREHOUSE": (689, 758),
    "MAP_SINNOH_MANIAC_TUNNEL": (693, None),
    "MAP_SINNOH_SURVIVAL_AREA_BATTLEGROUND": (737, 738),
    "MAP_SINNOH_FOREIGN_BUILDING": (0xFFFF, None),
    "MAP_SINNOH_FLOWER_PARADISE": (686, 742),
}


def audit_bgm(maps, ids, music, checks):
    lock = json.loads((ROOT / "config/gba-engine.lock.json").read_text())
    upstream, _ = private_paths(ROOT, lock["base_engine"])
    songs = bgm.song_ids((upstream / "include/constants/songs.h").read_text()) | bgm.SONGS
    names = linked_header_names(maps)
    pinned = {}
    # The receipt is written after the department store, cabins, tunnels
    # and mythical maps. Every linked regional header has exactly one row.
    for region, count in bgm.REGIONAL_TOTALS.items():
        rows = music[region]["maps"]
        require(set(rows) == {n for n in names.values() if n.startswith(region + "_")} and len(rows) == count,
                f"{region} BGM does not cover its linked map roster")
        frequencies = Counter()
        nights = Counter()
        for name, row in rows.items():
            track = bgm.track_for(region, name.split("_", 1)[1])
            silent = LANDMARK_CUES.get(row["map"]) == (0xFFFF, None)
            require(row["song"] == track and (track == "MUS_NONE" if silent else track in bgm.SONGS),
                    f"{name}: default or incorrect theme")
            frequencies[track] += 1
            night = track + "_NIGHT"
            if night in bgm.SONGS:
                require(row.get("night_song") == night and row.get("night_song_id") == songs[night],
                        f"{name}: wrong night arrangement")
                nights[night] += 1
            else:
                require("night_song" not in row and "night_song_id" not in row, f"{name}: unexpected night override")
            require(row["map"] not in pinned, f'{name}: duplicate map symbol')
            pinned[row["map"]] = (name, row)
        expected = (34, 0, 0) if region == "Johto" else (48, 25, 239)
        require(frequencies == music[region]["tracks"] and
                (len(frequencies.keys() - {"MUS_NONE"}), len(nights), sum(nights.values())) == expected, f"{region} BGM diversity")
        add(checks, f"{region} has {expected[0]} day and {len(nights)} night tracks across {count} maps",
            tracks=dict(frequencies), night_tracks=dict(nights))
    for symbol, expected in LANDMARK_CUES.items():
        row = pinned[symbol][1]
        require((row["song_id"], row.get("night_song_id")) == expected, f"{symbol}: donor cue changed")
    route = music["route28"]
    pinned[route["map"]] = (bgm.ROUTE28[0], route)
    require(route["song"] == bgm.ROUTE28[1], "Route 28 has the wrong theme")
    for name, (header, row) in pinned.items():
        require(names[maps.ids[name]] == header, f"{name}: wrong map ID")
        for prefix, offset in (("", 16), ("night_", 22)):
            track = row.get(prefix+"song", "MUS_NONE")
            number = row.get(prefix+"song_id", 0xFFFF)
            actual, = read(maps.rom, "<H", maps.header(name) + offset)
            require(actual == number == songs[track], f"{name}: wrong {prefix}song in map header")
            if track == "MUS_NONE":
                continue
            song, player, reserved = read(maps.rom, "<IHH", ids["gSongTable"] + number * 8)
            parts, bank = read(maps.rom, "<B3xI", song)
            require(player == reserved == 0 and song == ids[track.lower()] and 1 <= parts <= 10
                    and bank == ids["voicegroup_horizon_gm"], f"{name}: {track} BGM slot or voicegroup")
    add(checks, f"All {len(pinned)-1} regional headers and Route 28 use the regional bank or intentional silence")
    # Water routes use their genuine land themes until the avatar mounts Surf.
    surf_table = ids["sTileBitAttributes"] - ROM_START
    surf_counts = {}
    for name in ("MAP_JOHTO_ROUTE40", "MAP_JOHTO_ROUTE41", "MAP_SINNOH_ROUTE_218", "MAP_SINNOH_ROUTE219",
                 "MAP_SINNOH_ROUTE_220", "MAP_SINNOH_ROUTE_221", "MAP_SINNOH_ROUTE_223"):
        _, _, cells, primary, secondary, _ = maps.grid(maps.ids[name])
        behaviors = primary + secondary
        surf_counts[name] = sum(not cell & 0xC00 and
                                bool(maps.rom[surf_table + behaviors[cell & 0x3FF]] & 2) for cell in cells)
        require(surf_counts[name] > 0, f"{name}: no surfable terrain")
    add(checks, f"All {len(surf_counts)} regional water routes have surfable terrain", surf_tiles=surf_counts)
    return pinned


def setvar(ids, var, value):
    return struct.pack("<BHH", ids["SCR_OP_SETVAR"], var, value)


def audit_encounters(maps, ids, world, headers, checks):
    rom = maps.rom
    claimed = {}
    names = {name: packed for packed, name in linked_header_names(maps).items()}
    pack_ids = {packed: name for name, packed in maps.ids.items()}
    for enc in legends.ENCOUNTERS:
        label = enc.label
        packed = names[enc.room]
        name = pack_ids[packed]
        objects, _, _, _, _ = maps.rows(name)
        caught, hide = HOENN_FLAGS[enc.native]
        require(objects[enc.local_id-1][0] == enc.local_id and objects[enc.local_id-1][-1] == hide,
                f"{enc.native} object identity changed")
        claimed[hide] = [(packed, enc.local_id)]
        start, end = ids[enc.script], ids[label]
        branch = struct.pack("<BI", ids["SCR_OP_GOTO"], end)
        require(branch in rom[start-ROM_START:start-ROM_START+150], f"{enc.native} native entry is unbound")
        code = rom[end-ROM_START:ids[label+"_End"]-ROM_START]
        if len(enc.species) == 1:
            species = setvar(ids, 0x8004, ids["SPECIES_"+enc.species[0]])
        else:
            species = struct.pack("<BHH", ids["SCR_OP_COPYVAR"], 0x8004, 0x4004)
        verify_preparation(ids, code, species, enc.tier, enc.prepare, enc.start)
        require(outcome_branch(ids, CAUGHT, label+"_Caught") in code, f"{enc.native}: capture branch")
        require(read(rom, "<BH", ids[label+"_Caught"]) == (ids["SCR_OP_SETFLAG"], caught)
                and read(rom, "<BH", ids[label+"_Withdraw"]) == (ids["SCR_OP_REMOVEOBJECT"], 0x800F),
                f"{enc.native} catch or visit-only removal")
    packed = maps.ids[GIRATINA]
    require(maps.rows(GIRATINA)[0][0][-2:] == (ids["HorizonSinnoh_Giratina"], 0x4E8), "Origin Giratina object binding")
    # Roark's demonstration rock and Giratina share a legacy map-local
    # mirror. Both maps recompute it on entry using different story flags.
    claimed[0x4E8] = [(maps.ids["MAP_SINNOH_OREBURGH_MINE_B2F"], 8), (packed, 1)]
    require(flag_uses(rom, headers, set(claimed) | {c for c, _ in HOENN_FLAGS.values()}) == claimed,
            "An encounter flag shares a map object or hidden-item slot")
    label = "HorizonSinnoh_Giratina"
    code = rom[ids[label]-ROM_START:ids[label+"End"]-ROM_START]
    verify_preparation(ids, code, setvar(ids, 0x8004, ids["SPECIES_GIRATINA_ORIGIN"]), legends.GIRATINA_TIER,
                       "HorizonM5_PrepareLegendaryBattle", "BattleSetup_StartLegendaryBattle")
    require(struct.pack("<BH", ids["SCR_OP_SPECIAL"], ids["SPECIAL_HorizonSinnoh_GiratinaResult"]) in code,
            "Origin Giratina has lost its story dispatch")
    withdrawals = linked_withdrawals(world)
    for start, end, withdraw in withdrawals:
        body = rom[ids[start]-ROM_START:ids[end]-ROM_START]
        for outcome in WITHDRAWALS:
            require(outcome_branch(ids, outcome, withdraw) in body, f"{start}: outcome {outcome} branch")
    widths = read(rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    labels = world["hoenn_legendaries"]["text_labels"] + ["HorizonSinnoh_GiratinaWithdrawText"]
    maximum = max(sum(widths[c] for c in line) for label in labels for line in linked_text(rom, ids, label))
    require(maximum <= 208, "M9.5 dialogue exceeds the native text box")
    add(checks, "Linked legendary scripts dispatch KO, flee and both teleport outcomes",
        encounters=len(withdrawals), max_line_px=maximum)


def verify_preparation(ids, code, species, tier, special, start):
    params = species + b"".join(setvar(ids, var, val) for var, val in enumerate(tier, 0x8005))
    prepare = struct.pack("<BHH", ids["SCR_OP_SPECIALVAR"], 0x800D, ids["SPECIAL_"+special])
    launch = struct.pack("<BH", ids["SCR_OP_SPECIAL"], ids["SPECIAL_"+start])
    require(params + prepare in code and launch in code, f"{special}: incompatible Model B or battle entry")


def setup(game, home):
    game.new_game(home)
    game.at(PROFESSORS[home])
    game.starter_menu(home, 0)
    train(game)
    game.write(game.blocks()[0] + HZSV_OFFSET + 404, struct.pack("<H", 0x7FF))
    game.run_fixture(struct.pack("<BHH", game.symbols["SCR_OP_ADDITEM"], 4, 30))


def set_fixture_home(game, home):
    def update(record):
        record[12] = home
        # HZSV v3 home must have its reached flag even in a staged save.
        record[region_offset(home) + 4 + 225//8] |= 1 << (225 % 8)

    _patch_hzsv(game, update)
    require(game.record()[12] == home, f"Could not stage {REGIONS[home]} home")


def open_floor(maps, name, *, near=None):
    """Find a dry checkpoint out of the way of objects, triggers and warps."""
    width, height, cells, primary, secondary, limit = maps.grid(maps.ids[name])
    objects, warps, coords, signs, _ = maps.rows(name)
    blocked = {o[2:4] for o in objects} | {r[:2] for r in warps+coords+signs}
    target = near or (width//2, height//2)
    choices = []
    for y in range(1, height-1):
        for x in range(1, width-1):
            cell = cells[y*width+x]
            tile = cell & 0x3FF
            behavior = primary[tile] if tile < limit else secondary[tile-limit]
            if not cell & 0xC00 and cell >> 12 in (0, 3) and behavior in (0, 2, 8) and (x, y) not in blocked:
                choices.append((x, y))
    require(choices, f"{name}: no dry checkpoint")
    return min(choices, key=lambda p: abs(p[0]-target[0])+abs(p[1]-target[1]))


def hear(game, maps, music, name):
    _, row = music[name]
    prefix = "night_" if game.read("gTimeOfDay", 8) == 3 and "night_song" in row else ""
    track, number = row[prefix+"song"], row[prefix+"song_id"]
    song_address, = read(maps.rom, "<I", game.symbols["gSongTable"]+(0 if number == 0xFFFF else number)*8)
    game.wait(lambda: game.map_is(name) and game.field_control() and no_fade(game)
              and game.read("sCurrentMapMusic", 16) == number
              and game.read("gMPlayInfo_BGM") == song_address,
              f"{name} playing {track} ({number})", 1200)
    game.gba.step(30)
    return dict(map=name, song=track, song_id=number)


def play_bgm(rom, ids, maps, music, out, checks):
    with cartridge(rom, ids, out, "regional-bgm", WorldMapGame) as (game, shot, _):
        setup_career(game)
        stage_badges(game, high=True)
        progress(game, 132, 134, 136, 137, 159, 175, 192, 193, 194, 195, 199, 200, 203)
        rows = []
        for name in BGM_CHECKPOINTS:
            game.repel_warp(name, *open_floor(maps, name))
            rows.append(hear(game, maps, music, name))
            if name in ("MAP_JOHTO_MT_SILVER_SUMMIT", "MAP_SINNOH_FIGHT_AREA"):
                picture(shot, out, name.removeprefix("MAP_").lower())
        for city, door in CITY_DOORS:
            point, = [r[:2] for r in maps.rows(city)[1] if r[5]*256 + r[4] == maps.ids[door]]
            game.repel_warp(city, *open_floor(maps, city, near=(point[0], point[1]+1)))
            rows.append(hear(game, maps, music, city))
            walk_portal(game, maps, city, door, point=point)
            rows.append(hear(game, maps, music, door))
            walk_portal(game, maps, door, city, point=maps.rows(door)[1][0][:2])
            rows.append(hear(game, maps, music, city))
        add(checks, f"Live BGM player and current map song agree on {len(rows)} arrivals", arrivals=rows)


def check_battle(game, action, species, expected, withdrawal, out, shot=None, *, southern_island=False):
    game.wait(lambda: game.callback("CB2_InitBattle"), f"{species} battle", 5000, A)
    game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, f"{species} action menu", 6000, A)
    mon = game.party(0, enemy=True)
    actual = unpack_mon(mon)[5]
    require((actual, mon[84]) == (game.symbols["SPECIES_"+species], expected),
            f"{species}: expected level {expected}, got species={actual}, level={mon[84]}")
    if southern_island:
        southern_island_mon(game, mon, species)
    if shot is not None:
        picture(shot, out, species.lower()+"-battle")
    escape_or_catch(game, action)
    if action != CAUGHT:
        game.wait(lambda: game.task("Task_DrawFieldMessage") is not None and game.message_is(withdrawal),
                  f"{species} withdrawal after outcome {action}", 15000, A)
    game.settle(f"{species} battle return after outcome {action}", 20000)
    require(game.read("gBattleOutcome", 8) == action, f"{species} unexpected battle outcome")
    if action == CAUGHT:
        members = [unpack_mon(game.party(i))[5] for i in range(6)]
        require(actual in members, f"{species} was not caught into the player's party")
        if southern_island:
            southern_island_mon(game, game.party(members.index(actual)), f"Caught {species}")


def southern_island_mon(game, mon, label):
    pid, _, data, growth, *_ = unpack_mon(mon)
    require(struct.unpack_from("<H", data, growth+2)[0] & 0x3FF == game.symbols["ITEM_SOUL_DEW"],
            f"{label} lost its held Soul Dew")
    # Substructure 3 ends with the modernFatefulEncounter bit.
    misc = SUBSTRUCTURES[pid % 24].index(3) * 12
    require(data[misc+11] & 0x80, f"{label} lost modernFatefulEncounter")


def entry_script(game, *, values=(), flags=()):
    ids = game.symbols
    return (b"".join(setvar(ids, var, value) for var, value in values)
            + b"".join(struct.pack("<BH", ids["SCR_OP_SETFLAG"], value) for value in flags))


def hoenn_start(game, home):
    setup(game, KANTO)
    game.grant_campaign_badges(KANTO, 4)
    game.at(PROFESSORS[KANTO])
    game.grant_pass(KANTO)
    game.at(game.piers[KANTO])
    game.sail(KANTO, HOENN, first=True)
    game.visit_hoenn()
    require(game.record()[12] == KANTO, "Guest Hoenn ferry changed the home region")
    if home == HOENN:
        set_fixture_home(game, HOENN)
    # Keep one free party slot for each tested capture.
    game.campaign_party = game.campaign_party + bytes(500)


def roamer_state(game):
    raw = game.gba.read(game.blocks()[0] + ROAMER_SAVE_OFFSET, 0x1C)
    personality, species, hp, level, status_a = struct.unpack_from("<IHHBB", raw, 4)
    return personality, species, hp, level, raw[0x13], status_a | raw[0x14] << 8


def sail_to_southern_island(game, maps, home, shot, out, checks):
    # Stage Hoenn Hall of Fame clear and its native docked ship. The attendant
    # must initialize the roamer, give the ticket and dispatch the ferry herself.
    ship = struct.pack("<BH", game.symbols["SCR_OP_CLEARFLAG"], 0x35D)
    game.warp(HARBOR, 11, 12, entry_script(game, flags=(GAME_CLEAR,)) + ship)
    ticket = game.symbols["ITEM_EON_TICKET"]
    require(not any(event_flag(game, flag) for flag in (EON_FERRY, EON_SHOWN, ROAMER_CHOSEN))
            and game.item_count(KEY_ITEMS, ticket) == 0, "Southern Island fixture started with an event receipt")
    x, y = maps.rows(HARBOR)[0][0][2:4]
    travel(game, maps, goal=(x, y+1))
    game.face_for_step(UP)
    if home == HOENN:
        pocket = game.symbols["gBagPockets"] + 8 * KEY_ITEMS
        slots, packed = struct.unpack("<IH", game.gba.read(pocket, 6))
        capacity = packed & 0x3FF
        original = game.gba.read(slots, capacity * 4)
        key = game.gba.read16(game.gba.core, game.blocks()[1] + 0x44)
        game.write(slots, struct.pack("<HH", game.symbols["ITEM_SS_TICKET"], key ^ 1) * capacity)
    game.gba.press(A)
    choice = int(home == KANTO)
    game.menu(choice, "Lilycove red/blue roamer choice", advance=True)
    if home == HOENN:
        game.wait(lambda: game.message_is("gText_TooBadBagIsFull"), "Lilycove full Key Items pocket", 2400, A)
        game.settle("Lilycove bag-full refusal")
        require(game.map_is(HARBOR) and game.item_count(KEY_ITEMS, ticket) == 0
                and not any(event_flag(game, flag) for flag in (EON_FERRY, EON_SHOWN)),
                "A full Key Items pocket consumed the Eon Ticket ferry unlock")
        game.write(slots, original)
        game.gba.press(A)
        add(checks, "Lilycove bag-full refusal ends the script and leaves the Eon Ticket available")
    game.wait(lambda: game.message_is("HorizonM95_EonTicketText"), "Lilycove Eon Ticket offer", 1800)
    if home == HOENN:
        game.gba.step(40)
        picture(shot, out, "lilycove-eon-ticket")
    game.wait(lambda: game.map_is(EXTERIOR) and game.field_control(), "native first-time Eon Ticket ferry", 10000, A)
    require(game.item_count(KEY_ITEMS, ticket) == 1 and
            all(event_flag(game, flag) for flag in (EON_FERRY, EON_SHOWN, ROAMER_CHOSEN)),
            "The Lilycove ferry failed to award or register the native ticket")
    _, species, hp, level, active, status = roamer_state(game)
    expected = "LATIOS" if choice else "LATIAS"
    require(game.save_variable(0x40D5) == choice and species == game.symbols["SPECIES_"+expected]
            and level == 40 and active and hp > 0 and not status, "The Lilycove choice did not start a Lv. 40 roamer")
    walk_portal(game, maps, EXTERIOR, ISLAND, point=(14, 5))
    add(checks, f"{REGIONS[home]} home: Lilycove awarded the Eon Ticket, sailed and entered Southern Island",
        roamer=expected, roamer_level=level, ticket=ticket)


def enter_roamer_battle(game, maps, level):
    route = "MAP_ROUTE117"
    width, _, cells, primary, secondary, _ = maps.grid(maps.ids[route])
    behaviors = primary + secondary
    objects = {row[2:4] for row in maps.rows(route)[0]}
    grass = {(i % width, i // width) for i, cell in enumerate(cells)
             if not cell & 0xC00 and behaviors[cell & 0x3FF] == 2} - objects
    x, y = min((x, y) for x, y in grass if (x+1, y) in grass)
    game.warp(route, x, y, entry_script(game, values=((0x4021, 2000),)))
    game.prepare_campaign_party()
    # One level below the roamer, the lead repels ordinary Route 117 wild
    # Pokémon while retaining the existing combat fixture's stats.
    game.write(game.symbols["gParties"]+84, bytes((level-1,)))
    group, number = divmod(maps.ids[route], 256)
    location = bytes((group, number))
    # Deterministically place the active roamer on this route. Only walking the
    # grass can now start a battle through the normal wild encounter path.
    game.write(game.symbols["sRoamerLocation"], location)
    for step in range(240):
        before = game.tile()
        require(before == (x+step%2, y), "Route 117 roamer probe left the grass")
        for _ in range(45):
            game.gba.step(keys=RIGHT if step % 2 == 0 else LEFT)
            if game.tile() != before or not game.field_control():
                break
        game.gba.step(18)
        if not game.field_control():
            game.wait(lambda: game.callback("CB2_InitBattle"), "native roaming encounter", 5000, A)
            game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, "roamer action menu", 6000, A)
            require(game.read("gBattleTypeFlags") & (1 << 10) and game.read("gEncounteredRoamerIndex", 8) == 0,
                    "Route 117 did not start the native slot-zero roamer battle")
            return location
    raise ValueError("The native roamer never appeared in Route 117 grass")


def play_roamer(game, maps, home, checks):
    stage_badges(game)
    personality, species, _, level, active, _ = roamer_state(game)
    require(active and level == 40, "Expected the original Lv. 40 harbor roamer")
    battle_rows = []
    for action, expected in ((WON, 40), (RAN, 81), (CAUGHT, 81)):
        if action == RAN:
            stage_badges(game, high=True)
        before = enter_roamer_battle(game, maps, expected)
        mon = game.party(0, enemy=True)
        pid, _, _, _, _, opponent, _ = unpack_mon(mon)
        hp, max_hp = struct.unpack_from("<HH", mon, 86)
        require((pid, opponent, mon[84]) == (personality, species, expected) and hp == max_hp > 0,
                f"Expected the same fully healed Lv. {expected} roamer")
        escape_or_catch(game, action)
        game.settle(f"roamer battle return after outcome {action}", 20000)
        require(game.read("gBattleOutcome", 8) == action, f"Wrong roamer battle outcome, expected {action}")
        pid, opponent, hp, level, active, status = roamer_state(game)
        after = game.gba.read(game.symbols["sRoamerLocation"], 2)
        require((pid, opponent, level) == (personality, species, expected) and after != before,
                "The roamer lost its identity, level, or relocation")
        require(bool(active) == (action != CAUGHT), f"Roamer activity is wrong after outcome {action}")
        if action == WON:
            require(hp == max_hp and status == 0, "A knocked-out roamer did not recover full HP and clear status")
        if action == CAUGHT:
            require(any((member[0], member[5]) == (personality, species) for member in
                        (unpack_mon(game.party(i)) for i in range(6))), "The roamer catch is missing from the party")
        battle_rows.append(dict(outcome=action, level=level, hp=hp, active=bool(active), location=list(after)))
    add(checks, f"{REGIONS[home]} home: native Lv. 40 → 81 roamer survives KO and flee and retires on capture",
        battles=battle_rows)


def hoenn_approach(game, maps, enc, name):
    game.prepare_campaign_party()
    if enc.weather:
        x, y = maps.rows(name)[2][0][:2]
        travel(game, maps, goal=(x, y+1))
        game.face_for_step(UP)
        game.gba.step(20, UP)
    elif enc.native == "Lati":
        travel(game, maps, goal=(13, 12))
        game.face_for_step(UP)
        game.gba.press(A)
    else:
        pos = maps.rows(name)[0][enc.local_id-1][2:4]
        travel(game, maps, adjacent=pos)
        game.gba.press(A)


def hoenn_reentry(game, maps, name, enc, inactive_coords):
    warps = maps.rows(name)[1]
    # The Regis' rear chambers have real self-warps that reload their map.
    if enc.start == "StartRegiBattle":
        walk_portal(game, maps, name, name, point=warps[2][:2])
        walk_portal(game, maps, name, name, point=warps[1][:2])
        return
    row = warps[0]
    target = next(n for n, value in maps.ids.items() if value == row[5]*256 + row[4])
    walk_portal(game, maps, name, target, point=row[:2], inactive_coords=inactive_coords)
    walk_portal(game, maps, target, name, point=maps.rows(target)[1][row[3]][:2])


def play_hoenn(rom, ids, maps, out, checks):
    names = {n: p for p, n in linked_header_names(maps).items()}
    map_ids = {p: n for n, p in maps.ids.items()}
    for home in (HOENN, KANTO):
        with cartridge(rom, ids, out, f"{REGIONS[home].lower()}-hoenn", WorldMapGame) as (game, shot, _):
            hoenn_start(game, home)
            for enc in legends.ENCOUNTERS:
                name = map_ids[names[enc.room]]
                stage_badges(game)
                caught, hide = HOENN_FLAGS[enc.native]
                lati = enc.native == "Lati"
                inactive_coords = ()
                values, flags = (), ()
                if enc.native == "Rayquaza":
                    values = ((0x40CA, 2), (0x40D7, 1))
                    flags = (0x305,)  # The awakened cutscene actor has flown away.
                    inactive_coords = ((14, 9),)
                elif enc.weather:
                    values = ((0x4037, 1 if enc.native == "Groudon" else 9), (0x4038, 0), (0x4039, 0))
                elif enc.start == "StartRegiBattle":
                    flags = (0x8B0 + caught - 0x1BB,)
                object_pos = maps.rows(name)[0][enc.local_id-1][2:4]
                initial = ((13, 12) if lati else
                           (maps.rows(name)[2][0][0], 27) if enc.weather else (object_pos[0], object_pos[1]+1))
                if lati:
                    sail_to_southern_island(game, maps, home, shot, out, checks)
                else:
                    game.warp(name, *initial, entry_script(game, values=values, flags=flags))
                species = enc.species[int(lati and home == KANTO)]
                levels = []
                for action in (WON, RAN, CAUGHT):
                    if action == RAN:
                        stage_badges(game, high=True)
                    expected = expect_level(enc.tier, 17 if action == WON else 78)
                    require(not event_flag(game, caught), f"{species} was already retired")
                    hoenn_approach(game, maps, enc, name)
                    check_battle(game, action, species, expected, enc.label+"_Text", out,
                                 shot if home == HOENN and enc.native == "Rayquaza" and action == CAUGHT else None,
                                 southern_island=lati)
                    require(event_flag(game, caught) == (action == CAUGHT), f"{species}: wrong capture flag")
                    if enc.weather:
                        require(game.save_variable(0x4039) == (action == CAUGHT),
                                f"{species}: weather event closed without a capture")
                    require(game.object_tile(enc.local_id) is None and event_flag(game, hide),
                            f"{species} remains active during this visit")
                    hoenn_reentry(game, maps, name, enc, inactive_coords)
                    if lati:
                        # The sign handles cutscene reentry. A caught save must run
                        # its ordinary sign script without spawning the actor.
                        if action == CAUGHT:
                            hoenn_approach(game, maps, enc, name)
                            game.wait(lambda: game.message_is("SouthernIsland_Interior_Text_Sign"),
                                      "Southern Island sign after capture", 1800)
                            game.settle("Southern Island retired")
                    else:
                        travel(game, maps, goal=initial, inactive_coords=inactive_coords)
                        require(event_flag(game, hide) == (action == CAUGHT)
                                and (game.object_tile(enc.local_id) is None) == (action == CAUGHT),
                                f"{species}: wrong visibility after controller re-entry")
                    levels.append(expected)
                caught_details = dict(modern_fateful_encounter=True, held_item="ITEM_SOUL_DEW") if lati else {}
                add(checks, f"{REGIONS[home]} home: {species} {levels[0]} → {levels[-1]}, KO/flee return and catch",
                    levels=levels, outcomes=[WON, RAN, CAUGHT], **caught_details)
            play_roamer(game, maps, home, checks)


def message(game, label):
    game.gba.press(A)
    game.wait(lambda: game.task("Task_DrawFieldMessage") is not None and game.message_is(label), label, 6000, A)
    game.settle(label, 6000)


def enter_origin_rift(game, maps):
    walk_portal(game, maps, SPRING, TURNBACK, point=(23, 11))
    travel(game, maps, goal=(12, 16))
    game.face_for_step(UP)
    game.gba.press(A)
    game.wait(lambda: game.message_is("HorizonM94_PortalText"), "Turnback Cave rift offer", 1800, A)
    game.yes("Distortion World rift", advance=True)
    game.wait(lambda: game.field_control() and game.map_is(GIRATINA), "Turnback Cave to Origin chamber", 1800)


def turnback_shadow(game, caught):
    game.repel_warp(SHADOW_ROOM, 12, 16)
    game.face_for_step(UP)
    message(game, "HorizonM94_ShadowGoneText" if caught else "HorizonM94_ShadowText")
    require((game.object_tile(1) is None) == caught and not event_flag(game, BASE+8),
            "Origin capture changed the independent Turnback catch receipt")


def play_giratina(rom, ids, maps, out, checks):
    with cartridge(rom, ids, out, "origin-giratina", WorldMapGame) as (game, shot, _):
        setup_career(game)
        stage_badges(game)
        progress(game, 159, 174, 175, 192, 193, 194, 195, 200)
        game.repel_warp(GIRATINA, 12, 11)
        for action in (WON, RAN, CAUGHT):
            if action == RAN:
                stage_badges(game, high=True)
            require(not game.flag(SINNOH, 196), "Giratina has already been caught")
            game.prepare_campaign_party()
            travel(game, maps, adjacent=(12, 10))
            game.gba.press(A)
            check_battle(game, action, "GIRATINA_ORIGIN",
                         expect_level(legends.GIRATINA_TIER, 17 if action == WON else 78),
                         "HorizonSinnoh_GiratinaWithdrawText", out, shot if action == CAUGHT else None)
            caught = action == CAUGHT
            require(game.flag(SINNOH, 197) and game.flag(SINNOH, 196) == caught and game.object_tile(1) is None,
                    "Giratina story resolution, capture receipt or withdrawal disagrees with battle")
            walk_portal(game, maps, GIRATINA, SPRING, point=(12, 4))
            if action == WON:
                travel(game, maps, adjacent=(22, 12))
                message(game, "HorizonSinnoh_SpringCynthiaIntroText")
                require(game.flag(SINNOH, 198), "Cynthia did not complete Sendoff Spring after KO")
                game.repel_warp(LAB, 6, 5)
                game.face_for_step(UP)
                message(game, "HorizonM94_OrbsText")
                require(game.flag(SINNOH, 199) and all(event_flag(game, BASE+i) for i in (18, 19)),
                        "Rowan did not resolve the story and grant the two Orbs after KO")
            turnback_shadow(game, caught)
            game.repel_warp(SPRING, 23, 12)
            enter_origin_rift(game, maps)
            travel(game, maps, goal=(12, 9))
            require((game.object_tile(1) is None) == caught and game.flag(SINNOH, 199),
                    "Origin chamber re-entry lost Giratina availability or the Rowan debrief")
            if caught:
                require(ids["SPECIES_GIRATINA_ALTERED"] in [unpack_mon(game.party(i))[5] for i in range(6)],
                        "Captured Origin Forme did not normalize upon leaving the realm")
        mine = "MAP_SINNOH_OREBURGH_MINE_B2F"
        rock = maps.rows(mine)[0][7][2:4]
        game.repel_warp(mine, *open_floor(maps, mine, near=rock))
        require(game.object_tile(8) == rock and not event_flag(game, 0x4E8),
                "Giratina capture hid Roark's demonstration rock")
        game.repel_warp(GIRATINA, 12, 11)
        require(event_flag(game, 0x4E8) and game.object_tile(1) is None,
                "Roark's demonstration rock reopened the Origin encounter")
        add(checks, "Origin Giratina levels 47/84, real KO/flee/catch, Sendoff Spring, Rowan and Turnback re-entry",
            levels=[47, 84], outcomes=[WON, RAN, CAUGHT], roark_visibility_isolated=True)


def write_legacy(rom, ids, out, home, family):
    slug = f"{family}-{REGIONS[home].lower()}"
    with cartridge(rom, ids, out, slug+"-writer", WorldMapGame) as (game, _, private):
        opening = home if home in (JOHTO, KANTO) else KANTO
        game.new_game(opening)
        game.at(PROFESSORS[opening])
        game.starter_menu(opening, 0)
        if opening != home:
            set_fixture_home(game, home)
        game.grant_campaign_badges(home, home + 1)
        game.set_qualifications(1 << (home % 3))
        name, point = LEGACY_POINTS[home]
        game.repel_warp(name, *point)
        return os.getpid(), save_fixture(game, private, out, slug)


def cold_legacy(rom, ids, out, slug, home, writer, saved):
    flash, snapshot, party = saved
    require(writer != os.getpid(), "Cold Continue reused the old emulator process")
    with cartridge(rom, ids, out, slug+"-reader", WorldMapGame, flash=flash) as (game, _, _):
        resumed = Game.continue_game(game)
        game.wait(lambda: game.field_control() and no_fade(game), "visible cold Continue", 1200)
        require(resumed == snapshot and game.gba.read(ids["gParties"], 600) == party,
                f"{slug}: HZSV, location, player identity or party changed")
        require(game.record()[12] == home, f"{slug}: wrong starting region")
        game.gba.step(60)
        require(game.field_control() and game.map_is(LEGACY_POINTS[home][0]), f"{slug}: unsafe overworld")
        return dict(writer_pid=writer, reader_pid=os.getpid(), map=game.map_id, save_sha256=sha256(flash).hexdigest())


def verify(args, checks):
    rom, receipt, ids, maps = load_bundle(args.bundle or latest_bundle())
    world = receipt["conversion"]["m5_world"]
    releases = [(version, load_bundle(bundle, RELEASE_SHA[version])) for version, bundle in
                (("v1.0.0", args.legacy_v10), ("v1.1.0", args.legacy_v11))]
    audit_budgets(receipt, checks)
    headers = dict(linked_maps(maps.rom, maps.groups, _elf_symbols(maps.elf)))
    require(topology(maps) == expected_topology(ids), "A linked map ID, warp or map flag owner changed")
    imported = hidden_events(maps)
    from ds_to_gba.donor_items_m5 import BANKS
    flags = [0x1F4 + ((word >> 11) & 8191) for *_, word in imported]
    expected = {"kanto": 99, "johto": 66, "sinnoh": 221}
    require(len(flags) == len(set(flags)) == sum(n for k, n in expected.items() if k + "_items" in world)
            and all(sum(f in BANKS[k] for f in flags) == n for k, n in expected.items() if k + "_items" in world),
            "Unexpected hidden items")
    print("PASS", len(imported), "imported hidden items")
    constants = parse_all_elf_map_symbols(maps.elf)
    current = linked_header_names(maps)
    for version, (_, _, _, baseline) in releases:
        audit_map_ids(current, linked_header_names(baseline), constants, parse_all_elf_map_symbols(baseline.elf))
        add(checks, f"{version} linked map and HZSV map IDs preserved")
    audit_placeholders(maps.rom, maps.elf, ids, checks, world)
    checks.extend(verify_gold_master_warp_collision(rom, maps.elf, maps.groups, world))
    slots, warps = world_totals(ids)
    add(checks, f"All {slots:,} map slots, {warps:,} warp records and map flag owners match the pinned topology",
        flag_collisions=0, topology_sha256=expected_topology(ids))
    music = audit_bgm(maps, ids, world["regional_bgm"], checks)
    audit_encounters(maps, ids, world, headers, checks)
    fields = ("overworld_palette_budget", "johto_polish", "sinnoh_polish", "kanto_polish_obj_palette_budget",
              "stadium_obj_palettes", "kanto_legendaries", "johto_m92", "johto_m93", "sinnoh_m94a", "sinnoh_m94b")
    peak = 0
    for field in fields:
        value = world[field]
        groups = [value[key] for key in ("obj_palettes", "obj_palette_budget") if key in value]
        peak = max(peak, *(number for group in groups or [value] for number in group.values() if isinstance(number, int)))
    require(peak <= 14, f"Regional OBJ palette budget exceeded ({peak}/16)")
    add(checks, f"Regional OBJ palette receipts peak at {peak}/16")
    out = args.out_dir
    if not args.static_only:
        ids = symbols(rom) | ids
        play_bgm(rom, ids, maps, music, out, checks)
        play_hoenn(rom, ids, maps, out, checks)
        play_giratina(rom, ids, maps, out, checks)
        for version, (old, _, old_ids, _) in releases:
            for home, region in enumerate(REGIONS):
                writer, saved = fresh_process(write_legacy, old, symbols(old) | old_ids, out, home, version)
                slug = f"{version}-{region.lower()}"
                details = fresh_process(cold_legacy, rom, ids, out, slug, home, writer, saved)
                add(checks, f"{version} {region} home FLASH1M cold Continue", **details)
    measured = receipt["measured"]
    lines = ["# M9.5 regional BGM and Legendary harmonization", "",
             f"- Bundle `{rom.parent.resolve()}`",
             f"- ROM SHA-256 `{receipt['sha256'][rom.name]}`",
             f"- ELF SHA-256 `{receipt['sha256'][rom.with_suffix('.elf').name]}`",
             f"- Linked ROM {measured['rom_used_bytes']:,} B",
             f"- SaveBlock1 headroom {measured['save_block1_headroom_after_hzsv_bytes']:,} B",
             "", "## Checks", "", *(f"- PASS {check['case']}" for check in checks)]
    if not args.static_only:
        lines.extend(("", "[3× mGBA captures](screenshots.txt) · [Verification data](verification.json)"))
    (out/"report.md").write_text("\n".join(lines)+"\n")

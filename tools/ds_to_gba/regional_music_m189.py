"""Stage the M5 regional scores from the pinned GBA arrangements and Platinum sequences."""

from collections import defaultdict
from hashlib import sha256
import struct


# Keep the first 31 IDs stable, including across saved music overrides.
STEMS = """
hg_new_bark hg_cherrygrove hg_violet hg_azalea hg_goldenrod hg_ecruteak
hg_route29 hg_route30 hg_route34 hg_national_park hg_vs_gym_leader
hg_vs_rocket hg_vs_champion hg_vs_ho_oh hg_vs_lugia
dpp_twinleaf dpp_jubilife dpp_hearthome dpp_eterna dpp_snowpoint
dpp_route209 dp_route216_day dpp_lake dpp_mt_coronet dpp_vs_galactic
dpp_vs_cyrus dpp_vs_cynthia dpp_vs_dialga_palkia dp_spear_pillar
hg_vs_arceus dp_hall_of_origin
hg_elm_lab hg_dance_theater hg_cianwood hg_route26 hg_route38 hg_route42
hg_sprout_tower hg_union_cave hg_lighthouse hg_ice_path hg_burned_tower
hg_bell_tower hg_dragons_den hg_ruins_of_alph hg_team_rocket_hq hg_rocket_takeover
hg_poke_center hg_poke_mart hg_gym hg_ss_aqua hg_pokemon_league hg_hall_of_fame hg_victory_road
hg_surf hg_cycling hg_vs_wild hg_vs_trainer hg_vs_rival hg_vs_raikou hg_vs_entei hg_vs_suicune
hg_victory_gym_leader hg_victory_trainer hg_victory_wild
hg_encounter_rival hg_encounter_rocket hg_encounter_sage
hg_encounter_boy_1 hg_encounter_boy_2 hg_encounter_girl_1 hg_encounter_girl_2
hg_encounter_suspicious_1 hg_encounter_suspicious_2
pl_sandgem dpp_lab dpp_floaroma dpp_oreburgh pl_pastoria dpp_veilstone dpp_sunyshore
dpp_canalave dpp_pokecenter dpp_eterna_forest dpp_old_chateau dpp_galactic_hq dpp_victory_road
dpp_league_inside dpp_league_outside dpp_battle_hall dpp_route201 dpp_route203 dpp_route205
dpp_route206 dpp_route210 dpp_route213 dpp_route225 dpp_route228 dpp_vs_wild dpp_cycling
dpp_encounter_galactic dpp_victory_galactic dpp_victory_wild
dp_stark_mountain dp_lake_caverns dp_snowpoint_night dp_route216_night
""".split()

# Original nitrosfx streams fill gaps in the two GBA collections. In
# particular Platinum has separate night arrangements, not tempo shifts.
PLATINUM = {
    "pl_sandgem": "SEQ_TOWN02_D",
    "pl_pastoria": "SEQ_CITY06_D",
    "pl_vs_sinnoh_gym": "BATTLE_GYM_LEADER",
    "pl_vs_giratina": "BATTLE_GIRATINA",
    "pl_distortion_world": "SEQ_PL_D_GIRATINA",
    "pl_vs_sinnoh_trainer": "BATTLE_TRAINER",
    "pl_vs_sinnoh_rival": "BATTLE_RIVAL",
    "pl_vs_sinnoh_elite": "BATTLE_ELITE_FOUR",
    "pl_vs_sinnoh_legendary": "BATTLE_LEGENDARY",
    "pl_vs_lake_guardian": "BATTLE_LAKE_GUARDIAN",
    "pl_vs_commander": "BATTLE_GALACTIC_CMDR",
    "pl_vs_regigigas": "BATTLE_REGI_TRIO",
    "pl_oreburgh_mine": "SEQ_D_04",
    "pl_cave": "SEQ_D_05",
    "pl_galactic_lobby": "SEQ_D_GINLOBBY",
    "pl_galactic_control": "SEQ_THE_EVENT04",
    "pl_jubilife_tv": "SEQ_BLD_TV",
    "pl_contest": "SEQ_BLD_CON",
    "pl_sinnoh_hall_of_fame": "SEQ_BLD_DENDO",
    "pl_sinnoh_gym": "SEQ_GYM",
    "pl_sinnoh_mart": "SEQ_FS",
    "pl_sinnoh_surf": "SEQ_NAMINORI",
    "pl_fight_area": "SEQ_CITY11_D",
    "pl_fight_area_night": "SEQ_CITY11_N",
    "pl_pokecenter_night": "SEQ_PC_02",
    "pl_twinleaf_night": "SEQ_TOWN01_N",
    "pl_sandgem_night": "SEQ_TOWN02_N",
    "pl_floaroma_night": "SEQ_TOWN03_N",
    "pl_route225_night": "SEQ_TOWN06_N",
    "pl_route213_night": "SEQ_TOWN07_N",
    "pl_route201_night": "SEQ_ROAD_A_N",
    "pl_route203_night": "SEQ_ROAD_B_N",
    "pl_route205_night": "SEQ_ROAD_C_N",
    "pl_route206_night": "SEQ_ROAD_D_N",
    "pl_route209_night": "SEQ_ROAD_E_N",
    "pl_route210_night": "SEQ_ROAD_F_N",
    "pl_route228_night": "SEQ_ROAD_BZA_N",
    "pl_jubilife_night": "SEQ_CITY01_N",
    "pl_canalave_night": "SEQ_CITY02_N",
    "pl_oreburgh_night": "SEQ_CITY03_N",
    "pl_eterna_night": "SEQ_CITY04_N",
    "pl_hearthome_night": "SEQ_CITY05_N",
    "pl_pastoria_night": "SEQ_CITY06_N",
    "pl_veilstone_night": "SEQ_CITY07_N",
    "pl_sunyshore_night": "SEQ_CITY08_N",
    "pl_league_outside_night": "SEQ_CITY10_N",
    "pl_sinnoh_victory_trainer": "VICTORY_TRAINER",
    "pl_sinnoh_victory_gym_leader": "VICTORY_GYM_LEADER",
    "pl_victory_elite": "VICTORY_ELITE_FOUR",
    "pl_victory_champion": "VICTORY_CHAMPION",
    "pl_victory_cyrus": "VICTORY_CYRUS",
    "pl_encounter_barry": "SEQ_THE_RIV",
    "pl_encounter_sinnoh_boy": "SEQ_EYE_BOY",
    "pl_encounter_sinnoh_girl": "SEQ_EYE_GIRL",
    "pl_encounter_elite": "SEQ_EYE_ELITE",
    "pl_encounter_champion": "SEQ_EYE_CHAMP",
}
# The two daytime upgrades retain their original song-table positions.
STEMS.extend(stem for stem in PLATINUM if stem not in STEMS)
STEMS.extend(("hg_clair", "hg_eusine", "hg_kimono_girl", "hg_rival_exit", "dp_legend_appears", "dpp_tv",
              "hg_caught"))
ALIASES = {
    "hg_vs_gym_leader": "vs_johto_gym", "hg_vs_champion": "vs_lance_red",
    "dp_route216_day": "route216", "hg_vs_wild": "vs_johto_wild", "dpp_vs_wild": "vs_sinnoh_wild",
    "hg_vs_trainer": "vs_johto_trainer", "hg_vs_rival": "vs_johto_rival",
    "hg_surf": "johto_surf", "hg_gym": "johto_gym", "hg_hall_of_fame": "johto_hall_of_fame",
    "hg_victory_trainer": "johto_victory_trainer", "hg_victory_gym_leader": "johto_victory_gym_leader",
    "hg_caught": "johto_caught",
    **{f"{prefix}_{name}": f"{region}_{name}" for prefix, region in (("hg", "johto"), ("dpp", "sinnoh"))
       for name in ("victory_road", "victory_wild", "cycling")},
}


def symbol(stem):
    return "mus_horizon_" + ALIASES.get(stem, stem.split("_", 1)[1])


SONGS = {symbol(stem).upper(): number for number, stem in enumerate(STEMS, 610)}
if len(SONGS) != len(STEMS) or any(f"{name}_{i}" in SONGS for name in SONGS for i in range(1, 11)):
    raise ValueError("duplicate regional song symbol")


def vlq(value):
    out = [value & 127]
    while value > 127:
        value >>= 7
        out.append(128 | (value & 127))
    return bytes(reversed(out))


def events(chunk, nitro=False):
    """Expand running status and deltas in a Standard MIDI File track."""
    offset = 0

    def byte():
        nonlocal offset
        if offset == len(chunk):
            raise ValueError("truncated MIDI event")
        offset += 1
        return chunk[offset-1]

    def number():
        value = 0
        for _ in range(4):
            b = byte()
            value = (value << 7) | (b & 127)
            if b < 128:
                return value
        raise ValueError("truncated MIDI integer")

    tick = 0
    status = None
    while offset < len(chunk):
        tick += number()
        first = byte()
        if first >= 128:
            status = first
            first = None
        if status == 255:
            kind = byte()
            size = number()
            yield tick, bytes([255, kind]) + vlq(size) + bytes(byte() for _ in range(size))
            if kind == 47 and not nitro:
                return
        elif status in (240, 247):
            for _ in range(number()):
                byte()
        else:
            a = byte() if first is None else first
            msg = bytes([status, a])
            if status >> 4 not in (12, 13):
                msg += bytes([byte()])
            yield tick, msg


def parse(raw, nitro=False):
    fmt, count, division = struct.unpack_from(">HHH", raw, 8)
    if raw[:8] != b"MThd\0\0\0\6" or fmt > 1 or not 1 <= division < 0x8000:
        raise ValueError("unsupported MIDI header")
    offset = 14
    parts = []
    conductor = []
    sequences = []
    for index in range(count):
        magic, size = struct.unpack_from(">4sI", raw, offset)
        if magic != b"MTrk":
            raise ValueError("bad track")
        offset += 8
        stream = events(raw[offset:offset + size], nitro)
        offset += size
        if nitro:
            sequences.append(list(stream))
            continue
        channels = defaultdict(list)
        for tick, msg in stream:
            if msg[0] != 255:
                channels[msg[0] & 15].append((tick, msg))
            elif index == 0:
                conductor.append((tick, msg))
        for channel, part in sorted(channels.items()):
            if any(msg[0] >> 4 == 9 and msg[2] for _, msg in part):
                parts.append((channel, part))
    if nitro:
        from .nitro_m189 import score
        conductor, parts = score(sequences)
    return division, conductor, parts


# Bank 229 (55..83 continue at the start of 230). Numbers on the right
# are GM slots, except for the reserved native percussion and effect slots.
MIXED, RS, FRLG = 125, 126, 127
HG = {
    0: 0, 1: 1, 2: 2, 3: 4, 4: 5, 5: 11, 6: 12, 7: 13, 8: 14, 9: 9, 10: 10,
    11: 16, 12: 17, 13: 21, 14: 24, 15: 25, 16: 30, 17: 29, 18: 27,
    19: 32, 20: 33, 21: 36, 22: 38, 23: 48, 24: 40, 25: 42, 26: 45, 27: 46,
    28: 47, 29: 56, 30: 57, 31: 60, 32: 60, 33: 68, 34: 71, 35: 73, 36: 70,
    37: 55, 38: 80, 39: RS, 40: 116, 42: 107, 46: 80, 47: 98, 48: 80, 52: 80, 55: 78,
    61: 55, 62: RS, 63: 47, 65: 39, 66: 81, 67: 106, 68: 115, 69: 117, 70: 118, 71: 112,
    72: 113, 73: 52, 75: 52, 76: 119, 80: 0, 81: 117, 82: 56, 83: 57,
}
# HnS 191/192 and Platinum share the same instrument numbering. Replace
# the ambient noise programs with a soft sustained pad on the native bank.
DP = {
    0: 119, 1: RS, 2: 0, 3: 1, 4: 4, 5: 5, 6: RS, 7: 7, 9: 9, 11: 11, 12: 12, 14: 14,
    15: 2, 16: RS, 17: 16, 18: 17, 19: 19, 20: 81, 21: 21, 22: 22, 23: 120, 24: 24,
    26: 25, 27: 27, 28: 89, 29: 29, 30: 30, 31: 80, 32: 32, 33: 33, 34: 34, 35: 35,
    36: 36, 37: 37, 38: 38, 39: 39, 40: 40, 41: 48, 42: 80, 43: 89, 45: 45, 46: 46,
    47: 47, 48: 48, 49: 48, 50: 60, 51: 47, 52: 80, 54: 98, 55: 55, 56: 56, 57: 57,
    58: 58, 60: 60, 61: 30, 63: 80, 64: 38, 65: 65, 67: 80, 68: 68, 70: 80, 71: 71,
    72: 80, 73: 73, 74: 12, 75: 52, 76: 52, 77: 52, 78: 78, 80: 55, 81: 55, 105: 105,
}
# Morti uses unmodified GM program numbers and a channel-ten kit.
DPP = {p: p for p in range(MIXED)}
BANKS = {"hg": HG, "dp": DP, "dpp": DPP, "pl": DP}


def voice_slots():
    """128 twelve-byte ToneData records, all references resolve in the base engine."""
    slots = [None] * 128

    def assign(numbers, voice):
        for i in numbers:
            slots[i] = voice

    def sample(numbers, name, envelope="255, 0, 255, 200"):
        assign(numbers, f"voice_directsound 60, 0, DirectSoundWaveData_{name}, {envelope}")

    for numbers, name in ((range(4), "piano"), (range(40, 45), "strings"), (range(48, 52), "strings"),
                          ((55, 56, 59, 61, 62, 63), "trumpet"), ((57, 60), "french_horn"), ((58,), "tuba")):
        assign(numbers, f"voice_keysplit voicegroup_{name}_keysplit, keysplit_{name}")
    sample(range(4, 8), "sd90_classical_detuned_ep1_low", "255, 230, 64, 205")
    sample(range(8, 12), "sc88pro_glockenspiel", "255, 165, 51, 242")
    sample((12, 13, 114), "sc88pro_xylophone", "255, 235, 0, 204")
    sample((14, 15), "sc88pro_tubular_bell", "255, 165, 90, 216")
    sample(range(16, 19), "sc88pro_organ2")
    sample((19, 20), "sc88pro_church_organ3_low")
    sample((21, 22, 23), "sc88pro_accordion")
    sample((*range(24, 29), 104, 105, 106, 120), "sc88pro_nylon_str_guitar", "255, 234, 50, 180")
    sample((29, 30, 31), "sd90_classical_overdrive_guitar")
    sample((32, 33, 34), "sc88pro_fingered_bass")
    sample((35,), "sc88pro_fretless_bass")
    sample((36, 37), "sc88pro_slap_bass")
    sample((38, 39), "sc88pro_synth_bass")
    sample((45,), "sc88pro_pizzicato_strings", "255, 235, 0, 204")
    sample((46,), "sc88pro_harp", "255, 242, 51, 242")
    sample((47,), "sc88pro_timpani", "255, 232, 60, 210")
    sample((52, 53, 54, *range(88, 98)), "classical_choir_voice_ahhs", "72, 0, 220, 220")
    sample(range(64, 71), "sd90_classical_oboe")
    sample((*range(71, 78), 79, *range(108, 112)), "sc88pro_flute")
    sample((78,), "sd90_classical_whistle")
    assign((80,), "voice_square_1 60, 0, 0, 2, 0, 0, 12, 2")
    assign(range(81, 88), "voice_programmable_wave_alt 60, 0, ProgrammableWaveData_7, 0, 7, 15, 2")
    assign((84,), "voice_square_2 60, 0, 2, 0, 0, 12, 2")
    sample(range(98, 104), "sc88pro_harp")
    sample((107,), "unknown_koto_low")
    sample((112,), "sc88pro_jingle_bell")
    sample((113,), "sc88pro_tr909_hand_clap")
    sample((115,), "ethnic_flavours_hyoushigi")
    sample((116,), "sc88pro_taiko")
    sample((117,), "sd90_ambient_tom")
    sample((118,), "ethnic_flavours_kotsuzumi")
    sample((119,), "sc88pro_orchestra_cymbal_crash", "8, 0, 255, 180")
    sample(range(121, MIXED), "sc88pro_tambourine")
    assign((MIXED,), "voice_keysplit_all voicegroup_horizon_drums")
    assign((RS,), "voice_keysplit_all voicegroup_rs_drumset")
    assign((FRLG,), "voice_keysplit_all voicegroup_frlg_drumset")
    return tuple(slots)


DIRECT_LIMIT = 6


def voicegroup():
    slots = voice_slots()
    return "voice_group horizon_gm\n\t" + "\n\t".join(slots) + "\nvoicegroup_horizon_gm_end::\n"


# Native kits begin at 36. Avoid RS square-wave placeholders and FRLG
# snare substitutions on the hats. Preserve pitched tom runs where possible.
RS_KEYS = (36, 38, 40, 42, 46, 55, 57)
FRLG_KEYS = (37, 39, 41, 43, 45, 47, 48, 49, 50, 52, 53, 54, 56, 59, 60, 61, 62, 63, 64, 80)
DRUM_KEYS = {
    27: 36, 28: 36, 29: 39, 30: 38, 31: 60, 32: 36, 33: 36, 34: 38, 35: 36,
    44: 42, 51: 59, 58: 57, 60: 62, 65: 63, 66: 64, 67: 54, 68: 54, 69: 54,
    70: 54, 71: 80, 72: 80, 73: 56, 75: 60, 76: 62, 77: 63, 78: 64, 79: 64,
    80: 80, 81: 80, 82: 54, 83: 54, 84: 54, 85: 61, 86: 62, 87: 63,
}


def instrument(family, channel, program, key):
    voice = BANKS[family][program]
    if family == "pl" and program == 70:
        # Galactic Control layers three synth echoes. Each PSG oscillator
        # is monophonic, so give each echo its own hardware channel.
        voice = {2: 80, 3: 84, 4: 81}[channel]
    if family == "dpp" and channel == 9:
        voice = RS
    if voice == RS:
        if family == "hg" and key in (48, 50):
            key = 49
        elif family in ("dp", "pl") and program == 6 and key in (29, 31, 32):
            key = {29: 36, 31: 39, 32: 40}[key]
        else:
            key = DRUM_KEYS.get(key, key)
        if key in RS_KEYS:
            return RS, key
        if key not in FRLG_KEYS:
            raise ValueError(f"unmapped kit note {key}")
        return FRLG, key
    return voice, key


def drumset(tree):
    """Share the two native kits' ToneData for simultaneous hits."""
    root = tree / "sound/voicegroups/drumsets"
    kits = {}
    for name in ("rs", "frlg"):
        header, *kit = (root / f"{name}.inc").read_text().splitlines()
        if header != f"voice_group {name}_drumset, 36":
            raise ValueError(f"{name} drumset layout changed")
        kits[name] = dict(enumerate(kit, 36))
    lines = ["voice_group horizon_drums, 36"]
    for key in range(36, 81):
        tone = kits["rs" if key in RS_KEYS else "frlg"][key]
        if key in RS_KEYS + FRLG_KEYS and not tone.strip().startswith("voice_directsound"):
            raise ValueError(f"invalid native drum {key}")
        lines.append(tone)
    return "\n".join(lines) + "\n"


# Zero-based note-bearing parts in mid2agb order. Group echoes, sectional
# harmony and split percussion. Keep the principal line and bass independent.
FOLDS = {
    "hg_new_bark": ((0, 13), (1, 12), (3, 7), (2, 9)),
    "hg_violet": ((2, 7), (3, 13), (4, 10), (8, 12)),
    "hg_azalea": ((3, 10), (2, 11)),
    "hg_goldenrod": ((9, 10),),
    "hg_route30": ((0, 10), (1, 11), (6, 12), (2, 5)),
    "hg_national_park": ((6, 10), (7, 11)),
    "hg_vs_gym_leader": ((0, 12), (4, 5, 6), (9, 13)),
    "hg_vs_rocket": ((4, 11), (5, 12), (9, 10)),
    "hg_vs_champion": ((0, 1), (7, 12), (8, 11)),
    "hg_vs_ho_oh": ((1, 11), (2, 10), (4, 12), (6, 8)),
    "hg_vs_lugia": ((1, 11), (7, 8)),
    "dpp_eterna": ((8, 10, 11, 12, 13, 14, 15),),
    "dpp_lake": ((8, 9, 11, 12),),
    "dpp_vs_galactic": ((1, 2), (3, 4), (5, 6), (8, 12, 15), (10, 11)),
    "dpp_vs_cynthia": ((0, 8), (1, 6), (2, 11), (3, 12), (5, 13), (10, 14)),
    "dpp_vs_dialga_palkia": ((1, 3, 11), (2, 14), (8, 9), (12, 13), (15, 16), (4, 6)),
    "hg_route26": ((0, 11), (7, 8)),
    "hg_route42": ((0, 7), (1, 11)),
    "hg_burned_tower": ((5, 9),),
    "hg_bell_tower": ((0, 5), (2, 3), (4, 6), (9, 11)),
    "hg_dragons_den": ((0, 8), (1, 7), (3, 6), (9, 13)),
    "hg_ruins_of_alph": ((0, 11), (1, 12), (9, 10)),
    "hg_team_rocket_hq": ((3, 4),),
    "hg_poke_mart": ((9, 10),),
    "hg_gym": ((0, 7), (1, 11), (2, 12), (3, 4)),
    "hg_ss_aqua": ((0, 12), (4, 5), (9, 10)),
    "hg_hall_of_fame": ((4, 8),),
    "hg_surf": ((3, 9), (4, 10)),
    "hg_vs_wild": ((3, 10),),
    "hg_vs_trainer": ((4, 10),),
    "hg_vs_rival": ((8, 9),),
    "hg_vs_raikou": ((0, 12), (5, 9), (6, 7, 8)),
    "hg_vs_entei": ((3, 9), (7, 8), (10, 13), (11, 12)),
    "hg_vs_suicune": ((3, 9), (4, 11), (5, 10), (6, 7)),
    "hg_encounter_boy_1": ((1, 10),),
    "hg_encounter_boy_2": ((3, 8),),
    "dpp_sunyshore": ((1, 2), (8, 9)),
    "dpp_eterna_forest": ((2, 3), (7, 11), (8, 12)),
    "dpp_victory_road": ((0, 8), (1, 11)),
    "dpp_league_inside": ((0, 13), (1, 6), (4, 5), (10, 11)),
    "dpp_battle_hall": ((8, 9),),
    "dpp_route201": ((3, 4),),
    "dpp_vs_wild": ((2, 5), (4, 6), (7, 8), (10, 12)),
    "dpp_cycling": ((7, 8, 9),),
    "pl_vs_giratina": ((5, 6),),
    "pl_oreburgh_mine": ((1, 3),),
    "hg_clair": ((0, 9), (1, 10)),
    "hg_eusine": ((1, 4), (7, 8), (10, 12)),
    "hg_rival_exit": ((2, 10),),
}

# Source parts with exposed accents that the mixer's address tie-breaker
# would otherwise suppress throughout the cue. Keep them ahead of doubling
# and sustained backing chords, after the lead, bass and rhythm section.
ACCENTS = {
    "hg_ruins_of_alph": (6,),
    "hg_victory_wild": (7, 8),
    "dpp_eterna_forest": (9,),
    "dpp_victory_galactic": (6,),
    "dp_lake_caverns": (7,),
    "pl_vs_sinnoh_legendary": (4,),
    "pl_victory_cyrus": (6,),
}


def schedule_voices(notes, division, loop):
    """mid2agb sorts every VOICE before every note on the same GBA tick.

    Use one native kit for simultaneous split-kit hits. For a melodic
    clash, delay the softer attack by one tick into an empty slot, keeping
    the note-off and loop boundary fixed. Never silently change timbre.
    """
    batches = defaultdict(list)
    for note in notes:
        batches[note[0]*24 // division].append(note)
    for tick, batch in sorted(batches.items()):
        voices = {voice for _, voice, *_ in batch}
        if len(voices) == 1:
            yield from sorted(batch)
        elif voices == {RS, FRLG}:
            for start, _, pitch, velocity, stop in sorted(batch):
                yield start, MIXED, pitch, velocity, stop
        else:
            after = ((tick+1)*division + 23) // 24
            movable = [v for v in sorted(voices) if all(stop > after and not start < loop <= after
                       for start, voice, _, _, stop in batch if voice == v)]
            if len(voices) > 2 or not movable or tick+1 in batches:
                raise ValueError(f"unresolvable voice collision at GBA tick {tick}")
            later = min(movable, key=lambda v: max(n[3] for n in batch if n[1] == v))
            for start, voice, pitch, velocity, stop in sorted(batch, key=lambda n: (n[1] == later, n)):
                yield after if voice == later else start, voice, pitch, velocity, stop


def loop_controls(controls, channel, loop):
    """Restore the state that m4a would otherwise carry across GOTO.

    mid2agb sorts same-tick controls after the loop marker, before notes.
    Keep the source's boundary events in order. Expression has already
    been multiplied into CC7. The defaults match MPlayMain and mid2agb.
    """
    initial = {cc: bytes((176 + channel, cc, value)) for cc, value in
               ((7, 127), (10, 64), (1, 0), (20, 2), (21, 22), (22, 0), (26, 0))}
    initial["bend"] = bytes((224 + channel, 0, 64))
    changed = {7}  # mid2agb's implicit VOL is outside B1, even at tick zero.
    boundary = set()
    for tick, msg in controls:
        control = "bend" if msg[0] >> 4 == 14 else msg[1]
        if tick < loop:
            initial[control] = msg
        elif tick == loop:
            boundary.add(control)
        else:
            changed.add(control)
    return [(loop, msg) for control, msg in initial.items() if control in changed - boundary]


def score_part(family, group, loop, end, channel, division):
    """Translate before merging. A note-off belongs to its original key,
    even across a patch change. Collapse doubled unisons and retrigger
    repeated keys so a secondary note-off cannot cut off a later attack.
    """
    notes = []
    controls = []
    for source, part in group:
        program = next((m[1] for _, m in part if m[0] >> 4 == 12), 0)
        volume = expression = 127
        pending = defaultdict(list)
        before = len(notes)
        for tick, msg in part:
            kind = msg[0] >> 4
            key = msg[1]
            if kind == 12:
                program = key
            elif kind == 9 and msg[2]:
                voice, pitch = instrument(family, source, program, key)
                velocity = msg[2]
                if len(group) > 1:
                    # Shared lanes cannot carry two independent volume curves.
                    velocity = max(1, round(velocity * volume * expression / (127 * 127)))
                pending[key].append((tick, voice, pitch, velocity))
            elif kind in (8, 9):
                if pending[key]:
                    start, voice, pitch, velocity = pending[key].pop(0)
                    if start < min(end, tick):
                        notes.append((start, min(end, tick), voice, pitch, velocity))
            elif kind in (11, 14):
                if kind == 11 and key == 7:
                    volume = msg[2]
                if kind == 11 and key == 11:
                    expression = msg[2]
                if len(group) == 1 and tick < end:
                    if kind == 11 and key in (7, 11):
                        controls.append((tick, bytes([176 + channel, 7, round(volume * expression / 127)])))
                    elif kind == 14 or key in (1, 10, 20, 21, 22, 26):
                        controls.append((tick, bytes([kind * 16 + channel]) + msg[1:]))
        if any(pending.values()):
            raise ValueError("unclosed MIDI note")
        if before == len(notes):
            raise ValueError("empty source part within loop bounds")

    attacks = {}
    for start, stop, voice, pitch, velocity in notes:
        key = start, pitch
        if key in attacks:
            old_stop, old_voice, old_velocity = attacks[key]
            if old_velocity >= velocity:
                voice = old_voice
            stop, velocity = max(stop, old_stop), max(velocity, old_velocity)
        attacks[key] = stop, voice, velocity
    following = {}
    ordered = []
    for (start, pitch), (stop, voice, velocity) in sorted(attacks.items(), reverse=True):
        ordered.append((start, voice, pitch, velocity, min(stop, following.get(pitch, end))))
        following[pitch] = start
    return list(schedule_voices(ordered, division, loop)), controls + loop_controls(controls, channel, loop)


def sample_keys(tree):
    """Expand the pinned m4a split ranges (exclusive end) and native kit offsets."""
    sound = tree / "sound"
    groups = sound / "voicegroups"
    splits = {}
    for line in (sound / "keysplit_tables.inc").read_text().splitlines():
        fields = line.replace(",", "").split()
        if not fields or fields[0].startswith("@"):
            continue
        op, value, limit = fields
        if op == "keysplit":
            tones = (groups / "keysplits" / (value + ".inc")).read_text().splitlines()[1:]
            table = splits["keysplit_" + value] = {}
        elif op == "split":
            for key in range(start, int(limit)):
                table[key] = tones[int(value)]
        else:
            raise ValueError(line)
        start = int(limit)
    kits = {"voicegroup_horizon_drums": drumset(tree)}
    for kit in ("rs", "frlg"):
        kits[f"voicegroup_{kit}_drumset"] = (groups / "drumsets" / (kit + ".inc")).read_text()
    direct = set()
    for voice, slot in enumerate(voice_slots()):
        fields = slot.split()
        if fields[0] == "voice_keysplit":
            tones_by_key = splits[fields[2]]
        elif fields[0] == "voice_keysplit_all":
            tones_by_key = dict(enumerate(kits[fields[1]].splitlines()[1:], 36))
        else:
            tones_by_key = dict.fromkeys(range(128), slot)
        for key in range(128):
            tone = tones_by_key.get(key)
            # Reserve a voice conservatively outside a partial native table.
            if not tone or tone.split()[0] in ("voice_directsound", "voice_directsound_no_resample"):
                direct.add((voice, key))
    return direct


def thin_direct_samples(parts, division, direct):
    """Cut complete supporting notes at native ticks, preserving loop and gate timing."""
    batches = defaultdict(list)
    for channel, (notes, controls) in enumerate(parts):
        volumes = iter(sorted(((t, msg[2]) for t, msg in controls if msg[0] >> 4 == 11 and msg[1] == 7),
                              key=lambda row: row[0]))
        change = next(volumes, None)
        volume = 127
        for i, (start, voice, key, velocity, _) in enumerate(notes):
            while change and change[0] * 24 // division <= start * 24 // division:
                volume = change[1]
                change = next(volumes, None)
            if volume and velocity and (voice, key) in direct:
                batches[start * 24 // division].append((channel, i, voice, key, velocity))
    cuts = defaultdict(set)
    for hits in batches.values():
        if len(hits) <= DIRECT_LIMIT:
            continue
        pitches, degrees, channels = set(), set(), set()

        def priority(hit):
            channel, _, voice, key, velocity = hit
            core = channel == 0 or 32 <= voice <= 39 or voice >= MIXED
            # Keep a lead and a bass even in a dense chord on track zero.
            # Prefer primary harmony over octave doubling and quiet echoes.
            return (core and channel not in channels, voice >= MIXED and key in (36, 38, 40),
                    core, key not in pitches, key % 12 not in degrees,
                    velocity >= 32, channel not in channels, -channel, velocity)

        for _ in range(DIRECT_LIMIT):
            best = max(hits, key=priority)
            channel, _, _, key, _ = best
            pitches.add(key)
            degrees.add(key % 12)
            channels.add(channel)
            hits.remove(best)
        for channel, index, *_ in hits:
            cuts[channel].add(index)
    for channel, indices in cuts.items():
        notes = parts[channel][0]
        notes[:] = [note for i, note in enumerate(notes) if i not in indices]
    return sum(map(len, cuts.values()))


def encode_part(notes, controls, loop, channel):
    current, in_loop = None, False
    output = []
    for tick, voice, pitch, velocity, stop in notes:
        if voice != current or tick >= loop and not in_loop:
            output.append((tick, bytes([192 + channel, voice])))
        current, in_loop = voice, tick >= loop
        output.append((tick, bytes([144 + channel, pitch, velocity])))
        output.append((stop, bytes([128 + channel, pitch, 0])))
    return sorted(controls + output, key=lambda event: event[0])


def render_part(family, group, loop, end, channel, division=24):
    notes, controls = score_part(family, group, loop, end, channel, division)
    return encode_part(notes, controls, loop, channel)


def chunk(rows):
    data = bytearray()
    last = 0
    for tick, msg in rows:
        data.extend(vlq(tick - last))
        data.extend(msg)
        last = tick
    return b"MTrk" + struct.pack(">I", len(data)) + data


def arrange(stem, raw, direct):
    division, conductor, parts = parse(raw, nitro=stem in PLATINUM)
    markers = [(t, m[3:]) for t, m in conductor if m[1] == 6 and m[3:] in (b"[", b"]")]
    if [m for _, m in markers] != [b"[", b"]"]:
        raise ValueError(f"{stem}: missing loop")
    loop, end = [t for t, _ in markers]
    tempos = [(t, m) for t, m in conductor if m[:2] == b"\xff\x51"]
    if any(loop < t < end for t, _ in tempos) and not any(t == loop for t, _ in tempos):
        tempo = next((m for t, m in reversed(tempos) if t < loop), b"\xff\x51\x03\x06\x1a\x80")
        conductor = sorted([*conductor, (loop, tempo)], key=lambda row: row[0])
    groups = list(FOLDS.get(stem, ()))
    merged = [i for group in groups for i in group]
    groups.extend((i,) for i in range(len(parts)) if i not in merged)
    if sorted(i for group in groups for i in group) != list(range(len(parts))) or not 1 <= len(groups) <= 10:
        raise ValueError(f"{stem}: invalid fold")
    family = stem.split("_")[0]
    # The stock mixer breaks equal-priority ties by track address. Give
    # melody, bass and rhythm earlier slots than doubling and pad parts.
    def priority(group):
        voices = [BANKS[family][m[1]] for i in group for _, m in parts[i][1] if m[0] >> 4 == 12]
        rhythm = RS in voices or family == "dpp" and any(parts[i][0] == 9 for i in group)
        bass = any(32 <= p <= 39 for p in voices)
        accent = any(i in group for i in ACCENTS.get(stem, ()))
        return (0 if 0 in group else 1 if bass else 2 if rhythm else 3 if accent else 4), group[0]

    rows = [chunk(conductor)]
    groups.sort(key=priority)
    score = [score_part(family, [parts[i] for i in group], loop, end, channel, division)
             for channel, group in enumerate(groups)]
    thinned = thin_direct_samples(score, division, direct)
    for channel, (notes, controls) in enumerate(score):
        part = encode_part(notes, controls, loop, channel)
        rows.append(chunk(part + [(end, b"\xff\x2f\0")]))
    data = struct.pack(">4sIHHH", b"MThd", 6, 1, len(rows), division) + b"".join(rows)
    return data, dict(original=len(parts), tracks=len(groups), groups=groups, loop=[loop, end],
                      division=division, direct_notes_thinned=thinned)


FLAGS = "-E -R40 -G_horizon_gm -V090 -P0"


def install(tree):
    from .donor_parity_m5 import archive
    from .regional_services_m5 import replace

    direct = sample_keys(tree)
    report = {}
    midi = tree / "sound/songs/midi"
    sources = defaultdict(dict)
    for stem in STEMS:
        if stem in PLATINUM:
            sources["sinnoh"][stem] = f"res/sound/SEQ/{PLATINUM[stem]}.mid"
        else:
            donor = "sinnoh_gba" if stem.startswith("dpp_") else "johto_gba"
            sources[donor][stem] = f"sound/songs/midi/mus_{stem}.mid"
    for donor, paths in sources.items():
        with archive(donor, paths.values()) as (root, pin):
            for stem, path in paths.items():
                raw = (root / path).read_bytes()
                data, stats = arrange(stem, raw, direct)
                name = symbol(stem)
                (midi / f"{name}.mid").write_bytes(data)
                report[name] = dict(id=SONGS[name.upper()], donor=donor, commit=pin, path=path,
                                    source_sha256=sha256(raw).hexdigest(), sha256=sha256(data).hexdigest(),
                                    flags=FLAGS, **stats)
    with (midi / "midi.cfg").open("a") as out:
        out.write("\n" + "".join(f"{name.lower()}.mid: {FLAGS}\n" for name in SONGS))
    header = tree / "include/constants/songs.h"
    table = tree / "sound/song_table.inc"
    base = table.read_text().count("\tsong ")
    count = base + len(SONGS)
    if list(SONGS.values()) != list(range(base, count)):
        raise ValueError("Unexpected base song table length")
    definitions = "".join(f"#define {name} {number}\n" for name, number in SONGS.items())
    definitions += f"#define HORIZON_SONG_COUNT {count}\n"
    replace(header, "#define MUS_ROUTE118 ", "#ifdef HORIZON_M5_WORLD\n" + definitions +
            "#endif\n\n#define MUS_ROUTE118 ")
    top = tree / "data/sound_data.s"
    replace(top, '\t.include "sound/voice_groups.inc"',
            '#ifdef HORIZON_M5_WORLD\n\t.set HorizonM5Enabled, 1\n#endif\n\t.include "sound/voice_groups.inc"')
    with (tree / "sound/voice_groups.inc").open("a") as out:
        out.write("\n\t.ifdef HorizonM5Enabled\n" + drumset(tree) + voicegroup() + "\t.endif\n")
    anchor = "\t.align 2\ndummy_song_header:"
    entries = "".join(f"\tsong {name.lower()}, MUSIC_PLAYER_BGM, 0\n" for name in SONGS)
    replace(table, anchor, "\t.ifdef HorizonM5Enabled\n" + entries + "gHorizonSongTableEnd::\n"
            f"\t.if (. - gSongTable) != {count} * 8\n\t.error \"Horizon song table size\"\n\t.endif\n\t.endif\n" + anchor)
    return report

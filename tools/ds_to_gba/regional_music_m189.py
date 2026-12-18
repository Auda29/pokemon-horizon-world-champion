"""Stage the M5 regional scores from the two pinned GBA map donors."""

from collections import defaultdict
from hashlib import sha256
import struct


STEMS = """
hg_new_bark hg_cherrygrove hg_violet hg_azalea hg_goldenrod hg_ecruteak
hg_route29 hg_route30 hg_route34 hg_national_park hg_vs_gym_leader
hg_vs_rocket hg_vs_champion hg_vs_ho_oh hg_vs_lugia
dpp_twinleaf dpp_jubilife dpp_hearthome dpp_eterna dpp_snowpoint
dpp_route209 dp_route216_day dpp_lake dpp_mt_coronet dpp_vs_galactic
dpp_vs_cyrus dpp_vs_cynthia dpp_vs_dialga_palkia dp_spear_pillar
hg_vs_arceus dp_hall_of_origin
""".split()
ALIASES = {"vs_gym_leader": "vs_johto_gym", "vs_champion": "vs_lance_red", "route216_day": "route216"}


def symbol(stem):
    name = stem.split("_", 1)[1]
    return "mus_horizon_" + ALIASES.get(name, name)


SONGS = {symbol(stem).upper(): number for number, stem in enumerate(STEMS, 610)}


def vlq(value):
    out = [value & 127]
    while value > 127:
        value >>= 7
        out.append(128 | (value & 127))
    return bytes(reversed(out))


def events(chunk):
    """Expand running status and deltas in a Standard MIDI File track."""
    data = iter(chunk)

    def number():
        value = 0
        for byte in data:
            value = (value << 7) | (byte & 127)
            if byte < 128:
                return value
        raise ValueError("truncated MIDI integer")

    tick = 0
    status = None
    while True:
        tick += number()
        first = next(data)
        if first >= 128:
            status = first
            first = None
        if status == 255:
            kind = next(data)
            size = number()
            yield tick, bytes([255, kind]) + vlq(size) + bytes(next(data) for _ in range(size))
            if kind == 47:
                return
        elif status in (240, 247):
            for _ in range(number()):
                next(data)
        else:
            a = next(data) if first is None else first
            msg = bytes([status, a])
            if status >> 4 not in (12, 13):
                msg += bytes([next(data)])
            yield tick, msg


def parse(raw):
    fmt, count, division = struct.unpack_from(">HHH", raw, 8)
    if raw[:8] != b"MThd\0\0\0\6" or fmt > 1 or division & 0x8000:
        raise ValueError("unsupported MIDI header")
    offset = 14
    parts = []
    conductor = []
    for index in range(count):
        magic, size = struct.unpack_from(">4sI", raw, offset)
        if magic != b"MTrk":
            raise ValueError("bad track")
        offset += 8
        channels = defaultdict(list)
        for tick, msg in events(raw[offset:offset + size]):
            if msg[0] != 255:
                channels[msg[0] & 15].append((tick, msg))
            elif index == 0:
                conductor.append((tick, msg))
        offset += size
        for channel, part in sorted(channels.items()):
            if any(msg[0] >> 4 == 9 and msg[2] for _, msg in part):
                parts.append((channel, part))
    return division, conductor, parts


# Bank 229 (55..83 continue at the start of 230). Numbers on the right
# are GM slots, except for the reserved native percussion and effect slots.
RS, FRLG = 126, 127
HG = {
    0: 0, 1: 1, 2: 2, 3: 4, 4: 5, 5: 11, 6: 12, 7: 13, 8: 14, 9: 9, 10: 10,
    11: 16, 12: 17, 13: 21, 14: 24, 15: 25, 16: 30, 17: 29, 18: 27,
    19: 32, 20: 33, 21: 36, 22: 38, 23: 48, 24: 40, 25: 42, 26: 45, 27: 46,
    28: 47, 29: 56, 30: 57, 31: 60, 32: 60, 33: 68, 34: 71, 35: 73, 36: 70,
    37: 55, 39: RS, 40: 116, 42: 107, 47: 98, 48: 80, 52: 80, 55: 78,
    61: 55, 63: 47, 65: 39, 67: 106, 68: 115, 69: 117, 70: 118, 71: 112,
    72: 113, 75: 52, 76: 119, 80: 0, 81: 117, 82: 56, 83: 57,
}
# HnS bank 191. Substitute a soft sustained pad for Spear Pillar's wind.
DP = {
    0: 119, 2: 0, 3: 1, 5: 5, 6: RS, 11: 11, 14: 14, 15: 2, 17: 16, 18: 17,
    19: 19, 28: 89, 35: 35, 39: 39, 46: 46, 47: 47, 48: 48, 55: 55, 60: 60,
    64: 38, 65: 65, 71: 71, 77: 52,
}
# Morti's bank is GM except for channel ten. Never infer drums from piano 0.
DPP = {p: p for p in (0, 1, 2, 3, 4, 5, 9, 11, 12, 13, 14, 15, 18, 19, 22, 24,
                      29, 30, 32, 33, 34, 35, 37, 38, 39, 42, 44, 46, 47, 48, 50,
                      52, 55, 56, 57, 60, 62, 63, 64, 65, 68, 71, 73, 74, 80, 81,
                      114, 115, 119, 120)}
BANKS = {"hg": HG, "dp": DP, "dpp": DPP}


def voicegroup():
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
    sample(range(98, 104), "sc88pro_harp")
    sample((107,), "unknown_koto_low")
    sample((112,), "sc88pro_jingle_bell")
    sample((113,), "sc88pro_tr909_hand_clap")
    sample((115,), "ethnic_flavours_hyoushigi")
    sample((116,), "sc88pro_taiko")
    sample((117,), "sd90_ambient_tom")
    sample((118,), "ethnic_flavours_kotsuzumi")
    sample((119,), "sc88pro_orchestra_cymbal_crash", "8, 0, 255, 180")
    sample(range(121, 126), "sc88pro_tambourine")
    assign((RS,), "voice_keysplit_all voicegroup_rs_drumset")
    assign((FRLG,), "voice_keysplit_all voicegroup_frlg_drumset")
    return "voice_group horizon_gm\n\t" + "\n\t".join(slots) + "\nvoicegroup_horizon_gm_end::\n"


# Native kits begin at 36. Avoid RS square-wave placeholders and FRLG
# snare substitutions on the hats. Preserve pitched tom runs where possible.
DRUM_KEYS = {
    28: 36, 29: 39, 30: 38, 31: 60, 32: 36, 33: 36, 34: 38, 35: 36,
    44: 42, 51: 59, 58: 57, 60: 62, 65: 63, 66: 64, 67: 54, 69: 54,
    80: 80, 81: 80, 82: 54, 83: 54, 85: 61,
}


def instrument(family, channel, program, key):
    voice = BANKS[family][program]
    if family == "dpp" and channel == 9:
        voice = RS
    if voice == RS:
        if family == "hg" and key in (48, 50):
            key = 49
        elif family == "dp" and key in (29, 31, 32):
            key = {29: 36, 31: 39, 32: 40}[key]
        else:
            key = DRUM_KEYS.get(key, key)
        if key in (36, 38, 40, 42, 46, 55, 57):
            return RS, key
        if key not in (37, 39, 41, 43, 45, 47, 48, 49, 50, 52, 53, 54, 56, 59, 60, 61, 62, 63, 64, 80):
            raise ValueError(f"unmapped kit note {key}")
        return FRLG, key
    return voice, key


# Zero-based note-bearing parts in mid2agb order. Group echoes, sectional
# harmony and split percussion. Keep the principal line and bass independent.
FOLDS = {
    "hg_new_bark": ((0, 13), (1, 12), (3, 7), (2, 9)),
    "hg_violet": ((0, 13), (1, 2), (4, 7), (6, 12)),
    "hg_azalea": ((3, 10), (2, 11)),
    "hg_goldenrod": ((9, 10),),
    "hg_route30": ((0, 10), (1, 11), (6, 12), (2, 5)),
    "hg_national_park": ((6, 10), (7, 11)),
    "hg_vs_gym_leader": ((0, 12), (4, 5, 6), (9, 13)),
    "hg_vs_rocket": ((4, 11), (5, 12), (9, 10)),
    "hg_vs_champion": ((0, 1), (7, 12), (8, 11)),
    "hg_vs_ho_oh": ((4, 6), (5, 11), (8, 12), (9, 13)),
    "hg_vs_lugia": ((5, 10), (6, 11)),
    "dpp_eterna": ((8, 10, 11, 12, 13, 14, 15),),
    "dpp_lake": ((8, 9, 11, 12),),
    "dpp_vs_galactic": ((1, 2), (3, 4), (5, 6), (8, 12, 15), (10, 11)),
    "dpp_vs_cynthia": ((0, 2), (1, 3), (4, 15), (5, 10), (11, 12, 14)),
    "dpp_vs_dialga_palkia": ((1, 3, 11), (2, 14), (8, 9), (12, 13), (15, 16), (4, 6)),
}


def render_part(family, group, loop, end, channel):
    """Translate before merging. A note-off belongs to its original key,
    even across a patch change. Collapse doubled unisons and retrigger
    repeated keys so a secondary note-off cannot cut off a later attack.
    """
    notes = []
    controls = []
    for source, part in group:
        program = next(m[1] for _, m in part if m[0] >> 4 == 12)
        volume = expression = 127
        pending = defaultdict(list)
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
                    controls.append((tick, bytes([kind * 16 + channel]) + msg[1:]))
        if any(pending.values()):
            raise ValueError("unclosed MIDI note")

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
    current, in_loop = None, False
    output = []
    for tick, voice, pitch, velocity, stop in sorted(ordered):
        if voice != current or tick >= loop and not in_loop:
            output.append((tick, bytes([192 + channel, voice])))
        current, in_loop = voice, tick >= loop
        output.append((tick, bytes([144 + channel, pitch, velocity])))
        output.append((stop, bytes([128 + channel, pitch, 0])))
    return sorted(controls + output, key=lambda event: event[0])


def chunk(rows):
    data = bytearray()
    last = 0
    for tick, msg in rows:
        data.extend(vlq(tick - last))
        data.extend(msg)
        last = tick
    return b"MTrk" + struct.pack(">I", len(data)) + data


def arrange(stem, raw):
    division, conductor, parts = parse(raw)
    markers = [(t, m[3:]) for t, m in conductor if m[1] == 6 and m[3:] in (b"[", b"]")]
    if [m for _, m in markers] != [b"[", b"]"]:
        raise ValueError(f"{stem}: missing loop")
    loop, end = [t for t, _ in markers]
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
        rhythm = RS in voices or family == "dpp" and parts[group[0]][0] == 9
        bass = any(32 <= p <= 39 for p in voices)
        return (0 if 0 in group else 1 if bass else 2 if rhythm else 3), group[0]

    rows = [chunk(conductor)]
    for channel, group in enumerate(sorted(groups, key=priority)):
        part = render_part(family, [parts[i] for i in group], loop, end, channel)
        rows.append(chunk(part + [(end, b"\xff\x2f\0")]))
    data = struct.pack(">4sIHHH", b"MThd", 6, 1, len(rows), division) + b"".join(rows)
    return data, dict(original=len(parts), tracks=len(groups), loop=[loop, end], division=division)


FLAGS = "-E -R40 -G_horizon_gm -V090 -P0"


def install(tree):
    from .donor_parity_m5 import archive
    from .regional_services_m5 import replace

    report = {}
    midi = tree / "sound/songs/midi"
    for donor in ("johto_gba", "sinnoh_gba"):
        paths = {stem: f"sound/songs/midi/mus_{stem}.mid" for stem in STEMS
                 if stem.startswith("dpp_") == (donor == "sinnoh_gba")}
        with archive(donor, paths.values()) as (root, pin):
            for stem, path in paths.items():
                raw = (root / path).read_bytes()
                data, stats = arrange(stem, raw)
                name = symbol(stem)
                (midi / f"{name}.mid").write_bytes(data)
                report[name] = dict(id=SONGS[name.upper()], donor=donor, commit=pin, path=path,
                                    source_sha256=sha256(raw).hexdigest(), sha256=sha256(data).hexdigest(),
                                    flags=FLAGS, **stats)
    with (midi / "midi.cfg").open("a") as out:
        out.write("\n" + "".join(f"{name.lower()}.mid: {FLAGS}\n" for name in SONGS))
    header = tree / "include/constants/songs.h"
    definitions = "".join(f"#define {name} {number}\n" for name, number in SONGS.items())
    replace(header, "#define MUS_ROUTE118 ", "#ifdef HORIZON_M5_WORLD\n" + definitions +
            "#endif\n\n#define MUS_ROUTE118 ")
    top = tree / "data/sound_data.s"
    replace(top, '\t.include "sound/voice_groups.inc"',
            '#ifdef HORIZON_M5_WORLD\n\t.set HorizonM5Enabled, 1\n#endif\n\t.include "sound/voice_groups.inc"')
    with (tree / "sound/voice_groups.inc").open("a") as out:
        out.write("\n\t.ifdef HorizonM5Enabled\n" + voicegroup() + "\t.endif\n")
    table = tree / "sound/song_table.inc"
    anchor = "\t.align 2\ndummy_song_header:"
    if table.read_text().count("\tsong ") != 610:
        raise ValueError("Unexpected base song table length")
    entries = "".join(f"\tsong {name.lower()}, MUSIC_PLAYER_BGM, 0\n" for name in SONGS)
    replace(table, anchor, "\t.ifdef HorizonM5Enabled\n" + entries + "\t.endif\n" + anchor)
    return report

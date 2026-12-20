"""Expand the pinned Platinum nitrosfx MIDI dialect into timed SMF events.

A track's main stream ends at a JUMP. Subroutines live *after* the MIDI
end-of-track and return via the one-byte FD marker. A DS note carries its
own gate length, which can extend beyond RETURN or overlap the next CALL.
"""

from collections import defaultdict


END = b"\xff\x2f\0"
RETURN = b"\xff\x06\x01\xfd"


def instruction(msg):
    return msg[3:] if msg[:2] == b"\xff\x01" else b""


def note_lengths(track):
    """Match gates in source order before duplicating any phrases."""
    active = defaultdict(list)
    lengths = {}
    skip = 0
    for i, (tick, msg) in enumerate(track):
        kind = msg[0] >> 4
        if instruction(msg).startswith(b"NoteSkip"):
            skip = msg[-1]
        elif kind == 9:
            active[msg[1]].append(i)
        elif kind == 8:
            if skip >= len(active[msg[1]]):
                raise ValueError("unmatched Nitro note-off")
            start = active[msg[1]].pop(skip)
            skip = 0
            lengths[start] = tick - track[start][0]
    if any(active.values()):
        raise ValueError("unclosed Nitro note")
    return lengths


def expand(track):
    """Run one intro and one cycle. Reject unbounded or ambiguous programs."""
    labels = {}
    lengths = note_lengths(track)
    for i, (_, msg) in enumerate(track):
        op = instruction(msg)
        if op.startswith(b"LABEL"):
            if op[5:] in labels:
                raise ValueError("duplicate Nitro label")
            labels[op[5:]] = i

    rows = []
    visited = {}
    stack = []
    pc = 0
    clock = track[0][0]
    # Bound expansion even for malformed repeated calls.
    for _ in range(100_000):
        if pc >= len(track):
            break
        tick, msg = track[pc]
        op = instruction(msg)
        kind = msg[0] >> 4
        if op.startswith(b"LABEL"):
            if not stack:
                visited[op[5:]] = clock
        elif op.startswith(b"CALL"):
            if op[4:] not in labels or len(stack) >= 3:
                raise ValueError("missing or recursive Nitro CALL")
            stack.append(pc)
            pc = labels[op[4:]]
        elif msg == RETURN:
            if not stack:
                raise ValueError("unmatched Nitro return")
            pc = stack.pop()
        elif op.startswith(b"JUMP"):
            start = visited.get(op[4:])
            if stack or start is None or start >= clock:
                raise ValueError("invalid Nitro loop target")
            return (start, clock), sorted(rows, key=lambda row: row[0])
        elif msg == END:
            break
        elif kind == 9:
            rows.append((clock, msg))
            rows.append((clock + lengths[pc], bytes([msg[0] - 16, msg[1], 0])))
        elif kind == 14:
            # nitrosfx writes a signed eight-bit bend in the MSB field.
            bend = (msg[2] + 128) % 256
            rows.append((clock, bytes([msg[0], (bend & 1)*64, bend >> 1])))
        elif kind == 12 or msg[:2] == b"\xff\x51":
            rows.append((clock, msg))
        elif kind == 11:
            # Whitelist corresponding m4a controllers. Some other DS CCs
            # have very different meanings (e.g. mid2agb memory operations).
            if msg[1] in (1, 7, 10, 11, 20, 21, 22, 26):
                rows.append((clock, msg))
            elif msg[1] not in (14, 23, 127):
                raise ValueError(f"unknown Nitro controller {msg[1]}")
        elif kind != 8 and op != b"WAIT" and not op.startswith(b"NoteSkip"):
            raise ValueError(f"unknown Nitro event {msg!r}")
        pc += 1
        if pc < len(track):
            clock += track[pc][0] - track[pc-1][0]
    raise ValueError("missing Nitro loop or excessive expansion")


def score(tracks):
    parts = []
    tempos = {}
    cycles = set()
    for track in tracks:
        cycle, rows = expand(track)
        cycles.add(cycle)
        # Only the last tempo at a tick takes effect. SEQ_BLD_DENDO
        # immediately replaces a 512 BPM setup value with 104 BPM. The
        # superseded value would overflow m4a's one-byte half-tempo.
        tempos.update((t, m) for t, m in rows if m[0] == 255)
        notes = [(t, m) for t, m in rows if m[0] != 255]
        if any(m[0] >> 4 == 9 for _, m in notes):
            channels = {m[0] & 15 for _, m in notes}
            if len(channels) != 1 or any(max(m[1:]) > 127 for _, m in notes):
                raise ValueError("invalid Platinum channel data")
            parts.append((channels.pop(), notes))
    if len(cycles) != 1 or not tempos:
        raise ValueError(f"unsynchronized Nitro tracks or missing tempo: {cycles}")
    for msg in tempos.values():
        micros = int.from_bytes(msg[3:], "big")
        if not micros or not 2 <= round(60_000_000 / micros) <= 511:
            raise ValueError("Nitro tempo outside m4a range")
    start, end = cycles.pop()
    conductor = sorted([*tempos.items(), (start, b"\xff\x06\x01["), (end, b"\xff\x06\x01]"), (end, END)],
                       key=lambda row: row[0])
    return conductor, parts

"""Mainland lobby floor plans assembled from intact Emerald interior metatiles."""

from .kanto_geometry import Footprint, validate_footprints
from .native_assembly import NativeLayout

# The role belongs to the art. Each complete counter, seat and desk includes
# its floor-facing lower course, independent of the movement bits we write.
CONTEST_FLOOR = {0x221, 0x25F, 0x260, 0x267, 0x2C6, 0x2D1, 0x2D7}
LAB_FLOOR = {0x252, 0x255, 0x27A, 0x298, 0x299}
CONTEST_MATS = {0x204, 0x205}
LAB_MATS = {0x206, 0x207}

# Each pair of mats is an exit. Order within the plans preserves the original
# city and pier warp indices even if a destination supplies several arrivals.
STATION = """
2ca 2ca 2ca 2ca 2ca 2ca 2ca 23a 23b 2ca 2ca 2ca 2ca 2ca 2ca
262 262 2c9 262 2cc 262 262 242 243 262 262 2cc 2c9 262 254
220 221 221 221 2d0 2d1 29e 2d7 2d7 2ae 2d1 2e0 221 221 222
228 260 260 260 2d8 2d9 2a6 2df 2df 2b6 2d9 2e8 260 260 22a
238 260 260 260 2c6 25f 25f 25f 25f 25f 25f 267 260 260 239
240 260 2dd 2dd 260 260 260 260 260 260 260 2dd 2dd 260 241
228 260 260 260 260 260 260 260 260 260 260 260 260 260 22a
238 260 2dd 2dd 260 260 260 260 260 260 260 2dd 2dd 260 239
240 260 260 260 260 260 260 260 260 260 260 260 260 260 241
228 261 261 261 261 261 261 204 205 261 261 261 261 261 22a
"""

HARBOR = """
25f 25f 25f 25f 25f 25f 25f 25f 25f 25f 25f 25f 25f 25f 25f
26b 267 22c 22d 267 267 267 267 267 267 267 22c 22d 267 26b
26b 27a 234 235 27a 27a 27a 27a 27a 27a 27a 234 235 27a 26b
26b 252 252 252 252 252 252 252 252 252 252 252 252 252 26b
26b 252 252 252 252 245 245 245 245 245 245 252 252 252 26b
26b 252 252 252 252 28a 28b 28a 28b 28a 28b 252 252 252 26b
26b 252 252 256 252 252 252 252 252 252 252 252 252 252 26b
26b 252 252 256 252 252 252 252 252 252 252 257 252 252 26b
26b 252 252 252 252 252 252 252 252 252 252 252 252 252 26b
26b 25a 25a 206 207 25a 25a 25a 25a 25a 206 207 25a 25a 26b
"""

RADIO = """
25f 25f 25f 25f 25f 25f 25f 25f 25f 25f 25f 25f 25f 25f 25f
26b 267 22c 22d 267 267 288 289 267 267 267 22c 22d 267 26b
26b 27a 234 235 27a 27a 290 291 27a 27a 27a 234 235 27a 26b
26b 252 252 252 252 252 298 299 252 252 252 252 252 252 26b
26b 252 260 261 252 252 252 252 252 252 252 260 261 252 26b
26b 252 253 254 252 252 245 245 252 252 252 253 254 252 26b
26b 252 28a 28b 252 252 28a 28b 252 252 252 28a 28b 252 26b
26b 252 252 252 252 252 252 252 252 252 252 252 252 252 26b
26b 252 252 252 252 252 252 252 252 252 252 252 252 252 26b
26b 25a 25a 25a 25a 25a 25a 206 207 25a 25a 25a 25a 25a 26b
"""

LOBBIES = {
    0: ('LAYOUT_LILYCOVE_CITY_CONTEST_LOBBY', STATION, CONTEST_FLOOR, CONTEST_MATS),
    2: ('LAYOUT_ROUTE119_WEATHER_INSTITUTE_1F', HARBOR, LAB_FLOOR, LAB_MATS),
    3: ('LAYOUT_ROUTE119_WEATHER_INSTITUTE_1F', RADIO, LAB_FLOOR, LAB_MATS),
}


def lobby(tree, index):
    template, plan, floors, mats = LOBBIES[index]
    layout = NativeLayout.read(tree, template)
    rows = [tuple(int(cell, 16) for cell in line.split()) for line in plan.strip().splitlines()]
    width, height = len(rows[0]), len(rows)
    if any(len(row) != width for row in rows):
        raise ValueError(f'Ragged Kanto lobby plan: {index}')
    blocks, footprints, doors = [], [], []
    for y, row in enumerate(rows):
        for x, cell in enumerate(row):
            art = layout.metatile(cell)
            if cell in mats:
                if art.behavior != 0x65 or y != height - 1:
                    raise ValueError(f'Invalid Kanto lobby exit mat: {index} {(x, y)}')
                role = 'door'
                doors.append((x, y))
            elif cell in floors:
                if art.behavior or x in (0, width - 1) or y in (0, height - 1):
                    raise ValueError(f'Exposed Kanto lobby floor: {index} {(x, y)}')
                role = 'gangway'
            else:
                role = 'wall' if x in (0, width - 1) or y in (0, height - 1) else 'prop'
            blocks.append((0x3000 if role in ('door', 'gangway') else 0x3400) | cell)
            footprints.append(Footprint(role, ((x, y),), template, (cell,), 3))
    validate_footprints(width, height, blocks, footprints)
    # Building/Contest and Building/Lab both use 0x201 for the interior void.
    return template, width, height, blocks, (0x3601,) * 4, doors

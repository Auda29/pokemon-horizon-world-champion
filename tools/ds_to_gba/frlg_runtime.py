"""M4-only compiler probe for FRLG behavior/encounter and animation translation.

This module does not install map headers. The tagged encounter attributes require
an engine consumer before the resulting banks can be activated. In particular,
matching a behavior's name does not prove matching field-engine semantics.
"""
from dataclasses import dataclass
from math import lcm
from pathlib import Path
import re

from .frlg_adapter import pack_pair
from .native_assembly import AnimationRange, GENERAL_ANIMATION_RANGES
from .tilesets import read_native_sheet, TileRef

# All differences in the two pinned vocabularies are explicit. Unrecognized
# values are errors, never MB_NORMAL fallbacks. Encounter type is carried apart
# from behavior, so a ledge/arrow/sign does not lose its land encounter bit.
RENAMED = {
    # Cave floor: no outdoor sand footprints; encounter eligibility is tagged separately.
    'MB_SAND_CAVE': 'MB_CAVE',
    'MB_RUNNING_DISALLOWED': 'MB_NO_RUNNING',
    'MB_UNDERWATER_BLOCKED_ABOVE': 'MB_NO_SURFACING',
    'MB_CAVE_DOOR': 'MB_NON_ANIMATED_DOOR',
    'MB_REGULAR_WARP': 'MB_AQUA_HIDEOUT_WARP',
    'MB_FALL_WARP': 'MB_MT_PYRE_HOLE',
    'MB_WARP_DOOR': 'MB_ANIMATED_DOOR',
    'MB_LAVARIDGE_1F_WARP': 'MB_LAVARIDGE_GYM_1F_WARP',
    'MB_POKEMART_SHELF': 'MB_SHOP_SHELF',
    'MB_TRASH_BIN': 'MB_TRASH_CAN',
}
# These need dedicated adapters, rather than plausible but lossy substitutions.
# Sand Cave is sand without outdoor footprint effects. Retain the source name
# in the audit and refuse activation until these engine differences are handled.
ENGINE_ADAPTERS = frozenset({'MB_UNUSED_01', 'MB_UNUSED_WATER', 'MB_UNION_ROOM_WARP'})


def emerald_behaviors(text):
    """Read only a plain enum; changed expressions/aliases must be reviewed."""
    text = re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)
    match = re.search(r'enum\s*\{([^}]+)\}', text)
    if not match:
        raise ValueError('Missing Emerald behavior enum')
    result = {}
    for value, token in enumerate(match[1].split(',')):
        token = token.strip()
        if not token:
            continue
        if not re.fullmatch(r'MB_\w+|NUM_METATILE_BEHAVIORS', token):
            raise ValueError(f'Unsupported Emerald behavior declaration: {token}')
        if token in result:
            raise ValueError(f'Duplicate Emerald behavior {token}')
        result[token] = value
    if result.get('MB_NORMAL') != 0 or result.get('NUM_METATILE_BEHAVIORS', 256) > 255:
        raise ValueError('Emerald behavior enum exceeds 8-bit attributes')
    return result


class BehaviorTranslator:
    def __init__(self, donor_header, engine_header):
        declarations = re.findall(
            r'^#define\s+(MB_\w+)\s+(0x[0-9A-Fa-f]+|\d+)\s*$', donor_header, re.M)
        self.source = {int(value, 0): name for name, value in declarations}
        if len(self.source) != len(declarations) or len({n for n, _ in declarations}) != len(declarations):
            raise ValueError('Duplicate FireRed behavior declaration')
        if not self.source or self.source.get(0) != 'MB_NORMAL':
            raise ValueError('Missing FireRed behavior definitions')
        self.target = emerald_behaviors(engine_header)

    def name(self, value):
        if value not in self.source:
            raise ValueError(f'Unknown FireRed behavior {value:#x}')
        return self.source[value]

    def __call__(self, value):
        name = self.name(value)
        if name in ENGINE_ADAPTERS:
            raise ValueError(f'{name}: requires a Kanto engine adapter')
        target = RENAMED.get(name, name)
        if target not in self.target:
            raise ValueError(f'{name}: no Emerald behavior {target}')
        return self.target[target]


@dataclass(frozen=True)
class Animation:
    name: str
    folder: str
    first_tile: int
    tile_count: int
    period: int
    phase: int
    frame_order: tuple[int, ...]
    secondary: bool = False

    def frames(self, donor):
        frames = tuple(read_native_sheet((donor / 'data/tilesets' / self.folder /
                                         f'{i}.png').read_bytes()) for i in self.frame_order)
        if any(len(frame) != self.tile_count for frame in frames):
            raise ValueError(f'{self.name}: animation frame size changed')
        return frames

    def frame_at(self, timer):
        if timer % self.period != self.phase:
            return None
        return (timer // self.period) % len(self.frame_order)


GENERAL = (
    Animation('KantoWater', 'primary/general/anim/water_current_landwatersedge',
              416, 48, 16, 1, tuple(range(8))),
    Animation('KantoSandEdge', 'primary/general/anim/sandwatersedge',
              464, 18, 8, 0, tuple(range(8))),
    Animation('KantoFlower', 'primary/general/anim/flower',
              508, 4, 16, 2, tuple(range(5))),
)
SECONDARY = {
    'gTileset_CeladonCity': (Animation('KantoCeladonFountain', 'secondary/celadon_city/anim/fountain',
                                    744, 8, 12, 0, tuple(range(5)), True),),
    'gTileset_SilphCo': (Animation('KantoSilphFountain', 'secondary/silph_co/anim/fountain',
                                976, 8, 10, 0, tuple(range(4)), True),),
    'gTileset_VermilionGym': (Animation('KantoGymDoor', 'secondary/vermilion_gym/anim/motorizeddoor',
                                     880, 7, 2, 0, (0, 1), True),),
    'gTileset_CeladonGym': (Animation('KantoGymFlower', 'secondary/celadon_gym/anim/flowers',
                                   739, 4, 16, 0, (0, 1, 2, 1), True),),
}


def animation_plan(primary, secondary):
    return (GENERAL if primary == 'gTileset_General' else ()) + SECONDARY.get(secondary, ())


def reserved_ranges(animations):
    """Union FR uploads with all 60 Emerald reservations, without double claims.

    A FireRed callback cannot be attached to an Emerald pack's 60 slots. These
    banks reserve the union (84 primary slots), and install their own callback.
    There is no overwrite of static pixels and no assumption of frame likeness.
    """
    slots = set()
    if any(not a.secondary for a in animations):
        slots.update(n for r in GENERAL_ANIMATION_RANGES
                     for n in range(r.first_tile, r.first_tile + r.tile_count))
    uploads = set()
    for a in animations:
        start, end = a.first_tile, a.first_tile + a.tile_count
        if (a.tile_count < 1 or a.period < 1 or not 0 <= a.phase < a.period
                or not a.frame_order or any(i < 0 for i in a.frame_order)
                or start < (512 if a.secondary else 1) or end > (1024 if a.secondary else 512)):
            raise ValueError(f'{a.name}: invalid animation upload')
        covered = set(range(start, end))
        if covered & uploads:
            raise ValueError(f'{a.name}: overlapping animation uploads')
        uploads |= covered
        slots |= covered
    ranges = []
    for slot in sorted(slots):
        if ranges and slot == ranges[-1].first_tile + ranges[-1].tile_count and slot != 512:
            r = ranges[-1]
            ranges[-1] = AnimationRange(r.name, r.first_tile, r.tile_count + 1)
        else:
            ranges.append(AnimationRange(f'Kanto animation reserve {slot}', slot, 1))
    return tuple(ranges)


def pack_animated_pair(layout, numbers, animations, translator):
    numbers = tuple(numbers)
    if not layout.frlg or not numbers or any(
            layout.metatile(n).encounter_type not in (0, 1, 2) for n in numbers):
        raise ValueError('Kanto pack requires explicit source encounter metadata')
    bindings = {n: n for a in animations for n in range(a.first_tile, a.first_tile + a.tile_count)}
    return pack_pair(layout, numbers, behavior=translator, animated_tiles=bindings,
                     animation_ranges=reserved_ranges(animations),
                     initial_animation_tiles={n: layout.tile(TileRef(n, 0))[1] for n in bindings})


def write_animation_callback(tree, donor, animations, symbol, *, secondary=False):
    """Emit source frame bytes and an Emerald-native callback in staging only."""
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', symbol):
        raise ValueError('Invalid animation callback symbol')
    if not animations or any(a.secondary != secondary for a in animations):
        raise ValueError('Animation callback must own exactly one nonempty bank')
    reserved_ranges(animations)
    folder = Path('data/tilesets/kanto_animations') / symbol
    (tree / folder).mkdir(parents=True, exist_ok=True)
    declarations, uploads = [], []
    for a in animations:
        data = b''.join(bytes(tile[i] | tile[i + 1] << 4 for i in range(0, 64, 2))
                        for frame in a.frames(donor) for tile in frame)
        file = folder / (a.name + '.4bpp')
        (tree / file).write_bytes(data)
        words = a.tile_count * 16
        declarations.append(f'static const u16 s{symbol}_{a.name}[] = INCBIN_U16("{file.as_posix()}");')
        uploads.append(f'''    if (timer % {a.period} == {a.phase})
        AppendTilesetAnimToBuffer(&s{symbol}_{a.name}[((timer / {a.period}) % {len(a.frame_order)}) * {words}],
            (u16 *)(BG_VRAM + TILE_OFFSET_4BPP({a.first_tile})), {a.tile_count * 32});''')
    cycle = lcm(*(a.period * len(a.frame_order) for a in animations))
    if cycle > 65535:
        raise ValueError('Animation cycle exceeds engine counter')
    bank = 'Secondary' if secondary else 'Primary'
    code = '\n'.join(declarations) + f'''
static void Anim_{symbol}(u16 timer)
{{
{chr(10).join(uploads)}
}}
void {symbol}(void)
{{
    s{bank}TilesetAnimCounter = 0;
    s{bank}TilesetAnimCounterMax = {cycle};
    s{bank}TilesetAnimCallback = Anim_{symbol};
}}
'''
    with (tree / 'src/tileset_anims.c').open('a') as stream:
        stream.write('\n' + code)
    with (tree / 'include/tileset_anims.h').open('a') as stream:
        stream.write(f'\nvoid {symbol}(void);\n')
    return dict(callback=symbol, cycle=cycle, upload_tiles=sum(a.tile_count for a in animations),
                reserved_tiles=sum(r.tile_count for r in reserved_ranges(animations)))

"""Join native-art footprints against FINAL packed collision/elevation (M4 Kanto).

The caller declares roles at stamp time. Checking the donor collision before
path repair is insufficient: this validator must run after every geometry edit.
"""
from dataclasses import dataclass
import ast

SOLID_ROLES = frozenset({'wall', 'roof', 'pedestal', 'glass', 'prop', 'ship_hull'})
PASSABLE_ROLES = frozenset({'door', 'gangway', 'walk_behind', 'overhang'})


@dataclass(frozen=True)
class Footprint:
    role: str
    cells: tuple[tuple[int, int], ...]
    donor_layout: str
    donor_cells: tuple[int, ...]
    elevation: int | None = None


def validate_footprints(width, height, blocks, footprints):
    """Require explicit provenance and matching final movement/elevation per cell.

    Overhangs and walk-behind art need their own passable role and elevation;
    they are never blanket exceptions for a building's occupied footprint.
    """
    if width < 1 or height < 1 or len(blocks) != width * height:
        raise ValueError('Invalid final packed map dimensions')
    seen = {}
    count = 0
    for stamp in footprints:
        if stamp.role not in SOLID_ROLES | PASSABLE_ROLES:
            raise ValueError(f'Unknown footprint role {stamp.role}')
        if not stamp.donor_layout.startswith('LAYOUT_') or not stamp.cells:
            raise ValueError(f'{stamp.role}: missing native donor provenance')
        if len(stamp.cells) != len(stamp.donor_cells) or any(
                not 0 <= n <= 1023 for n in stamp.donor_cells):
            raise ValueError(f'{stamp.role}: incomplete cell provenance')
        if stamp.role in ('overhang', 'walk_behind') and stamp.elevation is None:
            raise ValueError(f'{stamp.role}: explicit standing elevation required')
        if stamp.elevation is not None and not 0 <= stamp.elevation <= 15:
            raise ValueError(f'{stamp.role}: invalid elevation')
        for point in stamp.cells:
            x, y = point
            if not 0 <= x < width or not 0 <= y < height:
                raise ValueError(f'{stamp.role}: footprint outside final map at {point}')
            if point in seen and seen[point] != stamp.role:
                raise ValueError(f'Conflicting footprint roles at {point}')
            seen[point] = stamp.role
            block = blocks[y * width + x]
            if not 0 <= block <= 0xFFFF:
                raise ValueError('Invalid packed map block')
            collision = (block >> 10) & 3
            if stamp.role in SOLID_ROLES and collision == 0:
                raise ValueError(f'Walkable {stamp.role} at {point}')
            if stamp.role in PASSABLE_ROLES and collision != 0:
                raise ValueError(f'Blocked {stamp.role} at {point}')
            if stamp.elevation is not None and block >> 12 != stamp.elevation:
                raise ValueError(f'{stamp.role}: wrong final elevation at {point}')
            count += 1
    return count


def reject_procedural_placeholders(source):
    """Fail closed on Canvas placeholder primitives in Kanto generation code.

    Ban primitive attributes, including aliases such as ``draw = canvas.rect``;
    native bitmap/assembly copying does not need a rectangle/oval rasterizer.
    """
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute) and node.attr in {'rect', 'oval'}:
            raise ValueError(f'Procedural placeholder primitive {node.attr} at line {node.lineno}')

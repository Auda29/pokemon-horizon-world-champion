"""Read land-cell material inventories and field-prop transforms for M4."""

from dataclasses import dataclass
from functools import lru_cache
import re
from struct import unpack_from

from .formats import narc_members

FIELD_MODELS = 'files/fielddata/build_model/bm_field.narc'
MATERIALS = {
    'street': ('ko_road', 'ko_line'),
    'curb': ('ko_foot', 'ko_land'),
    'stone': ('en_road', 'roadkk', 'road01', 'slope'),
    'sand': ('beach',),
    'cliff': ('cliff', 'allpeak', 'wall01', 'rock01'),
    'garden': ('d22_fence', 'd22_benchi', 'flower'),
    'quay': ('as_hato', 'as_fe',),
    'water': ('sea_', 'pond_', 'river'),
}
FX_TILE = 16 * 4096


@dataclass(frozen=True)
class Prop:
    model: str
    point: tuple[int, int]
    translation: tuple[int, int, int]
    rotation: tuple[int, int, int]
    scale: tuple[int, int, int]


class ExteriorLand:
    def __init__(self, donor):
        self.land = narc_members((donor / 'files/a/0/6/5').read_bytes())
        self.models = narc_members((donor / FIELD_MODELS).read_bytes())

    @lru_cache(maxsize=None)
    def model_name(self, index):
        model = self.models[index]
        # Nitro model dictionary stores the model's sixteen-byte identifier.
        start = model.index(b'MDL0') + 8
        entry = start + unpack_from('<H', model, start + 6)[0]
        name = entry + unpack_from('<H', model, entry + 2)[0]
        return model[name:name + 16].split(b'\0', 1)[0].decode('ascii')

    def apply(self, m):
        materials, props = {}, []
        ox, oy = m['origin']
        for x, y, index in m['cells']:
            data = self.land[index]
            terrain, records, mesh, _, extension = unpack_from('<5I', data)
            start = 20 + (extension >> 16) + terrain
            if records % 48:
                raise ValueError(f'Invalid land prop section in cell {index}')
            mesh_data = data[start + records:start + records + mesh]
            names = {name.decode() for name in re.findall(rb'[a-zA-Z0-9_]{4,16}(?=\x00)', mesh_data)}
            materials[x, y] = frozenset(group for group, prefixes in MATERIALS.items()
                                        if any(name.startswith(prefixes) for name in names))
            for offset in range(start, start + records, 48):
                model, tx, ty, tz, rx, ry, rz, sx, sy, sz = unpack_from('<I9i', data, offset)
                props.append(Prop(self.model_name(model), (x * 32 + 16 + tx // FX_TILE - ox,
                                                          y * 32 + 16 + tz // FX_TILE - oy),
                                  (tx, ty, tz), (rx, ry, rz), (sx, sy, sz)))
        m.update(land_materials=materials, land_props=props)


def cell_materials(m, x, y):
    ox, oy = m['origin']
    return m['land_materials'].get(((x + ox) // 32, (y + oy) // 32), frozenset())

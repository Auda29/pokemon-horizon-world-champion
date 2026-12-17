"""M4.2d native outdoor assemblies. Geometry remains owned by M4.2c.

Coordinates below are fixed-size contiguous selections from shipped donor layouts.
The approved native ship is the FRLG SS Anne object graphic (its exterior map
contains only the quay). The Radio Tower adds a hand-pixeled rooftop aerial.
"""

from dataclasses import replace
from collections import Counter
from functools import cache
from pathlib import Path
try:
    from PIL import Image
except ModuleNotFoundError:
    Image = None
from .native_assembly import (
    NativeBank,
    NativeLayout,
    DonorCell,
    compile_assembly,
    GENERAL_ANIMATION_RANGES,
    replace_metatile_id,
)
from .tilesets import Metatile, TileRef, BLANK_TILE
from .johto import BEHAVIORS, map_id
from .johto_art import write_bank, warm
from .johto_m4_exterior import classify, COLORS

SLICE_MAPS = {'GoldenrodCity', 'OlivineCity', 'OlivineLighthouse_Exterior', 'OlivineHarbor'}
ANIMATED = {
    i: i for r in GENERAL_ANIMATION_RANGES for i in range(r.first_tile, r.first_tile + r.tile_count)
}

# Original antenna hardware, centered over the Radio Tower's intact crown.
# Dots expose the native sidewalk underneath the mast and its three elements.
RADIO_AERIAL = (
    "...............r................",
    "..............rhr...............",
    "..............sss...............",
    "...........hhhhhsshh............",
    "...........sssssssss............",
    "..............hss...............",
    "..............hss...............",
    "..............hss...............",
    "..............hss...............",
    "......hhhhhhhhhhsshhhhhhhh......",
    "......ssssssssssssssssssss......",
    "..............hss...............",
    "..............hss...............",
    "..............hss...............",
    "..............hss...............",
    "..............hss...............",
    "..hhhhhhhhhhhhhhsshhhhhhhhhhhh..",
    "..ssssssssssssssssssssssssssss..",
    ".............hssss..............",
    ".............hs.ss..............",
    ".............hssss..............",
    ".............hh.ss..............",
    ".............hssss..............",
    ".............hs.ss..............",
    ".............hssss..............",
    "............hh...ss.............",
    "............hssssss.............",
    "...........hh.....ss............",
    "..........hssssssssss...........",
    "..........hhhssssshss...........",
    ".........hssssssssssss..........",
    ".........sssssssssssss..........",
)
RADIO_CROWN = {
    (123,205,213): (98,57,49), (172,230,255): (156,90,74),
    (222,246,255): (205,139,106), (205,164,255): (131,98,98),
    (164,131,205): (90,65,74),
}
BEACON_CROWN = {
    (123,205,213): (197,123,49), (172,230,255): (255,205,106),
    (222,246,255): (255,246,172),
}


class Slice:
    def __init__(self, tree, m):
        self.tree, self.m = tree, m
        self.layouts = {}
        self.art = {}
        self.roles = {}
        self.assemblies = []
        self.general = self.layout('RUSTBORO_CITY')

    def layout(self, name):
        if name not in self.layouts:
            self.layouts[name] = NativeLayout.read(self.tree, 'LAYOUT_' + name)
        return self.layouts[name]

    def donor(self, name, n, secondary=True):
        layout = self.layout(name)
        return DonorCell(
            layout,
            n,
            secondary,
            animated_tiles=(
                {r.tile: r.tile for r in layout.metatile(n).tiles if r.tile in ANIMATED}
                if not layout.frlg
                else {}
            ),
        )

    def stamp(self, name, box, dest, role='native_building', ground=None, columns=None, rows=None):
        """Copy a complete source rectangle once, without resizing or door surgery."""
        layout = self.layout(name)
        sx, sy, width, height = box
        dx, dy = dest
        columns = tuple(range(width)) if columns is None else columns
        rows = tuple(range(height)) if rows is None else rows
        width, height = len(columns), len(rows)
        if not (0 <= dx and 0 <= dy and dx + width <= self.m['width']
                and dy + height <= self.m['height']):
            raise ValueError(f'{name} {box}: assembly would be clipped at {dest}')
        source_preview = Image.new('RGB', (box[2]*16,box[3]*16))
        for yy in range(box[3]):
            for xx in range(box[2]):
                source_preview.paste(render_cell(layout,layout.block_at(sx+xx,sy+yy)&1023),(xx*16,yy*16))
        preview = Image.new('RGB', (width * 16, height * 16))
        for y in range(height):
            for x in range(width):
                number = layout.block_at(sx + columns[x], sy + rows[y]) & 1023
                if role.startswith(('facade:', 'neighbor')) and not self.solid(dx+x, dy+y) and (dx+x,dy+y) not in {(w['x'],w['y']) for w in self.m['warps']}:
                    raise ValueError(f'{self.m["name"]}: {role} covers walkable {(dx+x,dy+y)}')
                cell = self.donor(name, number)
                if ground is not None:
                    cell = background(cell, ground)
                preview.paste(render_cell(cell.layout,cell.metatile_id),(x*16,y*16))
                if self.roles.get((dx+x,dy+y),'').startswith(('facade:', 'neighbor')):
                    raise ValueError(f'Overlapping native assemblies at {(dx+x,dy+y)}')
                self.art[dx + x, dy + y] = cell
                self.roles[dx + x, dy + y] = role
        # Source previews are emitted before the map is compiled; the manifest
        # makes every rectangle and its native dimensions independently reviewable.
        folder = self.tree / 'm4-native-donors'
        folder.mkdir(exist_ok=True)
        filename = self.m['name'] + '_' + name + '_' + '_'.join(map(str, box)) + '_' + str(width) + 'x' + str(height) + '.png'
        source_filename = self.m['name'] + '_' + name + '_' + '_'.join(map(str, box)) + '_source.png'
        source_preview.save(folder / source_filename)
        preview.save(folder / filename)
        self.assemblies.append(dict(layout=name, source=list(box), destination=list(dest),
                                    preview=filename, source_preview=source_filename, role=role, columns=list(columns), rows=list(rows)))

    def buildings(self):
        m = self.m
        city = m['name']
        ground = normalize_primary(self.donor('RUSTBORO_CITY', 0x2BB if city == 'GoldenrodCity' else 1, False), shared_prefix(self.tree)[2])
        if city == 'GoldenrodCity':
            # Repeated native bays may be omitted, but never stretched. Roof caps,
            # outer walls, the Ball/sign and the complete entrance stay contiguous.
            self.stamp('RUSTBORO_CITY', (15, 35, 4, 4), (63, 44), 'facade:clinic', ground)
            self.stamp('CELADON_CITY', (9, 5, 9, 10), (75, 43), 'facade:store', ground,
                       columns=(0, 1, 2, 4, 6, 7, 8), rows=(0, 2, 3, 4, 8, 9))
            self.stamp('SAFFRON_CITY', (29, 16, 9, 15), (52, 22), 'facade:radio', ground,
                       columns=(0, 3, 4, 5, 8), rows=(0, 1, 4, 5, 11, 12, 13, 14))
            self.tint_landmark('facade:radio', lambda p,c: RADIO_CROWN.get(c,c) if p[1] < 25 else c)
            self.radio_aerial(ground)
            self.stamp('RUSTBORO_CITY', (31, 15, 5, 5), (58, 24), 'facade:station', ground)
            self.stamp('ROUTE104', (3, 15, 6, 4), (82, 9), 'facade:flowers', ground,
                       columns=(0, 2, 3, 5))
            self.stamp('CELADON_CITY', (31, 17, 7, 5), (60, 36), 'facade:game', ground)
            self.stamp('RUSTBORO_CITY', (24, 15, 6, 5), (75, 9), 'facade:arena', ground)
            self.neighborhood(ground)
            for prop in m['land_props']:
                if prop.model == 'ko_light':
                    x, y = prop.point
                    if all(self.solid(x, yy) for yy in (y-1, y)) and all(
                            not self.roles[x, yy].startswith(('facade:', 'neighbor')) for yy in (y-1, y)):
                        self.stamp('RUSTBORO_CITY', (19, 15, 1, 2), (x, y-1), 'streetlight', ground)
            # Genuine animated General flowers on sidewalk, without authored pots.
            self.art[85, 13] = background(self.donor('RUSTBORO_CITY', 4, False), ground)
            self.roles[85, 13] = 'flowers'
        elif city in ('OlivineCity', 'OlivineLighthouse_Exterior'):
            x, y = (43, 29) if city == 'OlivineCity' else (6, 2)
            self.stamp('SAFFRON_CITY', (29, 16, 9, 15), (x, y), 'facade:beacon', ground,
                       columns=(0, 3, 4, 5, 8),
                       rows=(0, 1, 2, 4, 5, 9, 11, 12, 13, 14) if city == 'OlivineCity'
                       else (0, 1, 2, 3, 4, 5, 9, 11, 12, 13, 14))
            # A warm lantern above the cool masonry shaft; keep the native roof,
            # outer seams and entrance in both Olivine views.
            import colorsys
            def coastal(p,c):
                if p[1] < y + (4 if city == 'OlivineCity' else 5) and c in BEACON_CROWN:
                    return BEACON_CROWN[c]
                h,l,s = colorsys.rgb_to_hls(*(v/255 for v in c))
                return tuple(round(v*255) for v in colorsys.hls_to_rgb(.56,l,s*.7)) if .68<h<.97 else c
            self.tint_landmark('facade:beacon', coastal)
            if city == 'OlivineCity':
                self.stamp('SLATEPORT_CITY', (24, 32, 8, 7), (21, 48), 'facade:station',
                           self.donor('SSANNE_EXTERIOR', 0x2FF, False),
                           columns=(0,1,2,6,7), rows=(0,1,4,6))
                # All remaining doors get a whole native building, not isolated wall cells.
                for door in m['warps'] + m['closed_doors']:
                    dx, dy = door['x'], door['y']
                    if (dx, dy) in ((45, 39), (23, 52)):
                        continue
                    if (dx,dy) == (16,33):
                        self.stamp('RUSTBORO_CITY',(15,35,4,4),(15,29),'facade:clinic',ground)
                    elif (dx,dy) == (29,33):
                        self.stamp('RUSTBORO_CITY',(15,42,4,4),(28,29),'facade:store',ground)
                    else:
                        self.house_at(dx, dy, ground)
        elif city == 'OlivineHarbor':
            for dx, dy in ((11, 13), (16, 15)):
                self.stamp('RUSTBORO_CITY', (31, 15, 5, 5), (dx-2, dy-4), 'facade:station',
                           self.donor('SSANNE_EXTERIOR', 0x2FF, False), rows=(0,1,3,4))

    def tint_landmark(self, role, transform):
        for point, current in self.roles.items():
            if current == role:
                request = self.art[point]
                layout = request.layout
                def bank(source):
                    palettes = {p: (colors[0], *(transform(point,c) for c in colors[1:]))
                                for p,colors in source.palettes.items()}
                    return replace(source,palettes=palettes)
                self.art[point] = replace(request,layout=replace(
                    layout,primary=bank(layout.primary),secondary=bank(layout.secondary)))

    def radio_aerial(self, ground):
        origin = 53, 20
        path = Path('horizon-radio-aerial')
        colors = ((0,0,0), (65,74,106), (238,238,246), (238,148,115)) + ((0,0,0),)*12
        raster = Image.new('P',(48,32))
        for y,row in enumerate(RADIO_AERIAL):
            raster.paste(Image.frombytes('P',(32,1),bytes('.shr'.index(p) for p in row)),(8,y))
        floor = ground.layout.metatile(ground.metatile_id)
        for y in range(2):
            for x in range(3):
                upper = raster.crop((16*x,16*y,16*x+16,16*y+16))
                if not upper.getbbox():
                    continue
                point = origin[0]+x, origin[1]+y
                if not self.solid(*point) or self.roles[point].startswith(('facade:', 'neighbor')):
                    raise ValueError(f'Radio aerial overlaps existing art or walkable ground at {point}')
                tiles = []
                palettes = {0: colors}
                refs = []
                for ref in floor.tiles[:4]:
                    _,bits,palette = ground.layout.tile(ref)
                    palettes[len(palettes)] = palette
                    refs.append(replace(ref,tile=len(tiles),palette=len(palettes)-1))
                    tiles.append(bits)
                for xx,yy in ((0,0),(8,0),(0,8),(8,8)):
                    refs.append(TileRef(len(tiles),0))
                    tiles.append(upper.crop((xx,yy,xx+8,yy+8)).tobytes())
                bank = NativeBank(path,tuple(tiles),palettes,(replace(floor,tiles=tuple(refs)),))
                self.art[point] = DonorCell(NativeLayout(1,1,(0,),bank,bank,False),0,True)
                self.roles[point] = 'facade:radio_aerial'

    def solid(self, x, y):
        return (0 <= x < self.m['width'] and 0 <= y < self.m['height']
                and not (self.m['name'] == 'GoldenrodCity' and (y < 7 or y >= self.m['height']-7)
                         or self.m['name'] == 'OlivineCity' and y < 7)
                and bool(self.m['blocks'][y*self.m['width']+x] & 0xC00))

    def house_at(self, x, y, ground):
        if all(self.solid(xx, yy) for yy in range(y-4, y) for xx in range(x-1, x+3)):
            self.stamp('SAFFRON_CITY', (18, 35, 4, 4), (x-1, y-4), 'neighbor:house', ground)

    def neighborhood(self, ground):
        """Honor every HG city-house prop, then fill its solid urban blocks."""
        m = self.m
        for door in m['closed_doors']:
            if door['dest_map'] not in ('MAP_GOLDENROD_GAME_CORNER',):
                self.house_at(door['x'], door['y'], ground)
        for prop in m['land_props']:
            if prop.model != 'ko_h03x' or prop.point[0] < 80:
                continue
            x, y = prop.point
            for dx,dy in ((x-2,y-5),(x-2,y-4)):
                points = [(xx,yy) for yy in range(dy,dy+6) for xx in range(dx,dx+5)]
                if all(self.solid(*p) and not self.roles[p].startswith(('facade:', 'neighbor')) for p in points):
                    self.stamp('SAFFRON_CITY',(19,25,5,6),(dx,dy),'neighbor:apartment',ground)
                    break
        # HG house props include closed, non-warp blocks. Keep those doors solid.
        for prop in m['land_props']:
            if prop.model not in ('ko_h03x', 'ko_h01', 'ko_seimei', 'ko_wifi'):
                continue
            x, y = prop.point
            for dx, dy in ((x-2,y-3),(x-2,y-2),(x-1,y-3)):
                points = [(xx, yy) for yy in range(dy,dy+4) for xx in range(dx,dx+4)]
                if all(self.solid(*p) and not self.roles[p].startswith(('facade:', 'neighbor')) for p in points):
                    self.stamp('SAFFRON_CITY',(18,35,4,4),(dx,dy),'neighbor:house',ground)
                    break
        # Broad DS scenery blocks need more than a single foreground prop. Tile
        # them with complete native buildings, leaving a one-tile firebreak.
        for y in range(7, 60):
            for x in range(51, 92):
                points = [(xx, yy) for yy in range(y,y+4) for xx in range(x,x+4)]
                if all(self.solid(*p) and self.roles[p] in ('wall','terrace','garden','sand','stone') for p in points):
                    self.stamp('SAFFRON_CITY',(18,35,4,4),(x,y),'neighbor:block',ground)

        # Narrow closed DS scenery lots use the same native house's outside
        # corners and one repeated middle bay. Keep shared seam margins empty.
        for y in range(7, 53):
            for x in range(51, 93):
                points = [(xx,yy) for yy in range(y,y+4) for xx in range(x,x+3)]
                if all(self.solid(*p) and self.roles[p] in ('wall','terrace','garden','sand','stone') for p in points):
                    self.stamp('SAFFRON_CITY',(18,35,4,4),(x,y),'neighbor:narrow',ground,
                               columns=(0,1,3))

    def build(self):
        m = self.m
        w = m['width']
        terrain = {(i % w, i // w): b & 1023 for i, b in enumerate(m['blocks'])}
        materials = classify(m, terrain)
        m['land_models'] = dict(Counter(p.model for p in m['land_props']))
        for p, t in terrain.items():
            role, detail = materials.get(p, ('wall' if t == 7 else 'sand', 0))
            name, n, secondary = 'RUSTBORO_CITY', 1, False
            if t in (3, 4):
                n, role = 0x170, 'sea'
            elif m['name'] == 'GoldenrodCity':
                n = 0x5E if role in ('road', 'asphalt') else 0x2BB
                if role == 'curb':
                    # Native Rustboro paving/road transitions, with the source
                    # metatile's own beveled edge, rather than drawn geometry.
                    name = 'SAFFRON_CITY'
                    n = {1:0x2F1,2:0x2E8,4:0x2E1,8:0x2EA,3:0x2F0,6:0x2E0,12:0x2E2,9:0x2F2}.get(detail,0x2E9)
            elif m['name'] == 'OlivineHarbor' or m['name'] == 'OlivineCity' and p[1] >= 41:
                name, n, role = 'SLATEPORT_CITY', 0x202, 'quay'
            elif role in ('stone','quay','pier') or t in (8,9):
                name, n, role = 'SLATEPORT_CITY', 0x203, 'stone'
            elif t == 7:
                n = 1  # Grass plateau, never cave walls on an outdoor promenade.
            elif t in (2,5,6):
                n = {2:0x15,5:0x121,6:0xA7}[t]
            if t not in (3,4) and (m['name'] == 'GoldenrodCity' or role == 'quay'):
                x, y = p
                wet = lambda dx,dy: terrain.get((x+dx,y+dy)) in (3,4)
                if any(wet(dx,dy) for dx,dy in ((0,-1),(1,0),(0,1),(-1,0))):
                    name, secondary, role = 'SLATEPORT_CITY', False, 'quay_edge'
                    n = (0x2FE if wet(-1,0) else 0x2FF if wet(1,0) else 0x25D) if wet(0,1) else (0x245 if wet(0,-1) else 0x234 if wet(-1,0) else 0x23C)
            self.art[p] = self.donor(name, n, secondary)
            if role == 'curb':
                request = self.art[p]
                layout = request.layout
                # Native Saffron's nine-piece paving edge has grass at index 15.
                # Substitute the city's sidewalk color, retaining every curb pixel.
                def sidewalk(bank):
                    return replace(bank,palettes={i:tuple((216,200,160) if c==(115,205,164) else c for c in pal)
                                                  for i,pal in bank.palettes.items()})
                self.art[p] = replace(request,layout=replace(layout,primary=sidewalk(layout.primary),secondary=sidewalk(layout.secondary)))
            self.roles[p] = role
        self.buildings()
        if m['name'] == 'OlivineHarbor':
            self.ship()
        m['native_assembly'] = {
            'donors': sorted(self.layouts),
            'assemblies': self.assemblies,
            'animation_callback': 'InitTilesetAnim_General',
            'reserved_animation_slots': sorted(ANIMATED),
        }
        requests = []
        for i, b in enumerate(m['blocks']):
            p = i % w, i // w
            cell = self.art[p]
            requests.append(replace(cell, behavior=BEHAVIORS[b & 1023]))
        compiled, seams = compile_unique(
            requests, tree=self.tree, civic=m['name'] == 'GoldenrodCity'
        )
        m['seam_metatiles'] = seams
        m['visual_blocks'] = [
            replace_metatile_id(b, c) for b, c in zip(m['blocks'], compiled.cell_ids)
        ]
        m['art_roles'] = [self.roles[i % w, i // w] for i in range(len(requests))]
        m['visual_border'] = 0x3400 | compiled.cell_ids[0]
        kind = 'M4Native' + m['name']
        m['visual_tilesets'] = [kind, kind]
        m['visual_style'] = 'Exterior' if m['name'] != 'OlivineHarbor' else 'Harbor'
        return compiled

    def ship(self):
        m = self.m
        w = m['width']
        solid = [
            (i % w, i // w) for i, b in enumerate(m['blocks']) if b & 1023 in (3, 4) and b & 0xC00
        ]
        left = min(x for x, y in solid)
        # FRLG renders SS Anne as a large object, not map metatiles. Import that
        # exact native graphic as metatiles so its whole hull obeys map collision.
        image = Image.open(self.tree / 'graphics/object_events/pics/misc/ss_anne.png')
        out = image.resize((160, 96), Image.Resampling.NEAREST)
        raw = out.tobytes()
        pal = out.getpalette()
        colors = tuple(tuple(pal[i : i + 3]) for i in range(0, 48, 3))
        colors = tuple((40, 104, 176) if i == 4 else c for i, c in enumerate(colors))
        tiles = []
        cells = []
        water = self.general.metatile(0x170)
        for dy in range(6):
            for dx in range(10):
                refs = []
                for yy, xx in ((0, 0), (0, 8), (8, 0), (8, 8)):
                    pixels = b''.join(
                        raw[
                            (dy * 16 + yy + j) * 160
                            + dx * 16
                            + xx : (dy * 16 + yy + j) * 160
                            + dx * 16
                            + xx
                            + 8
                        ]
                        for j in range(8)
                    )
                    tiles.append(pixels)
                    refs.append(TileRef(512 + len(tiles) - 1, 6))
                cells.append(Metatile(water.tiles[:4] + tuple(refs), layer_type=1))
        bank = NativeBank(Path('native-ss-anne-object'), tuple(tiles), {6: colors}, tuple(cells))
        layout = NativeLayout(10, 6, tuple(range(60)), self.general.primary, bank, False)
        top = min(y for x, y in solid)
        for dy in range(6):
            for dx in range(10):
                p = left + dx, top + dy
                if p not in self.art:
                    continue
                self.art[p] = DonorCell(
                    layout,
                    512 + dy * 10 + dx,
                    True,
                    animated_tiles=ANIMATED,
                    preserve_palette_indices=True,
                )
                self.roles[p] = 'ship' if p in solid else 'ship_upper'
        # Native metal gangway physically joins the existing unobstructed ferry apron.
        self.stamp('SSANNE_EXTERIOR', (55, 2, 3, 1), (left - 1, 22), 'quay')


def clean_cell(layout, number, ground_layout, ground_number):
    """Replace only donor ground pixels; roofs, signs and both layers survive."""
    cell = layout.metatile(number)
    floor = ground_layout.metatile(ground_number)
    refs, tiles, palettes = [], [], {}
    for i, ref in enumerate(cell.tiles):
        source, pixels, colors = layout.tile(ref)
        # The source General grass palettes are unambiguously separate from
        # architecture: Emerald 2, FRLG 0. Never recolor a green urban roof.
        is_ground = i < 4 and (
            '/primary/' in str(source) and ref.palette in ((0,10) if layout.frlg else (2,))
            or not layout.frlg and '/secondary/rustboro/' in str(source)
            and ref.palette == 8 and ref.tile in (736,737,738)
        )
        if is_ground:
            _, pixels, colors = ground_layout.tile(floor.tiles[i])
            ref = floor.tiles[i]
        pid = next((p for p,c in palettes.items() if c == colors), len(palettes))
        palettes[pid] = colors
        tiles.append(pixels)
        refs.append(replace(ref,tile=len(tiles)-1,palette=pid))
    bank = NativeBank(Path('native-background-replacement'), tuple(tiles), palettes,
                      (replace(cell,tiles=tuple(refs)),))
    return NativeLayout(1,1,(0,),bank,bank,False)


def background(request, ground):
    # Preserve the live General flower indices; replace only its grass bottom.
    if request.metatile_id == 4 and request.animated_tiles:
        flower = request.layout.metatile(4)
        floor = ground.layout.metatile(ground.metatile_id)
        pixels, palettes, refs = [], {}, []
        for i, ref in enumerate(floor.tiles[:4]):
            _, tile, colors = ground.layout.tile(ref)
            palettes[6+i] = colors
            pixels.append(tile)
            refs.append(replace(ref,tile=512+i,palette=6+i))
        layout = replace(request.layout, primary=replace(request.layout.primary,
            metatiles=tuple(replace(c,tiles=tuple(refs)+flower.tiles[4:]) if i==4 else c
                            for i,c in enumerate(request.layout.primary.metatiles))),
            secondary=NativeBank(Path('native-flower-paving'),tuple(pixels),palettes,()))
        return replace(request, layout=layout, secondary=True, preserve_palette_indices=True)
    return replace(request, layout=clean_cell(request.layout, request.metatile_id,
                   ground.layout, ground.metatile_id), metatile_id=0, animated_tiles={})


def render_cell(layout, n):
    im = Image.new('RGB', (16, 16), (0, 0, 0))
    for i, r in enumerate(layout.metatile(n).tiles):
        _, pixels, colors = layout.tile(r)
        for y in range(8):
            for x in range(8):
                z = pixels[(7 - y if r.vflip else y) * 8 + (7 - x if r.hflip else x)]
                if z:
                    im.putpixel((i % 2 * 8 + x, i % 4 // 2 * 8 + y), colors[z])
    return im


def render_native_slice(tree, m, budgets):
    compiler = Slice(tree, m)
    try:
        compiled = compiler.build()
    except ValueError as error:
        raise ValueError(f"{m['name']}: {error}") from error
    kind = m['visual_tilesets'][0]
    for role, encoded in (('primary', compiled.primary), ('secondary', compiled.secondary)):
        name, budget = write_bank(
            tree, role, kind, encoded, 'InitTilesetAnim_General' if role == 'primary' else 'NULL'
        )
        budgets[name] = budget
    return sorted({v & 1023 for b, v in zip(m['blocks'], m['visual_blocks']) if not b & 0xC00})


def harmonize(requests, *, civic=False, primary_pool=(), pinned_palettes=()):
    """Share seven native material palettes across civic donor families.

    Choose whole palettes by coverage; only remap color indices, retaining both
    native layers and every flip. Animated primary tiles retain original indices.
    """
    usage = Counter()
    for request in requests:
        if request.secondary:
            for ref in request.layout.metatile(request.metatile_id).tiles:
                _, pixels, colors = request.layout.tile(ref)
                if any(pixels):
                    usage[colors] += 1
    pinned = list(
        dict.fromkeys(
            r.layout.tile(ref)[2]
            for r in requests
            if r.secondary and r.animated_tiles and r.preserve_palette_indices
            for ref in r.layout.metatile(r.metatile_id).tiles
            if ref.tile >= 512
        )
    )
    palettes = list(dict.fromkeys([*pinned_palettes, *pinned, *[p for p, n in usage.most_common()]]))[:7]

    @cache
    def mapping(colors, pixels):
        if colors in primary_pool:
            return pixels, colors
        def fit(palette):
            indices = tuple(
                min(
                    range(1, 16),
                    key=lambda j: sum((colors[i][k] - palette[j][k]) ** 2 for k in range(3)),
                )
                for i in range(16)
            )
            error = sum(
                sum((colors[i][k] - palette[indices[i]][k]) ** 2 for k in range(3))
                for i in pixels
                if i
            )
            return error, indices, palette

        _, indices, palette = min(map(fit, palettes))
        return bytes(indices[i] if i else 0 for i in pixels), palette

    result = []
    for request in requests:
        if not request.secondary or request.animated_tiles and request.preserve_palette_indices:
            result.append(request)
            continue
        refs = []
        tiles = []
        colors = {}
        for ref in request.layout.metatile(request.metatile_id).tiles:
            _, pixels, palette = request.layout.tile(ref)
            pixels, palette = mapping(palette, pixels)
            if palette not in colors.values():
                colors[len(colors)] = palette
            pid = next(i for i, c in colors.items() if c == palette)
            tiles.append(pixels)
            refs.append(replace(ref, tile=len(tiles) - 1, palette=pid))
        cell = replace(request.layout.metatile(request.metatile_id), tiles=tuple(refs))
        bank = NativeBank(Path('harmonized-native'), tuple(tiles), colors, (cell,))
        result.append(
            replace(
                request,
                layout=NativeLayout(1, 1, (0,), bank, bank, False),
                metatile_id=0,
                animated_tiles={},
                preserve_palette_indices=True,
            )
        )
    return result


def repack_outdoors(tree, pair, maps, budgets):
    """Reserve General's DMA destinations in the remaining M4 outdoor bank too."""
    primary = NativeBank(
        Path('m4-outdoor-primary'),
        tuple(pair.primary.tiles),
        dict(enumerate(pair.primary.palettes)),
        tuple(pair.primary.cells),
    )
    secondary = NativeBank(
        Path('m4-outdoor-secondary'),
        tuple(pair.secondary.tiles),
        dict(enumerate(pair.secondary.palettes, 6)),
        tuple(pair.secondary.cells),
    )
    layout = NativeLayout(1, 1, (0,), primary, secondary, False)
    general = NativeLayout.read(tree, 'LAYOUT_RUSTBORO_CITY')
    requests = []
    locations = []
    for m in maps:
        if m['name'] in SLICE_MAPS or m.get('visual_style') != 'Exterior':
            continue
        terrain = {(i % m['width'], i // m['width']): b & 1023 for i, b in enumerate(m['blocks'])}
        for i, block in enumerate(m['visual_blocks']):
            old = block & 1023
            semantic = m['blocks'][i] & 1023
            role = m['art_roles'][i]
            if semantic in (3, 4) and role not in ('whirlpool', 'waterfall', 'fountain'):
                request = DonorCell(
                    general,
                    water_metatile(terrain, i % m['width'], i // m['width']),
                    False,
                    BEHAVIORS[semantic],
                    ANIMATED,
                    True,
                )
                m['art_roles'][i] = 'animated_water'
            elif any(
                layout.tile(ref)[1] in general.primary.pixels[508:512] and any(layout.tile(ref)[1])
                for ref in layout.metatile(old).tiles
            ):
                request = DonorCell(general, 4, False, BEHAVIORS[semantic], ANIMATED, True)
                m['art_roles'][i] = 'animated_flowers'
            else:
                request = DonorCell(layout, old, old >= 512, preserve_palette_indices=True)
            requests.append(request)
            locations.append((m, i))
        requests.append(
            DonorCell(layout, m['visual_border'] & 1023, False, preserve_palette_indices=True)
        )
        locations.append((m, None))
    compiled, seams = compile_unique(requests, tree=tree, harmonized=False)
    for m, _ in locations:
        m['seam_metatiles'] = seams
    for (m, i), cell in zip(locations, compiled.cell_ids):
        if i is None:
            m['visual_border'] = replace_metatile_id(m['visual_border'], cell)
        else:
            m['visual_blocks'][i] = replace_metatile_id(m['visual_blocks'][i], cell)
    for role, encoded in (('primary', compiled.primary), ('secondary', compiled.secondary)):
        name, budget = write_bank(
            tree,
            role,
            'M4Exterior',
            encoded,
            'InitTilesetAnim_General' if role == 'primary' else 'NULL',
        )
        budgets[name] = budget


def compile_unique(requests, *, tree, civic=False, harmonized=True, animation_ranges=GENERAL_ANIMATION_RANGES):
    unique = []
    indices = []
    seen = {}
    for request in requests:
        key = (
            id(request.layout),
            request.metatile_id,
            request.secondary,
            request.behavior,
            tuple(request.animated_tiles.items()),
            request.preserve_palette_indices,
        )
        if key not in seen:
            seen[key] = len(unique)
            unique.append(request)
        indices.append(seen[key])
    prefix, canonical, pool = shared_prefix(tree)
    unique = [warm_animation(r) for r in unique]
    if harmonized:
        unique = harmonize(unique, civic=civic, primary_pool=pool)
    requests = [normalize_primary(r, pool) for r in (*prefix, *unique)]
    compiled = compile_assembly(
        requests, animation_ranges=animation_ranges, prefix_count=len(prefix)
    )
    seams = {semantic: compiled.cell_ids[index] for semantic, index in canonical.items()}
    seams['_prefix_limit'] = max(compiled.cell_ids[:len(prefix)]) + 1
    return (
        replace(compiled, cell_ids=tuple(compiled.cell_ids[len(prefix) + i] for i in indices)),
        seams,
    )


def water_metatile(terrain, x, y):
    """Native animated water/shore courses; the map's collision stays authoritative."""
    if terrain.get((x, y - 1), 4) not in (3, 4):
        return 0x12C
    if terrain.get((x - 1, y), 4) not in (3, 4):
        return 0x11D
    if terrain.get((x + 1, y), 4) not in (3, 4):
        return 0x11B
    if terrain.get((x, y + 1), 4) not in (3, 4):
        return 0x196
    return 0x170


@cache
def shared_prefix(tree):
    """Identical palette, pixel and metatile prefix in every outdoor pair.

    GBA connections draw neighboring blocks with the current tilesets. Only this
    prefix is used in the seven-cell connection margins between different pairs.
    """
    layout = NativeLayout.read(tree, 'LAYOUT_RUSTBORO_CITY')
    pool = tuple(
        tuple(warm(c, 'outdoor') if i else c for i, c in enumerate(layout.primary.palettes[p]))
        for p in (1, 2, 3, 4, 5)
    ) + (tuple(COLORS),)
    # Allocate complete fixed palettes before any map-specific material.
    bank = NativeBank(
        Path('shared-primary-palettes'),
        (BLANK_TILE, bytes([1]) * 64),
        dict(enumerate(pool)),
        tuple(Metatile((TileRef(1, p),) + (TileRef(0, 0),) * 7, layer_type=1) for p in range(6)),
    )
    seeds = NativeLayout(1, 6, tuple(range(6)), bank, bank, False)
    prefix = [DonorCell(seeds, i, False, preserve_palette_indices=True) for i in range(6)]
    canonical = {}
    for semantic in range(len(BEHAVIORS)):
        native = {
            0: 0x2BB,
            1: 0xD,
            2: 0x15,
            3: 0x170,
            4: 0x170,
            5: 0x121,
            6: 0xA7,
            7: 0x79,
            8: 0x2BB,
            9: 0x2BB,
            10: 0x79,
            11: 0x79,
            12: 0x79,
            13: 0x2BB,
        }[semantic]
        canonical[semantic] = len(prefix)
        prefix.append(
            warm_animation(
                DonorCell(
                    layout,
                    native,
                    False,
                    BEHAVIORS[semantic],
                    {r.tile: r.tile for r in layout.metatile(native).tiles if r.tile in ANIMATED},
                    True,
                )
            )
        )
    prefix.append(
        warm_animation(
            DonorCell(layout, 4, False, animated_tiles=ANIMATED, preserve_palette_indices=True)
        )
    )
    # A connection renders neighboring cells through the CURRENT primary bank.
    # Give every outdoor terrain course a stable metatile ID for each collision
    # behavior. Forest and shore silhouettes can then continue across regional
    # boundaries without flattening a seven-tile margin into generic rock.
    native_courses = (1, 4, 0xD, 0x15, 0x121, 0xA7, 0x6B, 0x6D, 0x6C,
        0x68, 0x6A, 0x7B, 0x7A, 0x75, 0x79, 0x87, 0x1D4, 0x1D5,
        0x1DC, 0x1DD, 0x1CE, 0x1CF, 0xB3, 0xBB, 0xC1, 0xAF,
        0x1A0, 0x1A1, 0x2BB, 0x5E, 0x170, 0x12C, 0x11D, 0x11B, 0x196)
    for number in native_courses:
        for behavior in sorted(set(BEHAVIORS)):
            prefix.append(warm_animation(DonorCell(layout, number, False, behavior,
                {r.tile:r.tile for r in layout.metatile(number).tiles if r.tile in ANIMATED}, True)))
    # Initialize every reserved slot from the genuine General sheet, including
    # ranges that have no visible reference on a particular map.
    refs = []
    for span in GENERAL_ANIMATION_RANGES:
        palette = 2 if span.name == 'flowers' else 5 if 'edge' in span.name else 4
        refs.extend(
            TileRef(i, palette) for i in range(span.first_tile, span.first_tile + span.tile_count)
        )
    cells = tuple(
        Metatile(
            tuple(refs[i : i + 8]) + (TileRef(0, 0),) * (8 - len(refs[i : i + 8])), layer_type=1
        )
        for i in range(0, len(refs), 8)
    )
    animated = replace(layout, primary=replace(layout.primary, metatiles=cells))
    prefix.extend(
        warm_animation(
            DonorCell(animated, i, False, animated_tiles=ANIMATED, preserve_palette_indices=True)
        )
        for i in range(len(cells))
    )
    return tuple(prefix), canonical, pool


def warm_animation(request):
    if not request.animated_tiles:
        return request
    layout = request.layout
    primary = layout.primary
    if '/primary/general/' not in str(primary.source):
        return request
    primary = replace(
        primary,
        palettes={
            p: tuple(warm(c, 'outdoor') if i else c for i, c in enumerate(colors))
            for p, colors in primary.palettes.items()
        },
    )
    return replace(request, layout=replace(layout, primary=primary))


@cache
def primary_mapping(colors, pixels, pool):
    candidates = []
    for palette in pool:
        indices = tuple(
            min(
                range(1, 16),
                key=lambda j: sum((colors[i][k] - palette[j][k]) ** 2 for k in range(3)),
            )
            for i in range(16)
        )
        error = sum(
            sum((colors[i][k] - palette[indices[i]][k]) ** 2 for k in range(3)) for i in pixels if i
        )
        candidates.append((error, indices, palette))
    _, indices, palette = min(candidates)
    return bytes(indices[i] if i else 0 for i in pixels), palette


def normalize_primary(request, pool):
    if (
        request.secondary
        or request.animated_tiles
        or request.layout.primary.source == Path('shared-primary-palettes')
    ):
        return request
    refs = []
    tiles = []
    palettes = {}
    for ref in request.layout.metatile(request.metatile_id).tiles:
        _, pixels, colors = request.layout.tile(ref)
        pixels, colors = primary_mapping(colors, pixels, pool)
        palette = pool.index(colors)
        palettes[palette] = colors
        tiles.append(pixels)
        refs.append(replace(ref, tile=len(tiles) - 1, palette=palette))
    cell = replace(request.layout.metatile(request.metatile_id), tiles=tuple(refs))
    bank = NativeBank(Path('shared-primary-static'), tuple(tiles), palettes, (cell,))
    return replace(
        request,
        layout=NativeLayout(1, 1, (0,), bank, bank, False),
        metatile_id=0,
        preserve_palette_indices=True,
    )


def reconcile_connections(maps):
    """Translate foreign-bank connection margins without changing any geometry."""
    byid = {map_id(m['name']): m for m in maps}
    touched = set()
    for m in maps:
        if m.get('visual_style') != 'Exterior':
            continue
        m['visual_border'] = 0x3400 | m['seam_metatiles'][7]
        for connection in m['connections']:
            other = byid[connection['map']]
            if m.get('visual_tilesets') == other.get('visual_tilesets'):
                continue
            w, h = m['width'], m['height']
            offset = connection['offset']
            direction = connection['direction']
            if direction in ('up', 'down'):
                xs = range(max(0, offset - 7), min(w, offset + other['width'] + 7))
                ys = range(0, min(7, h)) if direction == 'up' else range(max(0, h - 7), h)
            else:
                xs = range(0, min(7, w)) if direction == 'left' else range(max(0, w - 7), w)
                ys = range(max(0, offset - 7), min(h, offset + other['height'] + 7))
            for y in ys:
                for x in xs:
                    i = y * w + x
                    if m['art_roles'][i].startswith(('facade:', 'neighbor')):
                        raise ValueError(f'{m["name"]}: connection margin clips native architecture at {(x,y)}; share its regional bank')
                    if m['visual_blocks'][i] & 1023 < m['seam_metatiles']['_prefix_limit']:
                        m['art_roles'][i] = 'native_shared_seam'
                    else:
                        m['visual_blocks'][i] = replace_metatile_id(
                            m['visual_blocks'][i], m['seam_metatiles'][m['blocks'][i] & 1023]
                        )
                        m['art_roles'][i] = 'native_seam'
            touched.add(m['name'])
    return touched

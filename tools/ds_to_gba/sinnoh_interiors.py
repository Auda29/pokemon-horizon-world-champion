"""GBA-sized Sinnoh rooms with solid furniture and explicitly walkable floors."""
from dataclasses import replace

from .johto_interior import ROOMS, center_emblem, exit_mat

COUNTERS = {
    'Center': {(8, 8)},
    'Link': {(4, 7), (8, 7), (12, 7)},
    'Mart': {(3, 6)},
}


def kind(name):
    for suffix, theme in (('_PokemonCenter_1F', 'Center'), ('_PokemonCenter_2F', 'Link'),
                           ('_Mart', 'Mart'), ('_RowansLab', 'Lab')):
        if name.endswith(suffix):
            return theme
    return 'Home'


def prepare(m):
    theme = kind(m['name'])
    m['width'], m['height'] = (20, 20) if theme in ('Center', 'Link', 'Lab') else (16, 16)
    w, h = m['width'], m['height']
    m['blocks'] = [0x3407] * (w * h)
    m['fixtures'] = {}
    m['floor'] = set()
    m['wall_y'] = 3 if theme in ('Center', 'Link', 'Lab') else 1
    top, bottom = m['wall_y'] + 2, h - 4
    for y in range(top, bottom + 1):
        for x in range(1, w - 1):
            m['blocks'][y * w + x] = 0x3000
            m['floor'].add((x, y))

    def stamp(x, y, *rows):
        for dy, row in enumerate(rows):
            for dx, tile in enumerate(row):
                p = x + dx, y + dy
                m['fixtures'][p] = tile
                m['blocks'][p[1] * w + p[0]] = 0x3407
                m['floor'].discard(p)

    if theme == 'Home':
        if m['name'].endswith('2F'):
            stamp(2, 5, (0x283, 0x284, 0x285), (0x28B, 0x28C, 0x28D))
            stamp(7, 3, (0x002, 0x23C, 0x004))  # TV, desk, PC
            stamp(7, 8, (0x21A, 0x21B), (0x222, 0x223))
        else:
            stamp(7, 6, (0x21A, 0x21B), (0x222, 0x223))
            stamp(3, 3, (0x002, 0x23C))
    elif theme == 'Center':
        stamp(5, 6, (0x222, 0x223), (0x22A, 0x22B))
        stamp(4, 8, (0x258, 0x221, 0x221, 0x221, 0x205, 0x221, 0x221, 0x259))
        stamp(13, 5, (0x20B, 0x20B, 0x20B), (0x213, 0x004, 0x213))  # Solid storage PC on service wall.
        for x in (2, 16):
            stamp(x, 12, (0x234,), (0x226,))
    elif theme == 'Link':
        for x in (4, 8, 12):
            stamp(x - 1, 7, (0x2C8, 0x2C9, 0x2CA))
    elif theme == 'Mart':
        stamp(2, 6, (0x241, 0x242, 0x242))
        for x in (7, 11):
            stamp(x, 5, (0x22B, 0x22C), (0x233, 0x234))
            stamp(x, 9, (0x22B, 0x22C), (0x233, 0x234))
    elif theme == 'Lab':
        for x in (2, 12):
            stamp(x, 6, (0x22C, 0x22D), (0x234, 0x235))
        stamp(8, 7, (0x293, 0x294, 0x295), (0x29B, 0x29C, 0x29D))
        stamp(2, 12, (0x22C, 0x22D), (0x234, 0x235))
    m['theme'] = theme


def warp_position(m, exterior, index):
    if exterior:
        return (8, 16) if m['theme'] in ('Center', 'Lab') else (6, 12)
    return (16, 5) if m['theme'] in ('Center', 'Link') else (12, 3)


def render(m, art):
    room = ROOMS[m['theme']]
    counters = COUNTERS.get(m['theme'], ())
    base = art.art(room.floor, room.source)
    warps = {(w['x'], w['y']): w for w in m['warps']}
    exterior_warps = m.get('exterior_warps', set())
    result = []
    for y in range(m['height']):
        for x in range(m['width']):
            p = x, y
            if p in warps:
                result.append(exit_mat(art, base, 0x61) if p in exterior_warps else
                              art.cell(0x211, 'brendans_mays_house', behavior=0x61, covered=True))
            elif p in m['floor']:
                if m['theme'] == 'Center' and 7 <= x <= 9 and 12 <= y <= 14:
                    result.append(center_emblem(art, base, x - 7, y - 12))
                else:
                    result.append(art.register(replace(base, layer_type=1)))
            elif p in m['fixtures']:
                behavior = 0x80 if p in counters else 0
                result.append(art.cell(m['fixtures'][p], room.source, behavior=behavior, covered=True))
            elif 1 <= x < m['width'] - 1 and m['wall_y'] <= y <= m['wall_y'] + 1:
                result.append(art.cell(room.wall[y - m['wall_y']], room.source, covered=True))
            else:
                result.append(art.black)
    return result

"""Strict readers for the pinned HGSS field formats (no ROM/tool dependencies)."""
from dataclasses import dataclass
from struct import unpack_from


def narc_members(data: bytes) -> tuple[bytes, ...]:
    if len(data) < 16 or data[:8] != b'NARC\xfe\xff\x00\x01':
        raise ValueError('Invalid NARC header')
    size, header, count = unpack_from('<IHH', data, 8)
    if size != len(data) or header != 16 or count != 3:
        raise ValueError('Invalid NARC size or block count')
    blocks = {}
    pos = header
    for _ in range(count):
        if pos + 8 > size:
            raise ValueError('Truncated NARC block')
        tag, length = unpack_from('<4sI', data, pos)
        if length < 8 or pos + length > size or tag in blocks:
            raise ValueError('Invalid NARC block bounds')
        blocks[tag] = data[pos + 8:pos + length]
        pos += length
    if pos != size or set(blocks) != {b'BTAF', b'BTNF', b'GMIF'}:
        raise ValueError('Invalid NARC blocks')
    fat, image = blocks[b'BTAF'], blocks[b'GMIF']
    if len(fat) < 4:
        raise ValueError('Truncated NARC FAT')
    n = unpack_from('<H', fat)[0]
    if len(fat) != 4 + n * 8:
        raise ValueError('Invalid NARC FAT length')
    result = []
    previous = 0
    for i in range(n):
        start, end = unpack_from('<II', fat, 4 + i * 8)
        if not previous <= start <= end <= len(image):
            raise ValueError('Invalid NARC member bounds')
        result.append(image[start:end])
        previous = end
    return tuple(result)


@dataclass(frozen=True)
class Matrix:
    width: int
    height: int
    headers: tuple[int, ...]
    altitudes: tuple[int, ...]
    models: tuple[int, ...]


def read_matrix(data: bytes, default_header: int = 0) -> Matrix:
    if len(data) < 5:
        raise ValueError('Truncated map matrix')
    w, h, headers, altitudes, name_len = data[:5]
    if not w or not h or headers > 1 or altitudes > 1 or name_len > 16:
        raise ValueError('Invalid map matrix header')
    n, pos = w * h, 5 + name_len
    if len(data) != pos + n * (2 + 2 * headers + altitudes):
        raise ValueError('Invalid map matrix length')
    ids = unpack_from(f'<{n}H', data, pos) if headers else (default_header,) * n
    pos += 2 * n * headers
    heights = tuple(data[pos:pos + n]) if altitudes else (0,) * n
    pos += n * altitudes
    return Matrix(w, h, ids, heights, unpack_from(f'<{n}H', data, pos))


def read_land(data: bytes) -> tuple[int, ...]:
    # terrain_attributes.h: HGSS adds four bytes to Platinum's 0x10 header.
    if len(data) < 0x814 or unpack_from('<I', data)[0] != 0x800:
        raise ValueError('Invalid HGSS land terrain grid')
    terrain, props, model, collision, extension = unpack_from('<5I', data)
    # HGSS stores a 0x1234 marker and the pre-terrain extension size in word 4.
    if extension & 0xFFFF != 0x1234 or 20 + terrain + props + model + collision + (extension >> 16) != len(data):
        raise ValueError('Invalid HGSS land section bounds')
    return unpack_from('<1024H', data, 0x14 + (extension >> 16))


def texture_palette(data: bytes) -> tuple[tuple[int, int, int], ...]:
    """Read a Nitro TEX0 BGR555 palette; never infer colors from model bytes."""
    if data[:4] not in (b'BTX0', b'BMD0') or len(data) < 20:
        raise ValueError('Invalid Nitro texture container')
    size, header, blocks = unpack_from('<IHH', data, 8)
    if size != len(data) or header != 16 or len(data) < 16 + 4 * blocks:
        raise ValueError('Invalid Nitro container bounds')
    for i in range(blocks):
        offset = unpack_from('<I', data, 16 + 4 * i)[0]
        if data[offset:offset + 4] != b'TEX0':
            continue
        if offset + 60 > len(data):
            raise ValueError('Truncated TEX0')
        length = unpack_from('<I', data, offset + 4)[0]
        palette_size = unpack_from('<H', data, offset + 48)[0] * 8
        palette_offset = unpack_from('<I', data, offset + 56)[0]
        if palette_size < 32 or palette_offset + palette_size > length or offset + length > len(data):
            raise ValueError('Invalid TEX0 palette bounds')
        colors = unpack_from('<16H', data, offset + palette_offset)
        return tuple(tuple(((c >> shift) & 31) * 255 // 31 for shift in (0, 5, 10)) for c in colors)
    raise ValueError('Nitro container has no TEX0 palette')


def indexed_texture(data: bytes, texture_name: str, palette_name: str):
    """Decode linear Nitro 2/4bpp TEX0 art and its named BGR555 palette.

    DS 3D texture pixels are linear, unlike tiled NCGR character graphics.
    Compressed, direct-color and alpha-index formats are rejected explicitly.
    """
    if data[:4] != b'BTX0' or len(data) < 20:
        raise ValueError('Expected BTX0 texture container')
    size, header, count, offset = unpack_from('<IHHI', data, 8)
    if size != len(data) or header != 16 or count != 1 or not 20 <= offset <= len(data) - 60:
        raise ValueError('Invalid BTX0 container bounds')
    if data[offset:offset + 4] != b'TEX0':
        raise ValueError('Missing TEX0 block')
    block = data[offset:]
    if len(block) != unpack_from('<I', block, 4)[0]:
        raise ValueError('Invalid TEX0 size')

    def dictionary(pos, expected_unit):
        if not 0 <= pos <= len(block) - 8:
            raise ValueError('Invalid Nitro dictionary offset')
        n = block[pos + 1]
        entry = pos + unpack_from('<H', block, pos + 6)[0]
        if entry + 4 > len(block):
            raise ValueError('Invalid Nitro dictionary entry')
        unit, names = unpack_from('<HH', block, entry)
        if unit != expected_unit or entry + 4 + unit * n > len(block) or entry + names + 16 * n > len(block):
            raise ValueError('Invalid Nitro dictionary bounds')
        return {block[entry + names + 16 * i:entry + names + 16 * (i + 1)].rstrip(b'\0').decode('ascii'):
                unpack_from('<I', block, entry + 4 + i * unit)[0] for i in range(n)}

    textures = dictionary(unpack_from('<H', block, 14)[0], 8)
    palettes = dictionary(unpack_from('<H', block, 52)[0], 4)
    param, pal_param = textures[texture_name], palettes[palette_name]
    width, height = 8 << ((param >> 20) & 7), 8 << ((param >> 23) & 7)
    fmt = (param >> 26) & 7
    if fmt not in (2, 3):
        raise ValueError('Unsupported Nitro texture format')
    bits = 2 if fmt == 2 else 4
    start = unpack_from('<I', block, 20)[0] + (param & 0xFFFF) * 8
    size = width * height * bits // 8
    pal_start = unpack_from('<I', block, 56)[0] + (pal_param & 0xFFFF) * 8
    colors = 1 << bits
    colors = min(colors, (len(block) - pal_start) // 2)
    if start + size > len(block) or colors < 1:
        raise ValueError('Invalid Nitro texture/palette bounds')
    pixels = bytes((block[start + i * bits // 8] >> ((i * bits) % 8)) & ((1 << bits) - 1) for i in range(width * height))
    if max(pixels) >= colors:
        raise ValueError('Texture references a missing palette color')
    palette = tuple(tuple(((c >> shift) & 31) * 255 // 31 for shift in (0, 5, 10))
                    for c in unpack_from(f'<{colors}H', block, pal_start))
    return width, height, pixels, palette + ((0, 0, 0),) * (16 - colors)

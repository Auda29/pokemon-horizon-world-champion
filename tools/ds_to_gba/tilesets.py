"""Encode indexed source art as a two-layer Emerald primary/secondary tileset pair."""

from collections.abc import Collection
from dataclasses import dataclass
from struct import pack
from zlib import compress, crc32


TILE_SIZE = 8
TILES_PER_BANK = 512
TILES_PER_ROW = 16
PRIMARY_PALETTES = 6
SECONDARY_PALETTES = 7
PALETTE_SIZE = 16

Palette = tuple[tuple[int, int, int], ...]
BLANK_TILE = bytes(TILE_SIZE ** 2)
BLANK_PALETTE = ((0, 0, 0),) * PALETTE_SIZE


@dataclass(frozen=True)
class TileRef:
    """Tile and palette indices in the combined Emerald banks."""

    tile: int
    palette: int
    hflip: bool = False
    vflip: bool = False


@dataclass(frozen=True)
class Metatile:
    """Four tile references per layer in top-left, top-right, bottom-left, bottom-right order."""

    tiles: tuple[TileRef, ...]
    behavior: int = 0
    layer_type: int = 0
    # M4 Kanto's converted attributes retain FRLG encounter eligibility in the
    # otherwise-unused Emerald attribute bits. None keeps every legacy encoder
    # byte unchanged. A runtime consumer must opt into this tagged format.
    encounter_type: int | None = None


@dataclass(frozen=True)
class Tileset:
    """Row-major 8x8 tiles of unpacked palette indices and palettes in bank order."""

    tiles: tuple[bytes, ...]
    palettes: tuple[Palette, ...]
    metatiles: tuple[Metatile, ...]


@dataclass(frozen=True)
class EncodedTileset:
    files: dict[str, bytes]
    budget: dict[str, int]


def encode_emerald_tilesets(primary: Tileset, secondary: Tileset) -> tuple[EncodedTileset, EncodedTileset]:
    """Encode assets for an Emerald layout. Secondary indices begin at tile 512 and palette 6.

    The PNG sheets and palette banks include zero padding for the engine's fixed-size
    uncompressed loads. When declaring the secondary palette array in C, keep the
    generated palette files at their numbered indices.
    """
    _validate_bank(primary, PRIMARY_PALETTES, "primary")
    _validate_bank(secondary, SECONDARY_PALETTES, "secondary")
    primary_tiles = range(len(primary.tiles))
    primary_palettes = range(len(primary.palettes))
    secondary_tiles = range(TILES_PER_BANK, TILES_PER_BANK + len(secondary.tiles))
    secondary_palettes = range(PRIMARY_PALETTES, PRIMARY_PALETTES + len(secondary.palettes))
    # A primary metatile must remain portable across secondary tilesets.
    _validate_metatiles(primary, primary_tiles, primary_palettes, "primary")
    _validate_metatiles(secondary, {*primary_tiles, *secondary_tiles},
                        {*primary_palettes, *secondary_palettes}, "secondary")
    return (
        _encode_bank(primary, 0, PRIMARY_PALETTES),
        _encode_bank(secondary, PRIMARY_PALETTES, SECONDARY_PALETTES),
    )


def _validate_bank(bank: Tileset, palette_capacity: int, name: str) -> None:
    if not 1 <= len(bank.tiles) <= TILES_PER_BANK:
        raise ValueError(f"{name} tileset must contain 1 to {TILES_PER_BANK} tiles")
    if not 1 <= len(bank.metatiles) <= TILES_PER_BANK:
        raise ValueError(f"{name} tileset must contain 1 to {TILES_PER_BANK} metatiles")
    if not 1 <= len(bank.palettes) <= palette_capacity:
        raise ValueError(f"{name} tileset must contain 1 to {palette_capacity} palettes")
    for index, tile in enumerate(bank.tiles):
        if len(tile) != len(BLANK_TILE) or max(tile) >= PALETTE_SIZE:
            raise ValueError(f"{name} tile {index} must contain 64 indices in the range 0 to 15")
    for index, palette in enumerate(bank.palettes):
        if len(palette) != PALETTE_SIZE or any(
            len(color) != 3 or any(not 0 <= component <= 255 for component in color)
            for color in palette
        ):
            raise ValueError(f"{name} palette {index} must contain 16 RGB888 colors")


def _validate_metatiles(bank: Tileset, valid_tiles: Collection[int],
                        valid_palettes: Collection[int], name: str) -> None:
    for index, metatile in enumerate(bank.metatiles):
        label = f"{name} metatile {index}"
        if len(metatile.tiles) != 8:
            raise ValueError(f"{label} must contain eight tile references")
        if not 0 <= metatile.behavior <= 0xFF or not 0 <= metatile.layer_type <= 2:
            raise ValueError(f"{label} has invalid behavior or layer type")
        if metatile.encounter_type not in (None, 0, 1, 2):
            raise ValueError(f"{label} has invalid encounter type")
        for ref in metatile.tiles:
            if ref.tile not in valid_tiles or ref.palette not in valid_palettes:
                raise ValueError(f"{label} references unavailable tile {ref.tile} or palette {ref.palette}")


def _encode_bank(bank: Tileset, first_palette: int, palette_capacity: int) -> EncodedTileset:
    files = {
        "tiles.png": _tile_png(bank.tiles, bank.palettes[0]),
        "metatiles.bin": b"".join(
            pack("<H", ref.tile | (ref.hflip << 10) | (ref.vflip << 11) | (ref.palette << 12))
            for metatile in bank.metatiles for ref in metatile.tiles
        ),
        "metatile_attributes.bin": b"".join(
            pack("<H", metatile.behavior | (metatile.layer_type << 12)
                 | (0 if metatile.encounter_type is None else 0x800 | metatile.encounter_type << 8))
            for metatile in bank.metatiles
        ),
    }
    palettes = bank.palettes + (BLANK_PALETTE,) * (palette_capacity - len(bank.palettes))
    for index, palette in enumerate(palettes, first_palette):
        lines = ["JASC-PAL", "0100", str(PALETTE_SIZE), *(f"{r} {g} {b}" for r, g, b in palette)]
        files[f"palettes/{index:02}.pal"] = ("\r\n".join(lines) + "\r\n").encode("ascii")
    return EncodedTileset(files, {
        "tile_count": len(bank.tiles),
        "palette_count": len(bank.palettes),
        "metatile_count": len(bank.metatiles),
        "stored_tile_count": TILES_PER_BANK,
        "stored_palette_count": palette_capacity,
    })


def _tile_png(tiles: tuple[bytes, ...], preview_palette: Palette) -> bytes:
    tiles += (BLANK_TILE,) * (TILES_PER_BANK - len(tiles))
    width = TILES_PER_ROW * TILE_SIZE
    height = len(tiles) // TILES_PER_ROW * TILE_SIZE
    rows = bytearray()
    for row_start in range(0, len(tiles), TILES_PER_ROW):
        tile_row = tiles[row_start:row_start + TILES_PER_ROW]
        for y in range(0, len(BLANK_TILE), TILE_SIZE):
            rows.append(0)  # PNG filter type None
            for tile in tile_row:
                rows.extend((tile[x] << 4) | tile[x + 1] for x in range(y, y + TILE_SIZE, 2))
    return b"\x89PNG\r\n\x1a\n" + b"".join((
        _png_chunk(b"IHDR", pack(">IIBBBBB", width, height, 4, 3, 0, 0, 0)),
        _png_chunk(b"PLTE", bytes(component for color in preview_palette for component in color)),
        _png_chunk(b"tRNS", b"\0"),
        _png_chunk(b"IDAT", compress(rows, level=0)),
        _png_chunk(b"IEND", b""),
    ))


def _png_chunk(kind: bytes, data: bytes) -> bytes:
    return pack(">I", len(data)) + kind + data + pack(">I", crc32(kind + data))


def read_native_sheet(data: bytes) -> tuple[bytes, ...]:
    """Read the pinned engine's non-interlaced, 4-bit indexed PNG tile sheets."""
    from struct import unpack_from
    from zlib import decompress

    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Expected a native tileset PNG")
    width, height, depth, color, compression, filtering, interlace = unpack_from(">IIBBBBB", data, 16)
    if (depth, color, compression, filtering, interlace) != (4, 3, 0, 0, 0) or width % 8 or height % 8:
        raise ValueError("Expected a tile-aligned 4-bit indexed PNG")
    compressed = bytearray()
    position = 8
    while position < len(data):
        size, kind = unpack_from(">I4s", data, position)
        if kind == b"IDAT":
            compressed.extend(data[position + 8:position + 8 + size])
        position += size + 12

    rows = []
    stride = width // 2
    raw = decompress(compressed)
    if len(raw) != (stride + 1) * height:
        raise ValueError("Invalid native tile sheet scanline length")
    previous = bytes(stride)
    for position in range(0, len(raw), stride + 1):
        method = raw[position]
        if method > 4:
            raise ValueError("Invalid PNG filter")
        row = bytearray(raw[position + 1:position + stride + 1])
        for i in range(stride):
            left, up, diagonal = row[i - 1] if i else 0, previous[i], previous[i - 1] if i else 0
            if method == 4:
                # Paeth chooses the closest of left, up and upper left in that order.
                target = left + up - diagonal
                delta = (abs(target - left), abs(target - up), abs(target - diagonal))
                prediction = (left, up, diagonal)[delta.index(min(delta))]
            else:
                prediction = (0, left, up, (left + up) // 2)[method]
            row[i] = (row[i] + prediction) & 255
        rows.append(bytes(index for byte in row for index in (byte >> 4, byte & 15)))
        previous = row
    return tuple(b"".join(row[x:x + 8] for row in rows[y:y + 8])
                 for y in range(0, height, 8) for x in range(0, width, 8))

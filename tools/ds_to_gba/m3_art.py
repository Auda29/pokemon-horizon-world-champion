"""M3 native-art adapters. Changes here never affect the M2 converters."""
from dataclasses import replace
from struct import iter_unpack

from .johto_art import ArtPair
from .johto_exterior import WATER
from .tilesets import BLANK_TILE, Metatile, TileRef


def cool(color):
    r, g, b = color
    if g > r + 10 and g > b + 7:
        return max(0, r - 18), max(0, g - 15), min(255, b + 12)
    if r > g + 70 and g <= b + 10:
        # Keep the Center roof's red even in the deepest shades.
        return r, g, max(0, b - 8)
    if r > g + 16 and r > b + 16:
        return r - 12, max(0, g - 4), max(0, b - 8)
    return r, g, b


class SinnohArt(ArtPair):
    def __init__(self, native, primary_name):
        # Recolor the source palette cache, never a source file or Johto bank.
        from .johto_art import NativeArt
        class CoolNative(NativeArt):
            def bank(self, name):
                tiles, palettes, cells, layers = super().bank(name)
                if name == 'pacifidlog':
                    return tiles, palettes, cells, layers
                return tiles, {i: (p[0], *(cool(c) for c in p[1:])) for i, p in palettes.items()}, cells, layers
        super().__init__(CoolNative(native.root.parent.parent), primary_name)

    def shoreline(self, terrain, x, y, behavior):
        # Each quadrant uses the native pond's northwest-facing artwork.
        # A diagonal bank is needed where two stretches meet around a land tip.
        base, bank = [], []

        def land(dx, dy):
            tile = terrain.get((x + dx, y + dy))
            return tile is not None and tile not in WATER and tile != 13

        for dy, dx in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            horizontal, vertical = land(0, dy), land(dx, 0)
            if horizontal and vertical:
                number = 0x0B0
            elif horizontal:
                number = 0x0B1
            elif vertical:
                number = 0x0B8
            elif land(dx, dy):
                number = 0x0C0
            else:
                number = 0x0A1
            art = self.art(number)
            water, rock = art.tiles[0], art.tiles[4]
            if number == 0x0C0:
                # Round the native diagonal tile's square shadow while matching
                # the straight banks at the quadrant's outer edges.
                palette = self.primary.palettes[water.palette]
                shade = self.primary.tiles[water.tile][0]
                deep = self.primary.tiles[self.art(0x0A1).tiles[0].tile][0]
                pixels = bytes(shade if u * u + v * v < 64 else deep for v in range(8) for u in range(8))
                water = self.primary.tile(pixels, palette)
            base.append(replace(water, hflip=water.hflip ^ (dx > 0), vflip=water.vflip ^ (dy > 0)))
            bank.append(replace(rock, hflip=rock.hflip ^ (dx > 0), vflip=rock.vflip ^ (dy > 0))
                        if rock.tile else rock)
        return self.register(Metatile(tuple(base + bank), behavior=behavior, layer_type=1))


class KantoArt(ArtPair):
    """Resolve FRLG's 640-tile/7-palette banks into Emerald's 512/6 banks."""
    def __init__(self, native):
        super().__init__(native, 'general_frlg')

    def art(self, number, secondary='pallet_town_frlg', style=None):
        if secondary != 'pallet_town_frlg':
            raise ValueError('KantoArt only accepts native FRLG Pallet artwork')
        key = ('frlg', number)
        if key not in self.metatiles:
            def bank(name):
                path, = self.native.root.glob(f'*/{name}')
                from .tilesets import read_native_sheet
                tiles = read_native_sheet((path / 'tiles.png').read_bytes())
                palettes = {int(p.stem): tuple(tuple(map(int, line.split())) for line in p.read_text().splitlines()[3:])
                            for p in (path / 'palettes').glob('*.pal')}
                return tiles, palettes, tuple(iter_unpack('<8H', (path / 'metatiles.bin').read_bytes())), tuple(
                    value for value, in iter_unpack('<I', (path / 'metatile_attributes.bin').read_bytes()))
            if not hasattr(self, 'frlg'):
                self.frlg = bank('general_frlg'), bank('pallet_town_frlg')
            primary, second = self.frlg
            source, index = (primary, number) if number < 640 else (second, number - 640)
            refs = []
            for word in source[2][index]:
                tile, palette = word & 1023, word >> 12
                src, tile_index = (primary, tile) if tile < 640 else (second, tile - 640)
                pixels = src[0][tile_index] if tile_index < len(src[0]) else BLANK_TILE
                if not any(pixels):
                    refs.append(TileRef(0, 0))
                    continue
                colors = (primary if palette < 7 else second)[1][palette]
                # FRLG palette 6 moves to the secondary bank without changing a color.
                target = self.primary if palette < 6 else self.secondary
                refs.append(replace(target.tile(pixels, colors), hflip=bool(word & 1024), vflip=bool(word & 2048)))
            self.metatiles[key] = Metatile(tuple(refs), layer_type=(source[3][index] >> 29) & 3)
        return self.metatiles[key]

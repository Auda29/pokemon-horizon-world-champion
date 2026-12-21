"""Programmatic Latin font prep for localization (German low double quote '„' at 0x18)."""

from __future__ import annotations

from pathlib import Path
import re

GERMAN_OPEN_QUOTE = "„"
GERMAN_OPEN_QUOTE_CODE = 0x18
CLOSE_QUOTE_CODE = 0xB2
COMMA_CODE = 0xB8

LATIN_FONT_PNGS = (
    "latin_narrow.png",
    "latin_narrower.png",
    "latin_normal.png",
    "latin_short.png",
    "latin_short_narrow.png",
    "latin_short_narrower.png",
    "latin_small.png",
    "latin_small_narrow.png",
    "latin_small_narrower.png",
)


def patch_charmap(charmap_path: Path) -> bool:
    """Add '„' = 18 to charmap.txt if not already present. Returns True if modified."""
    text = charmap_path.read_text(encoding="utf-8")
    if re.search(r"^'„'\s*=\s*18\s*$", text, re.M):
        return False
    anchor = "'á'         = 17\n"
    if anchor not in text:
        raise ValueError(f"Expected charmap anchor {anchor!r} in {charmap_path}")
    charmap_path.write_text(text.replace(anchor, anchor + "'„'         = 18\n", 1), encoding="utf-8")
    return True


def patch_font_widths(fonts_c_path: Path) -> dict[str, int]:
    """Copy width[0xB2] into slot 0x18 across all Latin glyph width tables in src/fonts.c."""
    text = fonts_c_path.read_text(encoding="utf-8")
    updated: dict[str, int] = {}

    def replace_table(match: re.Match[str]) -> str:
        name = match.group(1)
        body = match.group(2)
        tokens = list(re.finditer(r"\d+", body))
        if len(tokens) <= CLOSE_QUOTE_CODE:
            raise ValueError(f"{name}: expected > {CLOSE_QUOTE_CODE} entries, got {len(tokens)}")
        target_width = int(tokens[CLOSE_QUOTE_CODE].group(0))
        slot = tokens[GERMAN_OPEN_QUOTE_CODE]
        replacement = f"{target_width:>{len(slot.group(0))}}"
        new_body = body[:slot.start()] + replacement + body[slot.end():]
        updated[name] = target_width
        return f"const u8 {name}[] = {{{new_body}}};"

    pattern = re.compile(r"const u8 (gFont\w+LatinGlyphWidths)\[\] = \{([^}]+)\};")
    new_text = pattern.sub(replace_table, text)
    if len(updated) != len(LATIN_FONT_PNGS):
        raise ValueError(f"Expected {len(LATIN_FONT_PNGS)} Latin width tables in {fonts_c_path}, patched {len(updated)}")
    fonts_c_path.write_text(new_text, encoding="utf-8")
    return updated


def draw_german_quote_glyph(image) -> tuple[int, int]:
    """Synthesize '„' (0x18) from '”' (0xB2) aligned to the baseline of ',' (0xB8)."""
    pixels = image.load()
    src_x, src_y = (CLOSE_QUOTE_CODE % 16) * 16, (CLOSE_QUOTE_CODE // 16) * 16
    comma_x, comma_y = (COMMA_CODE % 16) * 16, (COMMA_CODE // 16) * 16
    dst_x, dst_y = (GERMAN_OPEN_QUOTE_CODE % 16) * 16, (GERMAN_OPEN_QUOTE_CODE // 16) * 16

    quote_ink_rows = [
        y for y in range(16)
        if any(pixels[src_x + x, src_y + y] in (1, 2) for x in range(16))
    ]
    comma_ink_rows = [
        y for y in range(16)
        if any(pixels[comma_x + x, comma_y + y] in (1, 2) for x in range(16))
    ]
    if not quote_ink_rows or not comma_ink_rows:
        raise ValueError("Source glyphs 0xB2 or 0xB8 are empty")

    src_top, src_bottom = min(quote_ink_rows), max(quote_ink_rows)
    dst_bottom = max(comma_ink_rows)
    dst_top = dst_bottom - (src_bottom - src_top)
    if dst_top < 0 or dst_bottom >= 16:
        raise ValueError(f"Invalid baseline shift for '„': {dst_top}..{dst_bottom}")

    # Copy the exact background bounding box of 0xB2 into 0x18 (index 3 = opaque bg, 0 = outside).
    for y in range(16):
        for x in range(16):
            val = pixels[src_x + x, src_y + y]
            pixels[dst_x + x, dst_y + y] = 3 if val != 0 else 0

    # Blit foreground (1) and drop-shadow (2) rows of 0xB2 down onto the comma baseline.
    for dy in range(src_bottom - src_top + 1):
        for x in range(16):
            val = pixels[src_x + x, src_y + src_top + dy]
            if val in (1, 2):
                pixels[dst_x + x, dst_y + dst_top + dy] = val

    return dst_top, dst_bottom


def patch_latin_font_pngs(fonts_dir: Path) -> dict[str, list[int]]:
    """Patch all 9 Latin font sheets with the synthesized '„' glyph at 0x18."""
    from PIL import Image

    spans: dict[str, list[int]] = {}
    for filename in LATIN_FONT_PNGS:
        path = fonts_dir / filename
        with Image.open(path) as src:
            if src.mode != "P":
                raise ValueError(f"{path}: expected indexed palette PNG, got {src.mode}")
            image = src.copy()
        top, bottom = draw_german_quote_glyph(image)
        image.save(path, format="PNG")
        spans[filename] = [top, bottom]
    return spans


def install_german_quote(tree: Path) -> dict:
    """Install '„' (U+201E) at 0x18 in charmap.txt, src/fonts.c, and all 9 Latin PNGs."""
    charmap_changed = patch_charmap(tree / "charmap.txt")
    widths = patch_font_widths(tree / "src/fonts.c")
    spans = patch_latin_font_pngs(tree / "graphics/fonts")
    return {
        "code": f"0x{GERMAN_OPEN_QUOTE_CODE:02X}",
        "charmap_updated": charmap_changed,
        "widths": widths,
        "png_rows": spans,
    }

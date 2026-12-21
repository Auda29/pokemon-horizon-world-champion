#!/usr/bin/env python3
"""Deterministically apply l10n/<lang>/ text and graphics overlays onto a staged M5 tree.

Supports:
  - Default incremental mode: applies all translated entries present in l10n/<lang>/*.json.
  - --strict mode: fails if any active extracted key in the staged tree is missing/untranslated.
  - Graphics overlays: copies l10n/<lang>/graphics/** onto tree/graphics/**.
  - Title screen regeneration for the target language when graphics/horizon_title exists.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import shutil
import sys

if __package__:
    from . import l10n_extract
    from .ds_to_gba import title_m8_m5
else:
    import l10n_extract
    from ds_to_gba import title_m8_m5

ROOT = Path(__file__).resolve().parents[1]


class L10nApplyError(ValueError):
    """Raised when an overlay is malformed, references unknown keys, or fails --strict."""


def load_overlays(lang_dir: Path) -> dict[str, tuple[str, str]]:
    """Load all translated entries from l10n/<lang>/*.json.

    Returns {key: (translated_text, source_catalog_filename)}.
    Skips glossary.json and manifest.json. Entries without 'tr' (or 'tr': null) are skipped.
    """
    if not lang_dir.is_dir():
        raise L10nApplyError(f"Missing localization directory: {lang_dir}")

    translations: dict[str, tuple[str, str]] = {}
    for path in sorted(lang_dir.glob("*.json")):
        if path.name in ("glossary.json", "manifest.json"):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        entries = data.get("entries", {})
        if not isinstance(entries, dict):
            raise L10nApplyError(f"{path}: 'entries' must be a JSON object")
        for key, value in entries.items():
            if isinstance(value, str):
                tr_text = value
            elif isinstance(value, dict):
                tr_text = value.get("tr")
                if tr_text is None:
                    continue
                if not isinstance(tr_text, str):
                    raise L10nApplyError(f"{path}: key {key!r} has non-string 'tr'")
            else:
                raise L10nApplyError(f"{path}: key {key!r} must be object or string")
            if key in translations:
                raise L10nApplyError(f"Duplicate translation key {key!r} in {path.name} and {translations[key][1]}")
            translations[key] = (tr_text, path.name)
    return translations


def _format_c_string_literal(value: str) -> str:
    """Format a raw GBA C string literal (preserving \\n, \\l, \\p escapes)."""
    # Escape any unescaped double quotes safely.
    escaped = re_escape_unescaped_quotes(value)
    return f'"{escaped}"'


def re_escape_unescaped_quotes(value: str) -> str:
    out: list[str] = []
    i = 0
    n = len(value)
    while i < n:
        if value[i] == "\\" and i + 1 < n:
            out.append(value[i:i + 2])
            i += 2
        elif value[i] == '"':
            out.append('\\"')
            i += 1
        else:
            out.append(value[i])
            i += 1
    return "".join(out)


def _format_inc_string_block(value: str, indent: str, original_en: str) -> str:
    """Format an assembly .string block preserving exact indentation and trailing '$'."""
    if original_en.endswith("$") and not value.endswith("$"):
        value = value + "$"
    escaped = re_escape_unescaped_quotes(value)
    return f'{indent}.string "{escaped}"\n'


def apply_graphics_overlays(tree: Path, lang_dir: Path) -> list[str]:
    """Copy any localized assets from l10n/<lang>/graphics/ onto tree/graphics/."""
    gfx_src = lang_dir / "graphics"
    if not gfx_src.is_dir():
        return []
    copied: list[str] = []
    for src in sorted(gfx_src.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(gfx_src)
        dst = tree / "graphics" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        copied.append(rel.as_posix())
    return copied


def apply_localization(
    tree: Path,
    lang: str,
    *,
    l10n_root: Path | None = None,
    strict: bool = False,
) -> dict:
    """Apply l10n/<lang>/ overlays onto a staged M5 tree before compilation."""
    if lang == "en":
        return {"lang": "en", "applied": 0, "strict": strict, "buckets": {}, "graphics": []}

    lang_dir = (l10n_root or (ROOT / "l10n")) / lang
    translations = load_overlays(lang_dir)

    # Extract all active spans from the live staged tree for exact offset replacement.
    spans = l10n_extract.extract_all(tree)
    index: dict[str, l10n_extract.ExtractedSpan] = {}
    for sp in spans:
        key = sp.key
        if key in index:
            suffix = 1
            while f"{key}__dup{suffix}" in index:
                suffix += 1
            key = f"{key}__dup{suffix}"
            sp.key = key
        index[key] = sp

    # Verify no unknown/stale keys in overlay.
    unknown = sorted(k for k in translations if k not in index)
    if unknown:
        sample = ", ".join(unknown[:10])
        raise L10nApplyError(
            f"Overlay l10n/{lang}/ contains {len(unknown)} unknown key(s) not present in staged tree: {sample}"
        )

    # Strict mode: fail if any active extracted key is missing or empty.
    if strict:
        missing_by_bucket: dict[str, list[str]] = defaultdict(list)
        for key, sp in index.items():
            if not sp.en:
                continue
            tr_pair = translations.get(key)
            if tr_pair is None or not tr_pair[0]:
                missing_by_bucket[sp.bucket].append(key)
        if missing_by_bucket:
            total_missing = sum(len(v) for v in missing_by_bucket.values())
            summary = ", ".join(f"{b}={len(v)}" for b, v in sorted(missing_by_bucket.items()))
            sample = ", ".join(k for vals in missing_by_bucket.values() for k in vals[:3])[:300]
            raise L10nApplyError(
                f"Strict l10n check failed for '{lang}': {total_missing} untranslated key(s) ({summary}); sample: {sample}"
            )

    # Group replacements by file and kind.
    text_edits: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
    mapsec_edits: dict[str, dict[int, str]] = defaultdict(dict)
    applied_by_bucket: dict[str, int] = defaultdict(int)

    for key, (tr_text, _src_file) in translations.items():
        sp = index[key]
        applied_by_bucket[sp.bucket] += 1
        if sp.kind == "json_mapsec":
            mapsec_edits[sp.file][sp.index] = tr_text
        elif sp.kind == "party_trainer_name":
            text_edits[sp.file].append((sp.span_start, sp.span_end, tr_text))
        elif sp.kind == "inc_string":
            replacement = _format_inc_string_block(tr_text, sp.indent, sp.en)
            text_edits[sp.file].append((sp.span_start, sp.span_end, replacement))
        else:
            # C string macro literal (c_symbol, c_field, c_enum, c_inline)
            replacement = _format_c_string_literal(tr_text)
            text_edits[sp.file].append((sp.span_start, sp.span_end, replacement))

    # Apply byte-offset edits back-to-front per file so spans never shift.
    for relpath, edits in sorted(text_edits.items()):
        path = tree / relpath
        source = path.read_text(encoding="utf-8", errors="replace")
        ordered = sorted(edits, key=lambda item: item[0], reverse=True)
        prev_start = len(source) + 1
        for start, end, repl in ordered:
            if start < 0 or end > len(source) or start > end or end > prev_start:
                raise L10nApplyError(f"Overlapping or invalid span in {relpath}: ({start}, {end})")
            source = source[:start] + repl + source[end:]
            prev_start = start
        path.write_text(source, encoding="utf-8")

    # Apply JSON mapsec edits cleanly.
    for relpath, updates in sorted(mapsec_edits.items()):
        path = tree / relpath
        data = json.loads(path.read_text(encoding="utf-8"))
        sections = data["map_sections"]
        for idx, new_name in updates.items():
            sections[idx]["name"] = new_name
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Apply localized PNG overlays (if any exist in l10n/<lang>/graphics/).
    graphics_applied = apply_graphics_overlays(tree, lang_dir)

    # Ensure localized title art matches the target language if M5 title art is present.
    title_counts = None
    if (tree / "graphics/horizon_title").is_dir():
        title_counts = title_m8_m5.install(tree, lang=lang)

    receipt = {
        "lang": lang,
        "strict": strict,
        "total_extracted_keys": len(index),
        "applied": sum(applied_by_bucket.values()),
        "buckets": dict(sorted(applied_by_bucket.items())),
        "graphics": graphics_applied,
        "title": title_counts,
    }
    (tree / "l10n-apply-receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path, help="Staged M5 build tree")
    parser.add_argument("--lang", required=True, help="Target language code (e.g. de)")
    parser.add_argument("--l10n-root", type=Path, default=ROOT / "l10n", help="Root l10n directory")
    parser.add_argument("--strict", action="store_true", help="Fail if any active extracted key is untranslated")
    args = parser.parse_args(argv)

    try:
        receipt = apply_localization(args.tree, args.lang, l10n_root=args.l10n_root, strict=args.strict)
    except (L10nApplyError, OSError, ValueError) as exc:
        print(f"l10n_apply: {exc}", file=sys.stderr)
        return 1
    print(
        f"Applied {receipt['applied']:,}/{receipt['total_extracted_keys']:,} '{receipt['lang']}' "
        f"translations ({len(receipt['graphics'])} graphics overlays)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

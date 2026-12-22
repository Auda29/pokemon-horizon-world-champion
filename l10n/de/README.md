# German Localization (`l10n/de/`)

Build-time German (`--lang de`) localization overlays for **Pokémon Horizon: World Champion**.

## Architecture

- **Build-time overlay (`Option B`):** EN and DE ROMs compile from the exact same 4 US Rev 0 donor cartridges and share 100% binary-identical HZSV v3 `.sav` files (`GAME_LANGUAGE = LANGUAGE_ENGLISH`, `-DHORIZON_LANG_DE=1` on DE builds).
- **Cross-language evolution auto-renaming:** `EvolutionRenameMon` (`src/pokemon.c`) checks both the active ROM's default species name (`GetSpeciesName(oldSpecies)`) and a ROM-only alternate-language lookup table (`include/horizon_alt_species_names.h`, generated from `l10n/de/species.json` with `0 B` IWRAM/EWRAM overhead: German default names in EN builds, English default names in DE builds). When a Pokémon with `MON_DATA_LANGUAGE == GAME_LANGUAGE` evolves and its nickname matches either default name, it is automatically updated to the current ROM's evolved species name while distinct custom nicknames and foreign-language Pokémon (`MON_DATA_LANGUAGE != GAME_LANGUAGE`) are preserved. *Known ambiguity:* if a player intentionally gives a Pokémon a custom nickname that is byte-identical to its default species name in the other language (for example, nicknaming a German Chikorita literally `"Chikorita"` or an English Chikorita literally `"Endivie"`), evolving it will treat that nickname as an un-nicknamed default name and rename it to the evolved species in the active ROM's language.
- **Zero RAM overhead:** Replacing text at build time costs `0 B` static IWRAM, `0 B` EWRAM, and `0` extra stack frames.
- **Clean-room authoring:** All prose (Pokédex entries, descriptions, battle messages, scripts, dialogue) is translated fresh from open-source English text. Retail German ROM text dumps are never used (`audit-literals --min-bytes 16` must stay at `0`).

## Usage

```bash
# 1. Stage a converted M5 EN source tree and extract all 19 bucket catalogs:
python3 tools/gba_build.py prepare --profile m5 --lang en -o /tmp/m5-en --force
python3 tools/l10n_extract.py /tmp/m5-en --lang de -o /tmp/m5-extracted

# 2. Lint all German catalogs (charmap, pixel widths, byte caps, assembled buffers, placeholders, glossary):
python3 tools/l10n_lint.py l10n/de --strict-glossary

# 3. Build a German M5 ROM (incremental mode during M19.1-M19.4, --strict-l10n once complete):
python3 tools/gba_build.py build --profile m5 --lang de --clean
```

## Directory Layout

- `glossary.json`: Canonical German Pokémon nomenclature (types, badges, regions, characters, core house-style terms).
- `*.json`: Translation catalogs organized across Buckets 1–4 (`species`, `moves`, `abilities`, `items`, `types_natures`, `trainer_classes`, `mapsec`, `berries_decor`, `hoenn_trainers`, `ui_engine`, `battle_messages`, `text_tables`, `ui_horizon`, `campaign_inc`, `campaign_py`, `m14_parity`, `hoenn_maps`, `hoenn_text`, `hoenn_scripts`).
- `graphics/`: Optional localized PNG overlays copied onto `graphics/` in the staged build tree before compilation.

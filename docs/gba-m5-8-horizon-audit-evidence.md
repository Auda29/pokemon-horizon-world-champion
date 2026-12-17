# M5.8 Focused Horizon-Authored Content & World Championship Audit Evidence

**Status:** **PASS / Complete** (independently signed off by `gpt-6.2-astra` `high` on 2026-12-09).

Milestone `M5.8` executed a focused visual, UX, narrative, and technical quality audit exclusively on **Horizon's own authored systems and World Championship content** strictly under `--profile m5` — covering all `7` Horizon World Stadium rooms (`0x5300–0x5306`), all `5` regional World Championship Envoys across `3` progression states each, all `4` regional harbors, both home starts and guest prologues, the 4-Region World Map & PokéNav headers, the 32-Badge Trainer Card across `0`/`16`/`32` badges and `255` titles, all `11` unified field-action prompts (`D022`), Shared-World Champion dialogues, all `6` World Stadium contenders, `36` custom trainer portraits, `42` custom NPC overworld sprite sheets, and all Horizon-authored/retained custom rooms.

---

## 1. Phase 1 Focused Audit Summary

An independent read-only audit (`gpt-6.2-astra` `high`) inspected the verified `M5.7` release ROM (`42b5be46…`) live in `libmGBA 0.10.2` at 12:00 UTC daytime across **`271`** 2× nearest-neighbor live capture panels (4 contact sheets) and **`110`** source files (`2,546` linked text labels / `529` distinct texts):

- **`0` P0 progression blockers:** Both World Championship brackets (Canonical & Challenger), loss/forfeit/re-entry, first World Title & title defense, title counter (tested up to `255` with `23 px` clearance on the Trainer Card), `32 px` minimum World Map status clearance, all `5` Envoys, all `4` harbors, `36` battle portraits, and `42` custom overworld sprite sheets all functioned cleanly.
- **`3` P1 bugs & `5` P2 polish items (`H01–H08`)** surfaced and were resolved strictly under `--profile m5` in Phase 2.

---

## 2. Phase 2 Implemented Fixes (`H01–H08`, Strictly `--profile m5`)

| ID | Priority | Fix Summary | Verification Highlights |
| --- | --- | --- | --- |
| **H01** | **P1** | Replaced misassigned Hoenn villain trainer classes on all `10` villain portrait variants under M5: Rocket Executives (`Archer`, `Ariana`, `Petrel`, `Proton`) -> `EXECUTIVE`, Galactic Grunts (F/M) -> `GALACTIC Grunt`, Galactic Commanders (`Mars`, `Jupiter`, `Saturn`) -> `COMMANDER`, and `Cyrus` -> `BOSS`. | Live single-battle & Spear Pillar double-battle intros (`COMMANDER Mars and COMMANDER Jupiter challenge you!`, `101 px` / `174 px`) verified; all `116` pre-existing class definitions remained byte-identical. |
| **H02** | **P1** | Suppressed the blinking player marker on the 6-landmark World Map overview across all `9` Distortion World rooms (matching the regional chart behavior) while keeping landmark selection and controls active. | Live `libmGBA` verified hidden pin separately on both World Map overview and regional chart across all `9` rooms, and intact pin on normal maps. |
| **H03** | **P1** | Scoped Mt. Silver legacy cliff coordinate migration under `#ifdef HORIZON_M5_WORLD` in `engine/gba/horizon_gba_kanto_story.c` so current M5 saves on valid walkable summit tiles (`(10,9)`) remain at `(10,9)` across Save & Continue while legacy M4 cliff saves still relocate safely to `(10,10)`. | Two-process cold Continue verified both current M5 `(10,9) -> (10,9)` and legacy M4 cliff relocation `(10,10)`. |
| **H04** | **P2** | Added M5-only (`#ifdef HORIZON_M5_WORLD`) regional badge & region hints for permanently acquired (`D022`) field actions blocked by missing local regional badge authorization across all `55` action/region combinations (max width `176 px`), including: Start Menu `FLY` badge hint (`You need Kanto's Thunder Badge.`), Hoenn Regi tomb puzzle hints (`Ancient Tomb` Flash -> Knuckle Badge, `Desert Ruins` Rock Smash -> Dynamo Badge), Johto Rock Climb (`You need Kanto's Earth Badge.`), Johto/Kanto border dual-region hints, and physical `A` press reaching the unacquired Rock Climb message. | Live controller-driven `libmGBA` verification passed all `55` matrix cases + `24` focused physical-input checks (Pallet Start Menu `FLY`, Ancient Tomb & Desert Ruins Regi doors, and physical `A` on Rock Climb slope in all 3 states). |
| **H05** | **P2** | Suppressed the empty `POKé MART` inset legend in PokéNav `ZOOM VIEW` for non-Hoenn cities lacking a city illustration (`New Bark`, `Pallet`, `Twinleaf`, etc.) while retaining Hoenn's native illustrated city insets and legends (`Littleroot`, `Slateport`). | Verified live across all 4 regions in PokéNav `ZOOM VIEW`. |
| **H06** | **P2** | Updated the World Stadium Hall of Champions recording screen (`#ifdef HORIZON_M5_WORLD`) to display `WORLD CHAMPION! CONGRATULATIONS!` on both first World Title and title defense while preserving `LEAGUE CHAMPION! CONGRATULATIONS!` in Hoenn/Sinnoh and Indigo's existing Hall ceremony. | Verified live across World Title 1, World Title 2 defense, Hoenn League, Sinnoh League, and Indigo Hall of Fame. |
| **H07** | **P2** | Rewrapped Norman's Poké Ball handoff (`156 px`) and Berke's post-badge line (`174 px`) strictly under `--profile m5` (`11_world_championship_m5.patch`) without touching frozen `04_hoenn_m2a_alpha.patch`, bringing every authored dialogue line within `<= 208 px`. | Live & static text-width checks passed (`<= 208 px`). |
| **H08** | **P2** | Authored distinct, character-faithful first-challenge lines for all `6` World Stadium contenders (`Steven`, `Blue`, `Lance`, `Wallace`, `Cynthia`, and `Red`'s iconic `...`; max line width `190 px <= 208 px`), matching their existing title-defense intros. | Verified live for all `6` contenders across first-challenge and title-defense states. |

---

## 3. Dual Clean `--profile m5` Builds, Budgets & Frozen M4 Isolation

Two clean `--profile m5` builds (`A` and `B`) produced byte-identical ROM and ELF outputs (`cmp` and SHA-256 verified), while a fresh clean `--profile m4` build matched the frozen `M4.4` pin byte-for-byte:

- **M5 `pokeemerald-release.gba` SHA-256 (`A == B`):** `30cbf10878078c3b73bef51c4471b2bb25a71803f6b042f4e060de8e2b6a2d9c`
- **M5 `pokeemerald-release.elf` SHA-256 (`A == B`):** `6ec4e74cd888c9e52a11c60133e0abd5c9df0d37b4d4ec4ab25999b8b4a64de5`
- **Frozen M4 `pokeemerald-release.gba` SHA-256:** `d4a399fdb9ab133496b041dc6205de79963f24dabfcd3e9b3e4de975c167b4f1` (`20,597,820 B`, exact match)

| Metric | Measured | Budget / Limit | Status |
| --- | ---: | ---: | --- |
| Linked ROM (`rom_used_bytes`) | `20,879,408 B` (`19.91 MiB`) | `< 31,457,280 B` (`30 MiB`) | PASS |
| Padded ROM (`rom_file_bytes`) | `33,554,432 B` (`32 MiB`) | `33,554,432 B` | PASS |
| EWRAM (`ewram_used_bytes`) | `223,782 B` (`85.37%`) | `262,144 B` | PASS |
| IWRAM (`iwram_used_bytes`) | `28,400 B` (`86.67%`) | `32,768 B` | PASS |
| `SaveBlock1` (`save_block1_bytes`) | `14,144 B` | `15,872 B` | PASS |
| `SaveBlock1` headroom after `HZSV` v3 | `1,728 B` | `>= 512 B` | PASS |
| `HZSV` v3 (`hzsv_v3_bytes`) | `1,024 B` (`4,096` trainer bits) | `== 1,024 B` | PASS |
| `PokemonStorage` (`pokemon_storage_bytes`) | `34,144 B` (`80 B` `BoxPokemon`) | `35,712 B` | PASS |

---

## 4. Full Verification Matrix

| Suite | Scope / Command | Passed | Failed | Skipped |
| --- | --- | ---: | ---: | ---: |
| Frozen file isolation | `git diff` (`tools/gba_build.py`, patches `00`–`10`, frozen verifiers untouched) | PASS | `0` | `0` |
| Ordered patch stack | `python3 tools/gba_build.py --check-patches` | `12` | `0` | `0` |
| Static repo & budget validator | `python3 tools/gba_check.py` (docs, links, lock, rosters, hygiene) | PASS | `0` | `0` |
| Host unit tests (default Python) | `make check` | `336` | `0` | `5` |
| Host unit tests (stdlib-only CI) | `python3 -B -S -m unittest discover -s tests` | `234` | `0` | `107` |
| Focused M5.8 polish tests | `tests/test_gba_m58_horizon_polish.py` (incl. `24` live libmGBA checks) | `9` | `0` | `0` |
| Native mGBA C suite (`Horizon`) | `python3 tools/gba_build.py test --profile m5 --filter Horizon` | `165` | `0` | `0` |
| Native mGBA C suite (`HZSV`) | `python3 tools/gba_build.py test --profile m5 --filter HZSV` | `9` | `0` | `0` |
| Full M5 release + legacy save verify | `tools/gba_m5_verify.py` (incl. `67` historical saves, `H01–H08` live regressions) | `647` | `0` | `0` |
| Cross-region playtest suite | `tools/gba_m56_playtest.py` (incl. `115` live heal/Fly landings, `1,000` live steps) | `225` | `0` | `0` |

---

## 5. Key Files Added or Updated in M5.8

- [patches/gba/11_world_championship_m5.patch](../patches/gba/11_world_championship_m5.patch): `#ifdef HORIZON_M5_WORLD` villain trainer classes (`H01`), Start Menu `FLY` & physical Rock Climb interaction gates (`H04`), PokéNav empty-inset legend suppression (`H05`), World Hall `WORLD CHAMPION!` title (`H06`), and Petalburg dialogue line rewraps (`H07`).
- [engine/gba/horizon_gba_m5.c](../engine/gba/horizon_gba_m5.c) & [engine/gba/include/horizon_gba_m5.h](../engine/gba/include/horizon_gba_m5.h): Distortion World overview player-pin suppression (`H02`) and World Hall title helper (`H06`).
- [engine/gba/horizon_gba_kanto_story.c](../engine/gba/horizon_gba_kanto_story.c): `#ifdef HORIZON_M5_WORLD` Mt. Silver `(10,9)` current-save preservation vs. legacy cliff relocation (`H03`).
- [engine/gba/horizon_gba_field_actions.c](../engine/gba/horizon_gba_field_actions.c) & [engine/gba/include/horizon_gba_field_actions.h](../engine/gba/include/horizon_gba_field_actions.h): `#ifdef HORIZON_M5_WORLD` regional badge-hint builder & Hoenn Regi tomb hints (`H04`).
- [tools/ds_to_gba/world_championship_m5.py](../tools/ds_to_gba/world_championship_m5.py): Character-specific first-challenge intros for all `6` World Stadium contenders (`H08`).
- [tests/test_gba_m58_horizon_polish.py](../tests/test_gba_m58_horizon_polish.py), [tests/test_gba_m5_world.py](../tests/test_gba_m5_world.py), [tests/gba_native/test_horizon_field_mapsec.c](../tests/gba_native/test_horizon_field_mapsec.c), and [tools/gba_m5_verify.py](../tools/gba_m5_verify.py): Automated host, native, and live `libmGBA` regressions for `H01–H08`.

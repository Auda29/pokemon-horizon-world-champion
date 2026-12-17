# M5.7 Cross-Region Visual Consistency Audit & Cohesion Polish Evidence

**Status:** **PASS / Complete** (independently signed off by `gpt-6.2-astra` `high` on 2026-12-09).

Milestone `M5.7` executed a two-phase cross-region visual consistency audit and cohesion polish strictly under `--profile m5` across all four native handcrafted GBA regions (**Hoenn** Emerald, **Kanto** FireRed, **Johto** Heart & Soul `M5.5g`, **Sinnoh** FireRed/Jaizu `M5.5h` + Horizon 2D Distortion World / `CanalaveHarbor` / 8-phase Valley Windworks rotors) and the **Horizon World Stadium**, resolving all **11** owner-approved findings (`C01` P0 blocker, `C02–C08` P1 cohesion fixes, and `C09–C11` P2 refinements) while preserving each region's native identity and keeping all frozen M0–M4 profiles byte-identical.

---

## 1. Phase 1 Read-Only Audit Summary

An independent read-only audit (`gpt-6.2-astra` `high`) inspected the verified `M5.6` release ROM (`ea86c23b…`) live in `libmGBA 0.10.2` at 12:00 UTC daytime across:
- **`1,229`** linked map headers, **`421`** `MAPSEC` IDs, and **`97`** cross-source warp slots
- **`141`** landing/scene captures across **`96`** maps (including all `21` retained Sinnoh maps, all `10` Johto Pokémon Center 2F rooms, and all `7` Horizon World Stadium rooms)
- **`4`** side-by-side 4-region live comparison sheets (`108` 2× nearest-neighbor placements) covering towns/routes, interiors/services, Gyms/Leagues/harbors, borders/seams, popups, regional Town Maps, portraits, and field effects

The audit confirmed cross-region parity on shared Bag/Trainer Card/Buy/PC UI frames, water/ice reflections for player & follower, ledge shadows, 8-phase Valley Windworks rotors, overworld sheets, and battle intros, and surfaced **`1` P0 blocker**, **`7` P1 visual seams**, and **`3` P2 refinements** (`C01–C11`), all approved by the project owner for Phase 2.

---

## 2. Phase 2 Implemented Fixes (`C01–C11`, Strictly `--profile m5`)

| ID | Priority | Fix Summary | Verification Highlights |
| --- | --- | --- | --- |
| **C01** | **P0** | Eliminated duplicate Professor Rowan in Sandgem Lab (`(6,4)` + `(8,4)`): resident Rowan now dispatches the eligible debrief and awards receipt `199`, suppressing the extra debrief actor template under M5. | Live `libmGBA` verified `1` Rowan across first visit, debrief-ready, post-debrief, and cold Continue from a pre-M5.7 save; receipt `199` awarded cleanly. |
| **C02** | **P1** | Replaced legacy `JohtoM4Link` tileset/layouts on all `10` retained Johto Pokémon Center 2F rooms with a clean, coherent GBA Cable Club 2F assembly and matching stair landing. | All `10` Center stair warps verified reciprocal and all `30` Cable Club attendants verified responsive across counters. |
| **C03** | **P1** | Added M5-only (`#ifdef HORIZON_M5_WORLD` in `11_world_championship_m5.patch`) section-ID map-name popup material overrides before Kanto remapping in `src/map_name_popup.c` (`67` linked overrides across non-Hoenn cities, Leagues, World Stadium, caves, lakes, ice, and routes; frozen `03_field_actions_and_mapsec.patch` untouched). | Live VRAM/popup inspection confirmed `MARBLE` on Goldenrod, Saffron, Celadon, Jubilife, Indigo, and World Stadium; `STONE` on caves; coastal/water/ice themes on lakes & Ice Path; `WOOD` retained on forests/villages/rural routes. |
| **C04** | **P1** | Shortened M5 display labels to `LAKE VERITY LOW`, `LAKE ACUITY LOW`, and `CELADON DEPT. ROOF` (`19 B` incl. `0xFF`, `68 px`) and added an ELF/ROM-backed compiled popup width & length validator across all `418` popup-enabled map headers (`240` sections). | Zero right-edge clipping (`<= 80 px`); in-memory ROM mutation of `sText_CeladonDeptRoof` (`26 B / 100 px`) confirmed validator failure. |
| **C05** | **P1** | Applied floating-stage artwork (`sinnoh_landmarks_m5.py`) across all `9` retained 2D Distortion World stages with clear cosmic void rims and distinct gravity-node pads. | Exact collision, gravity nodes, triggers, Giratina encounter, and warps preserved. |
| **C06** | **P1** | Upgraded all `5` retained Sinnoh League lifts (Aaron, Bertha, Flint, Lucian, Cynthia) to enclosed League elevator decks with rails/thresholds and upgraded the Hall of Fame approach corridor. | Movement, warps, and scripts preserved with zero collateral tileset corruption across `403` maps. |
| **C07** | **P1** | Added distinct visual lane arrows and readable interactive BG route signs (`22 / 23` in Victory Road Gatehouse east split; `23 / VR` mounted clear of the left stair balustrade at Indigo Plateau south split). | Live `libmGBA` traversal confirmed all `5` marked lanes reach their exact destinations, both BG signs display accurate directions, and zero unrelated maps changed. |
| **C08** | **P1** | Assigned `MAP_KANTO_ROUTE28_LINK` its own named M5 `MAPSEC` (`ROUTE 28`), outdoor `MAP_TYPE_ROUTE` classification, and Kanto Town Map & Local Fly chart coordinates at grid cell `(1, 8)` / player icon `(20, 84)`, plus enabled arrival banners at `Sendoff Spring`, `Floaroma Meadow`, `Union Cave`, and `Ice Path`. | Live `libmGBA` verified initial `ROUTE 28` cursor & player icon on both Kanto Town Map and Local Fly before any D-pad input, sunny weather, cycling, Escape Rope/Dig denials, M4→M5 Continue landing, all `419` other Kanto grid cells unchanged, and all `4` entrance banners visible. |
| **C09** | **P2** | Added shared Magnet Train platform-edge stripe & boarding markers on the Saffron Magnet Train station side to echo Goldenrod's platform. | Verified live at 12:00 UTC with zero collateral edits. |
| **C10** | **P2** | Repeated Canalave City's timber pier lip / gangway detail at the retained `CanalaveHarbor` entrance. | Verified live with collision and warps intact. |
| **C11** | **P2** | Harmonized Johto and Sinnoh regional Town Map marker rims & highlights at 1× in `world_championship_m5.py` to match Kanto and Hoenn while preserving geography and cursor hitboxes. | Verified across all `4` regional Town Maps and Fly hitboxes. |

---

## 3. Dual Clean `--profile m5` Builds, Budgets & Frozen M4 Isolation

Two clean `--profile m5` builds (`A` and `B`) produced byte-identical ROM and ELF outputs (`cmp` and SHA-256 verified), while a fresh clean `--profile m4` build remained byte-identical to its frozen `M4.4` release pin:

- **M5 `pokeemerald-release.gba` SHA-256 (`A == B`):** `42b5be4656a92051e7772ea34e5eee30f8a461ac411452bee69f844f796fb086`
- **M5 `pokeemerald-release.elf` SHA-256 (`A == B`):** `0e702c6815a5c0e75c24f9135b9f90c1903a4fc0a6d670358be4f264e9f71c97`
- **Frozen M4 `pokeemerald-release.gba` SHA-256:** `d4a399fdb9ab133496b041dc6205de79963f24dabfcd3e9b3e4de975c167b4f1` (`20,597,820 B`, exact match)

| Metric | Measured | Budget / Limit | Status |
| --- | ---: | ---: | --- |
| Linked ROM (`rom_used_bytes`) | `20,877,412 B` (`19.91 MiB`) | `< 31,457,280 B` (`30 MiB`) | PASS |
| Padded ROM (`rom_file_bytes`) | `33,554,432 B` (`32 MiB`) | `33,554,432 B` | PASS |
| EWRAM (`ewram_used_bytes`) | `223,786 B` (`85.37%`) | `262,144 B` | PASS |
| IWRAM (`iwram_used_bytes`) | `28,400 B` (`86.67%`) | `32,768 B` | PASS |
| `SaveBlock1` (`save_block1_bytes`) | `14,144 B` | `15,872 B` | PASS |
| `SaveBlock1` headroom after `HZSV` v3 | `1,728 B` | `>= 512 B` | PASS |
| `HZSV` v3 (`hzsv_v3_bytes`) | `1,024 B` (`4,096` trainer bits) | `== 1,024 B` | PASS |
| `PokemonStorage` (`pokemon_storage_bytes`) | `34,144 B` (`80 B` `BoxPokemon`) | `35,712 B` | PASS |

---

## 4. Full Verification Matrix

| Suite | Scope / Command | Passed | Failed | Skipped |
| --- | --- | ---: | ---: | ---: |
| Frozen file isolation | `git diff` check (`tools/gba_build.py`, patches `00`–`10`, frozen verifiers untouched) | PASS | `0` | `0` |
| Static repo & budget validator | `python3 tools/gba_check.py` (docs, links, lock, rosters, hygiene) | PASS | `0` | `0` |
| Host unit tests (default Python) | `make check` | `328` | `0` | `4` |
| Host unit tests (stdlib-only CI) | `python3 -B -S -m unittest discover -s tests` (donor-free scratch copy verified) | `226` | `0` | `106` |
| M5.7 linked regression tests | `tests/test_gba_m57_visual_cohesion.py` (against linked M5 build) | `10` | `0` | `0` |
| Native mGBA C suite (`Horizon`) | `python3 tools/gba_build.py test --profile m5 --filter Horizon` | `165` | `0` | `0` |
| Native mGBA C suite (`HZSV`) | `python3 tools/gba_build.py test --profile m5 --filter HZSV` | `9` | `0` | `0` |
| Full M5 release + legacy save verify | `tools/gba_m5_verify.py` (incl. `67` historical saves, `14` Continue relocations, Route 28 Town Map/Fly) | `588` | `0` | `0` |
| Cross-region playtest suite | `tools/gba_m56_playtest.py` (incl. `115` live heal/Fly landings, `1,000` live steps, ELF Celadon roof check) | `225` | `0` | `0` |

---

## 5. Key Files Added or Updated in M5.7

- [tools/ds_to_gba/visual_cohesion_m5.py](../tools/ds_to_gba/visual_cohesion_m5.py): M5-only visual cohesion pass covering `C01–C11` (Johto 2F Cable Club assembly, Sinnoh League lifts & Hall of Fame threshold, Gatehouse/Indigo lane arrows & BG signs, Route 28 MapSec/outdoor/Kanto chart cell, entrance banners, Canalave Harbor timber bridge, lake/Celadon labels).
- [patches/gba/11_world_championship_m5.patch](../patches/gba/11_world_championship_m5.patch) & [engine/gba/horizon_gba_m5.c](../engine/gba/horizon_gba_m5.c): `#ifdef HORIZON_M5_WORLD` map-name popup material overrides (`67` non-Hoenn sections), Route 28 Kanto region-map/Fly integration, and Sandgem Lab resident Rowan debrief dispatch.
- [tools/ds_to_gba/world_championship_m5.py](../tools/ds_to_gba/world_championship_m5.py), [tools/ds_to_gba/native_assembly.py](../tools/ds_to_gba/native_assembly.py), [tools/ds_to_gba/sinnoh_landmarks_m5.py](../tools/ds_to_gba/sinnoh_landmarks_m5.py), [tools/ds_to_gba/kanto_polish_m5.py](../tools/ds_to_gba/kanto_polish_m5.py): Town Map marker parity, Distortion World floating-stage integration, and Saffron Magnet Train boarding cues.
- [tests/test_gba_m57_visual_cohesion.py](../tests/test_gba_m57_visual_cohesion.py), [tests/test_gba_m5_world.py](../tests/test_gba_m5_world.py), [tools/gba_m5_verify.py](../tools/gba_m5_verify.py), [tools/gba_m56_playtest.py](../tools/gba_m56_playtest.py): Stdlib-safe unit tests, live libmGBA Route 28 Town Map/Fly & Rowan regression checks, and ELF-backed compiled popup width/length validation.

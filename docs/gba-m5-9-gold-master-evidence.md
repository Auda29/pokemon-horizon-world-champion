# M5.9 Full-ROM Exhaustive Visual & Technical Gold-Master Sign-Off Evidence

**Status:** **GOLD MASTER — PASS / Complete** (independently signed off with `approve` by `gpt-6.2-astra` `high` on 2026-12-09).

Milestone `M5.9` executed the final exhaustive pre-`v1.0.0` Gold-Master audit across the entire four-region `--profile m5` release ROM (**Hoenn**, **Kanto**, **Johto**, **Sinnoh**, and **Horizon World Stadium**), scanning every linked map, actor, warp, connection, `MAPSEC`, music header, and weather/map-type field, exercising live blackout recovery and corrupted-save fallback, inspecting previously unaudited visual dimensions (evening/night RTC lighting, weather, battles, healing, Marts, National Pokédex `1–493`, Summary, Evolution, Move Reminder/Tutors, and a blind `N = 40` unseen-map sweep), and resolving the `3` Sinnoh warp-collision defects (`GM01–GM03`) surfaced by the exhaustive scan with an exact 4-byte ROM delta.

---

## 1. Exhaustive Full-ROM Scan Results (`1,229` Maps · `421` MapSecs)

An independent full-ROM decode and candidate triage (`gpt-6.2-astra` `high`) audited:
- **`1,229`** linked maps (`0` unlinked warps, `0` invalid destination slots, `0` unlinked or disjoint directional map connections)
- **`4,503`** actor templates, **`3,480`** warp records, **`398`** connections, **`80`** distinct BGM values
- **`421/421`** `MAPSEC` entries classified (`311` linked + `110` constants/unused; **`0` missing required Town Map / Local Fly chart entries**, `418` popup-enabled maps all fitting `<= 80 px` with max rendered width `78 px`)

| Scan Bucket | Total Audited | Benign / Verified | Defects Found & Fixed (`M5.9 Phase 2`) | Remaining Defects |
| --- | ---: | ---: | ---: | ---: |
| `warp_oob` (dormant Dome / orphaned Slateport edge) | `7` | `7` | `0` | **`0`** |
| `same_xy` coincident actor pairs | `47` | `47` | `0` | **`0`** |
| `actor_on_warp` (decoy holes / cutscene staging) | `32` | `32` | `0` | **`0`** |
| `named_pair` (Pyramid placeholders / flag-gated variants) | `114` | `114` | `0` | **`0`** |
| `actor_oob` (unused vanilla ContestHall clones) | `90` | `90` | `0` | **`0`** |
| `dynamic` warps (24 Secret Bases, 12 elevators, 14 link, 3 truck, 2 caves) | `55` | `55` | `0` | **`0`** |
| `silent_or_special_music` (`MUS_NONE` templates / Route 118 dynamic track) | `23` | `23` | `0` | **`0`** |
| `solid_landings` (`591` `MB_ANIMATED_DOOR`, `45` gated/locked, `1` Trick House, `2` Sky Pillar, `4` `MB_NON_ANIMATED_DOOR`) | `643` | `639` | **`4`** (`GM01–GM03`) | **`0`** |
| **Total** | **`1,011`** | **`1,007`** | **`4`** (`3` defects) | **`0`** |

---

## 2. Live Gold-Master Stress and Unaudited Visual Dimensions

| Check | Coverage & Result |
| --- | --- |
| **Live Blackout / Whiting-Out Recovery (`5/5`)** | Genuine battle fainting in **Johto** (Cherrygrove), **Kanto** (Viridian), **Hoenn** (Slateport), **Sinnoh** (Sandgem), and **Horizon World Stadium** (Lobby) returned the player to the expected local Center/Lobby with full HP, intact `HZSV` v3 record, and working movement. |
| **Two-Process Save-Slot Corruption Fallback (`2/2`)** | Both native sector checksum corruption and `HZSV` v3 CRC32 corruption on the newer slot cleanly restored the intact previous generation in a fresh `libmGBA` process without damaging 128 KiB flash. |
| **National Pokédex (`493/493`)** | Verified `493` consecutive entries ending at `#493 Arceus` (`0` Gen 5+ leakage); opened `#001 Bulbasaur`, `#152 Chikorita`, `#252 Treecko`, `#387 Turtwig`, and `#493 Arceus` info screens live. |
| **Evening (`18:00`) & Night (`21:00`) RTC + Weather** | Live captures across all `4` regions + World Stadium (New Bark, Goldenrod, Ecruteak, Pallet, Saffron, Celadon, Littleroot, Slateport, Twinleaf, Jubilife, Snowpoint, Stadium Plaza) plus Rain (Sinnoh Route 212 South), Snow (Routes 216/217 & Mt. Silver), Sandstorm (Route 111), Fog & post-Defog (Route 210 North), and Volcanic Ash (Route 113) — harmonious night palettes & legible popups. |
| **Battles, Healing, Marts, Menus & Evolution** | Wild battles across grass/forest/cave/snow/stadium/water, Nurse Joy healing in all `4` regions + Stadium, Mart Buy UI across all `4` regions, Summary Info/Skills/Moves, Evolution sequence, Move Reminder, and `¥4,000` World Move Tutor. |
| **Blind Stratified Sweep (`40/40` Unseen Maps)** | `10` Johto HnS + `10` Kanto FRLG + `10` Hoenn Emerald + `10` Sinnoh Morti (`seed=20260590`, side houses, caves, dungeons, routes) visually inspected live at 12:00 UTC — **`40/40` clean, `0` visual defects**. |

---

## 3. Phase 2 Gold-Master Fixes (`GM01–GM03`) — Exact 4-Byte Delta

The exhaustive scan uncovered `3` Sinnoh traversal defects (`4` warp records with `collision = 1` on `MB_NON_ANIMATED_DOOR` / behavior `96` in staged Morti layouts). All `4` collision bits were cleared strictly under `--profile m5` in [sinnoh_morti_m5.py](../tools/ds_to_gba/sinnoh_morti_m5.py), and the Morti warp validator was tightened to reject nonzero collision on `MB_NON_ANIMATED_DOOR` permanently:

| ID | Priority | Trigger Tile | ROM Offset | M5.8 → M5.9 Cell | Live Verified Round-Trip Arrival |
| --- | --- | --- | ---: | --- | --- |
| **GM01** | **P1** | Sinnoh Route 204 North `(19,24)` | `0x00F7AE3B` | `04A7 → 00A7` | Ravaged Path `(28,35)` |
| **GM02** | **P1** | Galactic HQ 1F `(21,13)` | `0x00F67959` | `0793 → 0393` | Galactic HQ 2F `(10,11)` |
| **GM02** | **P1** | Galactic HQ 2F `(10,10)` | `0x00F683A5` | `06CC → 02CC` | Galactic HQ 1F `(21,14)` |
| **GM03** | **P2** | Galactic HQ B1F `(13,2)` | `0x00F69BB7` | `06BC → 02BC` | Galactic HQ 1F `(48,3)` |

- Independent `cmp -l` against the audited `M5.8` ROM confirmed **exactly these `4` changed bytes** (`0x0400` collision bit cleared on each tile), reducing solid in-bounds `behavior 96` warps from `4` to **`0 / 486`** across all `1,229` maps and preserving 100% of the Phase 1 Gold-Master audit passes.

---

## 4. Gold-Master Reproducible Builds, Budgets, and Verification Matrix

Two clean `--profile m5` builds (`A` and `B`) produced byte-identical Gold-Master ROM and ELF outputs (`cmp` and SHA-256 verified):

- **Gold-Master M5 `pokeemerald-release.gba` SHA-256 (`A == B`):** `61cf5049f4b09bfeb37127d2d72461998d776f7f03d49507428798173753c509`
- **Gold-Master M5 `pokeemerald-release.elf` SHA-256 (`A == B`):** `13676b4661eb9272092d48e5274d1fbc3564598361b7504ecee59ea2d08eecd5`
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

| Suite | Scope / Command | Passed | Failed | Skipped |
| --- | --- | ---: | ---: | ---: |
| Frozen file isolation | `git diff` (`tools/gba_build.py`, patches `00`–`10`, frozen verifiers, `.local/` untouched) | PASS | `0` | `0` |
| Static repo & budget validator | `python3 tools/gba_check.py` | PASS | `0` | `0` |
| Host unit tests (default Python) | `make check` | `339` | `0` | `5` |
| Host unit tests (stdlib-only CI) | `python3 -B -S -m unittest discover -s tests` | `237` | `0` | `107` |
| Native mGBA C suite (`Horizon` / `HZSV`) | `python3 tools/gba_build.py test --profile m5` | `165` / `9` | `0` | `0` |
| Full M5 release + legacy save verify | `tools/gba_m5_verify.py` (incl. `8` M5.9 checks & `67` historical saves) | `655` | `0` | `0` |
| Cross-region playtest suite | `tools/gba_m56_playtest.py` (incl. `115` heal/Fly landings & `1,000` live steps) | `225` | `0` | `0` |

---

## 5. Files Updated in M5.9

- [tools/ds_to_gba/sinnoh_morti_m5.py](../tools/ds_to_gba/sinnoh_morti_m5.py): Cleared `collision` on the `4` Morti `MB_NON_ANIMATED_DOOR` warp cells (`GM01–GM03`) and tightened build-time warp validation to reject solid step-on warps.
- [tools/gba_m5_verify.py](../tools/gba_m5_verify.py): Added live controller-driven round-trip traversal checks for `GM01`, `GM02` (both directions), and `GM03`.
- [tests/test_gba_m59_gold_master.py](../tests/test_gba_m59_gold_master.py): Stdlib-safe unit and regression tests verifying the tightened `MB_NON_ANIMATED_DOOR` validator and `GM01–GM03` invariants.

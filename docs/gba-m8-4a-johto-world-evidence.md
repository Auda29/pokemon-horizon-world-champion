# M8.4a Johto Living World Evidence

> **Status:** **PASS / Complete** under `--profile m5` ([D025](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)).  
> **Scope & Isolation:** Strictly `--profile m5`. `tools/gba_build.py`, patches `00_`–`10_`, and all four frozen release pins (`m2a`, `m2b`, `m3`, `m4`) remain untouched and byte-identical.

## 1. Deliverables Summary

- **151-Map Johto Living World Overhaul (`tools/ds_to_gba/johto_living_m5.py`, `tools/ds_to_gba/johto_m84a_content.py`):**
  - Audited all **151** linked Johto maps and populated **115** maps with **123** new Johto residents, **9** revised civilian dialogues, and **93** separate sign/directory entries, preserving all M8.2 New Bark Town opening NPCs/signs, Elm's Lab, Johto Gyms, Rocket campaign, Indigo League, Olivine Harbor, and Magnet Train.
  - Zero remaining generic `"Welcome to JOHTO!"` / `"JOHTO services are open."` stubs; all linked Johto living-world dialogue passes the Horizon 5-point canon consistency filter and native GBA Latin font width audit (`<= 208 px`).
  - Note on staged map scope: the 151 linked Johto maps do not include standalone rooms for Dark Cave, Whirl Islands interior, Bell Tower, or Goldenrod's Underground/Bike Shop/Name Rater.
- **Diverse NPC Sprites, Natural Movement & Pairwise Reachability Guard:**
  - Uses **39** civilian sprite classes across Johto with natural bypass-verified movement on **68** wandering NPCs (peak **11/16** simultaneous OBJ palettes in Johto; **14/16** across all M5 maps).
  - Upgraded placement and linked-ROM verification to test **per-entrance directed reachability** independently across every warp and walkable border edge — mathematically preserving all **36,324 directed entrance pairs** and **587 baseline interaction routes** across all **151** Johto maps (eliminating the multi-source BFS blind spot and ensuring Violet City's Sprout Tower bridge and Olivine Lighthouse 4F's `(9, 11)` 5F stair pocket remain unobstructed).
- **37 `T`-Scaled Johto Route & Cave Trainers (`2933–2969` → `HZSV` Slots `900–936`):**
  - Added **37** Johto route, sea, and cave trainers using M5-only trainer IDs `TRAINER_HORIZON_JOHTO_M5_FIRST..LAST` (`2933–2969`, mapped cleanly into Johto's free `HZSV` v3 defeat slots `900–936` in `engine/gba/horizon_gba_m4.c` under `#ifdef HORIZON_M5_WORLD`), strict Gen 1–4 rosters, dynamic `T`-curve scaling & evolution, and Swimmers placed cleanly on water tiles (e.g., Route 40/41).
- **45 Persistent Non-Colliding Field Pickups (`0x29D–0x2BB` & `0x4A0–0x4AD`):**
  - Added **45** Johto field item balls using persistent flags `0x29D–0x2BB` and `0x4A0–0x4AD`, independently verified to appear **0** times in M8.3b, exactly **1** time across all **1,229** linked maps in M8.4a, and with zero overlap against Johto (`0x493–0x49F`) or Kanto (`0x4B0–0x4BB`) Fly visit flags.
  - Extended `FirstAppendedObject()` (`engine/gba/horizon_gba_m5.c`) so `v1.0.0` saves positioned on newly added Johto pickup or trainer tiles resume cleanly and spawn the object once the player steps off the tile.

## 2. Reproducible Build & Budget Measurements

Dual sequential clean `--profile m5` builds matched byte-for-byte:

- **Linked ROM size:** `20,928,648 B` (`19.96 MiB / 30 MiB` private CI ceiling; `33,554,432 B` padded on disk)
- **`SaveBlock1` headroom:** `1,728 B` free after `1,024 B` `HZSV` v3 (`>= 512 B` minimum reserve)
- **Peak audited OBJ palettes:** `11/16` across all 151 Johto maps (`14/16` across all M5 regions)
- **Widest Johto living-world dialogue line:** `208 px` (`<= 208 px` limit)
- **ROM SHA-256:** `b44c29fc44914d81f2a26c2cc3df687bdc2574770ad6e37c1318828cd813a628`
- **ELF SHA-256:** `cdac86cdf5505e834e7c7c8882d633f395b04d678a8b3d4c26cfce2dab081718`

## 3. Sequential Verification Matrix

| Suite | Result | Notes |
| --- | --- | --- |
| Dual clean `--profile m5` builds | **PASS (2/2 byte-identical)** | `ROM b44c29fc…`, `ELF cdac86cd…` |
| `make check` (default `python3`) | **436 passed, 0 failed, 5 skipped** | Links, hygiene, locks, host & Johto living-world tests |
| Stdlib-only `python3 -B -S` unittest | **332 passed, 0 failed, 109 skipped** | Stdlib parity |
| Asset-free stdlib unittest | **300 passed, 0 failed, 135 skipped** | Public CI parity without `.local/` donors |
| Native mGBA `Horizon` + `HZSV` | **167 + 9 passed, 0 failed** | Includes Johto M5 trainer-slot mapping assertions |
| `tools/gba_m8_verify.py` (`M8.1` + `M8.2`) | **19 + 42 passed, 0 failed** | Frame-0 & controller-only opening regression pass |
| `tools/gba_m83_verify.py` / `gba_m83b_verify.py` | **39 + 47 passed, 0 failed** | Kanto living world & story regression pass |
| `tools/gba_m84_verify.py` (`M8.4a`) | **36 passed, 0 failed** | 36,324 directed entrance pairs, 587 baseline interaction routes, live controller crossings (Violet → Sprout Tower 1F, Lighthouse 4F → 5F), zero flag collisions, water swimmers, `T`-scaling, and `v1.0.0` legacy overlap Continues |
| `tools/gba_m5_verify.py` (with `--pinned`) | **654 passed, 0 failed** | Includes 67 historical FLASH1M saves & all 4 frozen `m2a`–`m4` pins |
| `tools/gba_m56_playtest.py` | **225 passed, 0 failed** | Full 4-region playtest regression pass |

Local verification artifacts and 3× mGBA captures are stored git-ignored under `.local/artifacts/m8_4a/`.

## 4. Independent Audit & Sign-Off

- Round 1 `gpt-6.2-astra` review reproduced two real chokepoint obstructions in mGBA — Violet City's new Old Man at `(30, 18)` blocking the 1-tile bridge to Sprout Tower (blocking Elder Li / Falkner) and Olivine Lighthouse 4F's new Gentleman at `(8, 10)` blocking the `(9, 11)` stair pocket — and pinpointed the root cause (multi-source BFS from all warps simultaneously).
- Fix Round 1 upgraded both `johto_living_m5.py` and `gba_m84_verify.py` to enforce per-entrance directed reachability across all 151 Johto maps (`36,324` directed entrance pairs, `587` baseline interaction routes), relocated Violet City's Old Man to `(28, 23)` and Olivine Lighthouse 4F's Gentleman to `(11, 6)`, switched Ecruteak's `(23, 18)` Gentleman to `LOOK_AROUND`, and added live mGBA controller-walking checks for both approaches.
- Round 2 `gpt-6.2-astra` re-review issued **`approve`** (`0` findings), independently reproducing both original obstructions, verifying all 5 regression tests, inspecting the unobstructed 3× captures, confirming zero diff on `tools/gba_build.py` and patches `00`–`10`, matching all four dual-build ROM/ELF SHA-256 hashes on disk, and confirming exit code `0` across all 9 sequential suites.

[Milestones](milestones.md) · [v1.1.0 Playability Plan](gba-v1-1-playability-plan.md) · [GBA Migration Plan](gba-migration-plan.md) · [Decisions (`D025`)](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)

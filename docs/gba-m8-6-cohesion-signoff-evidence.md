# M8.6 Phase 1 Hoenn/World Stadium Cohesion & Final `v1.1.0` Gameplay Sign-Off Evidence

> **Status:** **PASS / Complete** (Gameplay Sign-Off Frozen) under `--profile m5` ([D025](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)).  
> **Scope & Isolation:** Strictly `--profile m5`. `tools/gba_build.py`, patches `00_`–`10_`, and all four frozen release pins (`m2a`, `m2b`, `m3`, `m4`) remain untouched and byte-identical.  
> [Phase 2 release verification](#phase-2-release-verification)

## 1. Deliverables Summary

- **Hoenn Canon Consistency Pass (`tools/ds_to_gba/world_championship_m5.py`, `tools/ds_to_gba/opening_m8_m5.inc`, `patches/gba/11_world_championship_m5.patch`):**
  - Audited and aligned Hoenn's guest-trainer & `D022` scripts with Horizon's 5-point canon filter (`docs/gba-v1-1-playability-plan.md` §2.5): Littleroot guest host dialogue, postgame ferry-ticket scene, TV lines, Norman's Petalburg & Enigma Berry greetings (solely Gym Leader, zero father leaks), May's Route 119 farewell, and all **8 Hoenn field-action gift & badge speeches** (including Wattson's, widest at `203 px`).
  - Wired PokéNav Match Call registration (`FLAG_ENABLE_MOM_MATCH_CALL`) directly into `HorizonM8_HoennHost` when `FLAG_SYS_POKENAV_GET` is set, renamed the PokéNav contact header from `MOM` to `HOST` under `#ifdef HORIZON_M5_WORLD`, and verified live controller-driven registration, `HOST` selection, and outgoing guest call playback (`177 px` max inside the `192 px` Match Call box).
- **World Stadium & Horizon League Storytelling Polish (`tools/ds_to_gba/world_championship_m5.py`, `tools/ds_to_gba/world_championship_m5.inc`, `engine/gba/horizon_gba_m5.c`):**
  - Polished all **7** World Stadium maps (`IslandPlaza`, `Lobby`, `Round1`–`Finals`, `WorldHall`), all **5** regional Envoys, Stadium reception/services/spectators/signs, all **6** World Championship Contenders (`BLUE`, `LANCE`, `STEVEN`, `WALLACE`, `CYNTHIA`, `RED` — distinct first-challenge, title-defense, defeat, and post-match respect lines), and both World Hall of Fame title ceremonies (`204 px` max line width; `10/16` peak Stadium OBJ palettes).
  - Kept all 5 regional Envoy actors bound to `HorizonWorld_Envoy` with `HorizonM5_GetDepartureIndex()` map-based greeting dispatch, preserving full ABI compatibility with `tests/gba_native/test_horizon_m4_sinnoh.c:210` and `v1.0.0` cold Continue (`0x083e20fb`).
- **Global 1,229-Map Audit, Frame-0 First-Hour Controller Playthroughs & `v1.0.0 → v1.1.0` Save Upgrades (`tools/gba_m86_verify.py`, `tests/test_gba_m86_cohesion.py`):**
  - Audited all **1,229** linked maps and **6,788** script bindings: **`0`** remaining retired placeholder hits (`"Welcome to KANTO!"`, `"Welcome to JOHTO!"`, `"Welcome to SINNOH!"`, `"KANTO services are open."`, `"JOHTO services are open."`, `HorizonKanto_Neutral`, `HorizonSinnoh_Neutral`).
  - Executed controller-only Frame-0 playthroughs with **zero `game.warp()` shortcuts** from Title Screen → Oak + Pikachu Intro → New Game → Starting House → Starter Lab → Routes → First Gym: **Kanto Start → Brock** (`8:51` IGT) and **Johto Start → Falkner** (`52:29` IGT), plus native-ferry guest visits to Hoenn and Sinnoh.
  - Verified all **5** `v1.0.0 → v1.1.0` `HZSV` v3 cold Continue upgrade cases across all 4 regions and World Stadium (including Canalave Envoy script pointer preservation, flags, badges, parties, and NPC continuity).

## 2. Reproducible Build & Budget Measurements (Frozen `v1.1.0` Gameplay ROM)

Dual sequential clean `--profile m5` builds matched byte-for-byte:

- **Linked ROM size:** `21,088,240 B` (`20.11 MiB / 30 MiB` private CI ceiling; `33,554,432 B` padded on disk)
- **`SaveBlock1` headroom:** `1,728 B` free after `1,024 B` `HZSV` v3 (`>= 512 B` minimum reserve)
- **Peak audited OBJ palettes:** `10/16` in World Stadium; `14/16` globally across all M5 regions
- **Widest audited dialogue lines:** `203 px` Hoenn (all 8 edited badge speeches incl. Wattson `195 px`), `204 px` World Stadium (`<= 208 px` limit), `177 px` Match Call (`<= 192 px` limit)
- **ROM SHA-256:** `874d5c81130af3a927d37674ad801077052b58f0dc8575e19eb00cfffc3d4ea5`
- **ELF SHA-256:** `29c7a1fe00d7cb119627944fde6505bbefb1a5aee4e09d52b32dc0cf3b5b2b00`

## 3. Complete Sequential Verification Matrix (`v1.1.0` Gameplay Gate)

| Suite | Result | Notes |
| --- | --- | --- |
| Dual clean `--profile m5` builds | **PASS (2/2 byte-identical)** | `ROM 874d5c81…`, `ELF 29c7a1fe…` |
| `make check` (default `python3`) | **472 passed, 0 failed, 7 skipped** | Full host, docs, locks, hygiene & M8.1–M8.6 suites |
| Stdlib-only `python3 -B -S` unittest | **366 passed, 0 failed, 113 skipped** | Stdlib parity |
| Asset-free stdlib unittest | **334 passed, 0 failed, 139 skipped** | Public CI parity without `.local/` donors |
| Native mGBA `Horizon` + `HZSV` | **169 + 9 passed, 0 failed** | Serial emulator run; includes unchanged `test_horizon_m4_sinnoh.c:210` Envoy assertion |
| `tools/gba_m8_verify.py` (`M8.1` + `M8.2`) | **19 + 42 passed, 0 failed** | Title Screen, Intro, Truck-Fix & 4-Region Opening regression pass |
| `tools/gba_m83_verify.py` / `gba_m83b_verify.py` | **39 + 47 passed, 0 failed** | Kanto living world & story regression pass |
| `tools/gba_m84_verify.py` / `gba_m84b_verify.py` | **36 + 68 passed, 0 failed** | Johto living world & story regression pass |
| `tools/gba_m85_verify.py` / `gba_m85b_verify.py` | **46 + 99 passed, 0 failed** | Sinnoh living world & story regression pass |
| `tools/gba_m86_verify.py` (`M8.6 Phase 1`) | **50 passed, 0 failed** | 1,229-map / 6,788-binding `0`-placeholder audit, 5 Envoys, 6 Contenders & World Hall, Match Call live registration/selection/call, Frame-0 Brock & Falkner playthroughs, and all 5 `v1.0.0` Continues |
| `tools/gba_m5_verify.py` (with `--pinned`) | **654 passed, 0 failed** | Includes 67 historical FLASH1M saves & all 4 frozen `m2a`–`m4` pins |
| `tools/gba_m56_playtest.py` | **225 passed, 0 failed** | Full 4-region playtest regression pass |

Local verification artifacts and 3× mGBA captures are stored git-ignored under `.local/artifacts/m8_6/`.

## 4. Independent Audit & Sign-Off

- Round 1 `gpt-6.2-astra` review verified the 1,229-map / 6,788-binding `0`-placeholder audit, both Frame-0 playthroughs, all 6 Contenders, Stadium Plaza reachability, and all 5 cold Continues, while flagging 2 Majors and 1 Nit: Canalave Envoy binding (`HorizonWorld_Envoy3` vs. `HorizonWorld_Envoy` native assertion), unreachable Littleroot host Match Call registration & `MOM` contact header, and missing 8 Hoenn badge speeches from the width audit.
- Fix Round 1 kept all 5 Envoys on `HorizonWorld_Envoy` with `HorizonM5_GetDepartureIndex()`, wired Match Call registration & `HOST` contact name into M5 with live controller verification, added all 8 Hoenn badge speeches to the font audit, and executed the full dual-clean-build & 11-suite sequential gameplay gate.
- Round 2 `gpt-6.2-astra` re-review issued **`approve`** (`0` findings), independently verifying all 5 Envoys, Canalave cold Continue (`0x083e20fb`), Match Call registration/selection/dialogue screenshots, rerunning the linked-ROM width audit (`203 px` Hoenn / `204 px` Stadium / `177 px` Match Call), confirming zero diff on `tools/gba_build.py` and patches `00`–`10`, hashing both clean ROM/ELF pairs on disk, and confirming every sequential suite count.

[Milestones](milestones.md) · [v1.1.0 Playability Plan](gba-v1-1-playability-plan.md) · [GBA Migration Plan](gba-migration-plan.md) · [Decisions (`D025`)](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)

## Phase 2 release verification

Release preparation starts from the frozen `b3c271e` gameplay build. The local
verification below covers the release artifacts headed for independent review.
[Release manifest](../config/release-v1.1.0.json) · [Historical v1.0.0 manifest](../config/release-v1.0.0.json)

### Offline Docker build

The pinned Linux/amd64 image built a clean `m5` profile with
`--network=none --pull=never`. The workspace and donor checkouts were mounted
read-only and the build receipt was written under
`.local/artifacts/m8_6/release/`. See `docker-repro.log` in that directory.

| Artifact or receipt field | Result |
| --- | --- |
| ROM | `874d5c81130af3a927d37674ad801077052b58f0dc8575e19eb00cfffc3d4ea5` |
| ELF | `29c7a1fe00d7cb119627944fde6505bbefb1a5aee4e09d52b32dc0cf3b5b2b00` |
| ROM linked / padded | 21,088,240 / 33,554,432 bytes |
| EWRAM / IWRAM used | 223,774 / 28,392 bytes |
| SaveBlock1 / SaveBlock2 / SaveBlock3 | 14,144 / 2,544 / 4 bytes |
| Pokémon storage / BoxPokemon | 34,144 / 80 bytes |
| HZSV v3 / SaveBlock1 headroom | 1,024 / 1,728 bytes |
| HZSV trainer-defeat bank | 4,096 bits |

### Official HZMP1 bundle and player-facing verification

Official v1.1.0 bundle (historical)
· [Retail input pins](../config/multirom-inputs.json)
· [Patcher guide](multirom-patcher.md)

| Bundle field | Value |
| --- | --- |
| File size | 9,135,124 bytes |
| SHA-256 | `f6c56954aa9d0a282bd33c63eb7f50691e303eae07813793705eb81a28f7fdbf` |
| SourceCopy · Emerald | 4,005,746 bytes |
| SourceCopy · FireRed | 727,007 bytes |
| SourceCopy · HeartGold | 265,015 bytes |
| SourceCopy · Platinum | 110,676 bytes |
| TargetCopy | 16,713,013 bytes |
| TargetInsert | 11,732,975 bytes |
| SourceCopy · all four slots | 5,108,444 bytes |
| Compressed payload / uncompressed action stream | 9,133,717 / 12,537,851 bytes |

Strict retail creation verified the four source slots and reconstructed the
target before writing the bundle. Independent CLI apply tests flipped one bit
in each retail input in turn. All four failed SHA-1 validation before writing
an output. `hzmp-cli.log` records the inspection and both successful applies.

| Platinum input | Python validate, inspect and apply | Node.js standalone codec | Node.js hosted module |
| --- | --- | --- | --- |
| Standard NTR (`c5072bf5…`) | Pass, 1.744 s decode | Pass | Pass |
| DSi-signed No-Intro (`ce81046e…`) | Pass, 1.769 s decode | Pass | Pass |

All six reconstructions were byte-identical to the frozen ROM (`874d5c81…`).
The hosted Node.js test exercised the same-origin asset loader and size and
SHA-256 checks with the actual bundled file. Both JavaScript codecs ran under
Node.js v26.13.0. See `hzmp-node.log` in the local evidence directory.

The reconstructed NTR ROM booted into **New Game** under libmGBA 0.10.2. The
first process used GBA controls from the title screen through the Oak and
Pikachu intro, picked Bulbasaur and saved in Pallet Town. A second emulator
process selected **Continue** and restored the trainer, party, flags, position
and save counter. Both processes verified the 1,024-byte HZSV v3 record in
128 KiB FLASH1M with CRC32 `ab9cf1d5`. See `libmgba-smoke.log` and the saved
title, story, Save and Continue captures under `.local/artifacts/m8_6/release/`.

### Sequential regression suites

| Suite | Passed | Skipped | Local log |
| --- | ---: | ---: | --- |
| M6 release wrapper and BPS | 20 | 0 | `m6-tests.log` |
| M7 Multi-ROM Python and browser codec | 26 | 0 | `m7-tests.log` |
| Bilingual site, patcher and release kit | 15 | 0 | `release-site-tests.log` |
| `make check` with the default `python3` | 472 | 7 | `make-check.log` |
| `python3 -B -S` unittest discovery | 366 | 113 | `stdlib.log` |
| Asset-free public CI snapshot with `python3 -B -S` | 334 | 139 | `asset-free.log` |
| `make patcher-check` | 26 | 0 | `patcher-check.log` |

The public CI snapshot used the proposed repository files without a
`.local/` directory. The local release dry run uses `release_ci.py prepare`
and `package`, verifies the downloadable files with `SHA256SUMS.txt`, and
checks the extracted ZIP and TAR.GZ for byte-identical members and valid
local Markdown links. The kit is under `.local/artifacts/m8_6/release/`
alongside `release-ci.log`.

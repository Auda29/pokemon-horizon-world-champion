# M8.5b Sinnoh Full Story, Characters & Cutscenes Evidence

> **Status:** **PASS / Complete** under `--profile m5` ([D025](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)).  
> **Scope & Isolation:** Strictly `--profile m5`. `tools/gba_build.py`, patches `00_`–`10_`, and all four frozen release pins (`m2a`, `m2b`, `m3`, `m4`) remain untouched and byte-identical.

## 1. Deliverables Summary

- **Full Platinum-Grade Sinnoh Story & Cutscenes (`tools/ds_to_gba/sinnoh_story_m5.py`, `tools/ds_to_gba/sinnoh_gyms_m5.py`, `tools/ds_to_gba/sinnoh_m85b_dialogue.py`):**
  - Retired **79 occurrences** of 15 M4 stock phrases across all Sinnoh Gyms, Barry duels, Team Galactic events, field-action gifts, and the Sinnoh League (`0` remaining stubs in the linked ROM).
  - **All 8 Sinnoh Gym Leaders + Pre-Gym Meetings + `MUS_OBTAIN_BADGE` + Rematches:** Upgraded Roark (Oreburgh Mine B2F rock-smash demo + Terrace Trainers + Oreburgh Gym), Gardenia (Clock Trainers + Eterna Gym), Fantina (Contest Hall Lobby + Hearthome Gym), Maylene (Veilstone Gym), Crasher Wake (Pastoria Gym), Byron (Canalave Gym), Candice (Snowpoint Gym), and Volkner (Sunyshore Flint + Vista Lighthouse + Sunyshore Gym) with context-specific locked guidance, authentic Platinum intros & defeat quotes, `MUS_OBTAIN_BADGE` fanfare on **all 8 Sinnoh badges**, real TM explanations, post-badge revisits, and repeatable rematches preserving earlier victories (no `cleartrainerflag`, Regional/World Champion title awareness).
  - **Barry's Complete Sinnoh Rivalry Arc (Guest-Region Canon):** Upgraded all 5 Barry battles (`Route 203`, `Hearthome`, `Pastoria`, `Canalave`, `Pokémon League`) and story appearances (`Canalave Library 3F` gated cleanly across pre-briefing / active lake crisis / post-debrief, `Lake Acuity` humbled scene, and `Spear Pillar` partner) reflecting Horizon's traveling-contender guest framing.
  - **All 31 Team Galactic, Looker, Cynthia, Rowan & Cheryl Events + Temporary Cutscene Staging:** Added M5-only runtime cutscene helpers (`HorizonSinnoh_HasLocalBadge`, `HorizonSinnoh_StageActor`, `HorizonSinnoh_ClearStagedActors`, `HorizonSinnoh_SyncSpearLegendaries`) in `engine/gba/horizon_gba_sinnoh_story.c` (strictly `#ifdef HORIZON_M5_WORLD`, zero map-template/hide-flag bloat) covering Jubilife Tag, Floaroma Meadow, Valley Windworks Mars & family reunion, Eterna Forest Cheryl & Eterna Building Jupiter, Veilstone Tag & Looker, Pastoria Bomb & Route 213 chase, Cynthia's Valor Lakefront / Route 210 clear-path `(26, 63)` Old Charm (with legacy cold-Continue repair in `engine/gba/horizon_gba_m5.c`) / Celestic Ruins & Cyrus, Canalave Library & Three Lakes (Valor Saturn, Verity Mars, Acuity Jupiter/Barry), Veilstone Warehouse/HQ (Looker, Cyrus, Saturn, Uxie/Mesprit/Azelf cages release), Spear Pillar climax (Barry double battle, Red Chains breaking, `FLAG_TEMP_7` hiding released Dialga & Palkia at cleanup/entry/Continue with zero global collisions across 1,229 maps, and clear guidance through Mt. Coronet 6F to the distorted summit portal), 9-stage Distortion World & Giratina Origin Form, Sendoff Spring Cynthia, and Rowan's Sandgem debrief (preserving `HorizonM5_ProfessorGreeting` Champion recognition on every post-debrief visit!).
  - **All 8 Sinnoh `D022` Field-Action Gifts:** Upgraded `RockSmash` (Oreburgh Gate Hiker), `Cut` (Eterna Cynthia), `Defog` (Solaceon Ruins), `Fly` (Veilstone Warehouse), `Surf` (Celestic Cave Elder), `Strength` (Iron Island Riley), `RockClimb` (Route 217 + West House Hiker), and `Waterfall` (Sunyshore Jasmine) with team-slot-free phrasing and clean branching on `VAR_0x8005 == ITEM_RARE_CANDY` for repeat cross-region acquisitions.
  - **Sinnoh Elite Four (Aaron, Bertha, Flint, Lucian), Champion Cynthia & Hall of Fame:** Upgraded `LeagueEntry`, all 4 Elite Four intros/defeats/post-battle reflections, Champion Cynthia (base, Regional Champion, and World Champion branches), and the Sinnoh Hall of Fame tribute.

## 2. Reproducible Build & Budget Measurements (Final M8.5 Gate)

Dual sequential clean `--profile m5` builds matched byte-for-byte:

- **Linked ROM size:** `21,087,848 B` (`20.11 MiB / 30 MiB` private CI ceiling; `33,554,432 B` padded on disk)
- **`SaveBlock1` headroom:** `1,728 B` free after `1,024 B` `HZSV` v3 (`>= 512 B` minimum reserve)
- **Peak audited OBJ palettes:** `14/16` across Sinnoh and globally across all M5 story maps
- **Widest Sinnoh dialogue line:** `208 px` (`<= 208 px` limit; `0` retired stubs)
- **ROM SHA-256:** `5c34e786d1794ec056bc0a12e470572856fa9e3054af5df2544648f60533c8d3`
- **ELF SHA-256:** `c54f781946d83df959bf8e1bcad594dc1e604f22f6094ef833d8ecb72ade0a95`

## 3. Sequential Verification Matrix (Final M8.5 Sign-Off Gate)

| Suite | Result | Notes |
| --- | --- | --- |
| Dual clean `--profile m5` builds | **PASS (2/2 byte-identical)** | `ROM 5c34e786…`, `ELF c54f7819…` |
| `make check` (default `python3`) | **468 passed, 0 failed, 7 skipped** | Links, hygiene, locks, host & all 4-region living-world/story tests |
| Stdlib-only `python3 -B -S` unittest | **364 passed, 0 failed, 111 skipped** | Stdlib parity |
| Asset-free stdlib unittest | **332 passed, 0 failed, 137 skipped** | Public CI parity without `.local/` donors |
| Native mGBA `Horizon` + `HZSV` | **169 + 9 passed, 0 failed** | Re-run after M5-scoped C updates in `horizon_gba_sinnoh_story.c` & `horizon_gba_m5.c` |
| `tools/gba_m8_verify.py` (`M8.1` + `M8.2`) | **19 + 42 passed, 0 failed** | Frame-0 & controller-only opening regression pass |
| `tools/gba_m83_verify.py` / `gba_m83b_verify.py` | **39 + 47 passed, 0 failed** | Kanto living world & story regression pass |
| `tools/gba_m84_verify.py` / `gba_m84b_verify.py` | **36 + 68 passed, 0 failed** | Johto living world & story regression pass |
| `tools/gba_m85_verify.py` (`M8.5a`) | **46 passed, 0 failed** | All 355 maps, `0` stubs, `13,884` directed entrance pairs, `5,049` baseline routes & `1,586` obstacle states preserved |
| `tools/gba_m85b_verify.py` (`M8.5b`) | **99 passed, 0 failed** | All 8 Gyms, Barry arc, 31 Galactic events, cleared Spear Pillar altar & portal traversal, World Champion Rowan post-debrief, 3-state Library Barry/Assistant, clear-path Old Charm (+ legacy Continue), repeat Rare Candy gifts, and Sinnoh League (`539` 3× captures) |
| `tools/gba_m5_verify.py` (with `--pinned`) | **654 passed, 0 failed** | Full retry passed after historical M2b save timeout; includes 67 historical saves & all 4 frozen pins |
| `tools/gba_m56_playtest.py` | **225 passed, 0 failed** | Full 4-region playtest regression pass |

Local verification artifacts and 3× mGBA captures are stored git-ignored under `.local/artifacts/m8_5b/`.

## 4. Independent Audit & Sign-Off

- Round 1 `gpt-6.2-astra` review verified all 8 Gyms (`MUS_OBTAIN_BADGE` & rematch win preservation), all 8 repeat-gift branches, zero retired stubs, and all budgets, while flagging 3 Majors and 1 Nit: Dialga & Palkia reappearing on Spear Pillar after the Red Chains break, Rowan's post-debrief revisit skipping `HorizonM5_ProfessorGreeting`, Canalave Library 3F Barry & Assistant ignoring pre-/post-crisis story state, and tall grass obscuring Cynthia during the Route 210 `OldCharm` handoff.
- Fix Round 1 resolved all four findings (adding `HorizonSinnoh_SyncSpearLegendaries` with collision-free `FLAG_TEMP_7`, restoring `HorizonM5_ProfessorGreeting` before Rowan's post-debrief follow-up, gating Library Barry/Assistant across all 3 phases, and moving Cynthia to clear path `(26, 63)` with legacy cold-Continue repair) and executed the full M8.5 dual-clean-build & 4-region regression gate.
- Round 2 `gpt-6.2-astra` re-review issued **`approve`** (`0` findings), independently rerunning all 7 read-only linked-ROM checks, inspecting all 9 fix screenshots, confirming zero diff on `tools/gba_build.py` and patches `00`–`10`, hashing both clean ROM/ELF pairs on disk, and confirming every sequential suite total.

[Milestones](milestones.md) · [v1.1.0 Playability Plan](gba-v1-1-playability-plan.md) · [GBA Migration Plan](gba-migration-plan.md) · [Decisions (`D025`)](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)

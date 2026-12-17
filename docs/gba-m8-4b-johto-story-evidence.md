# M8.4b Johto Full Story, Characters & Cutscenes Evidence

> **Status:** **PASS / Complete** under `--profile m5` ([D025](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)).  
> **Scope & Isolation:** Strictly `--profile m5`. `tools/gba_build.py`, patches `00_`–`10_`, and all four frozen release pins (`m2a`, `m2b`, `m3`, `m4`) remain untouched and byte-identical.

## 1. Deliverables Summary

- **Full HG/SS-Grade Johto Story & Cutscenes (`tools/ds_to_gba/johto_story_m5.py`, `tools/ds_to_gba/johto_m84b_dialogue.py`):**
  - **Mr. Pokémon, Mystery Egg, Oak Cameo, Elm Return & Violet Handoff:** Upgraded all early Johto scenes with home-region branching (Johto start awards first Pokédex and references Elm's stolen starter; Kanto guest start acknowledges Oak's Pallet Pokédex and Oak's stolen starter), expanded Elm's Pokégear pickup call and Violet Poké Mart Togepi Egg handoff, and retired `"Violet City chapter complete!\nSave and keep exploring here."` in favor of natural guidance south toward Azalea Town.
  - **Sprout Tower & All 8 Johto Gym Leaders + Rematches (`2973–2980` → `HZSV` `940–947`):** Upgraded Sprout Tower Silver and Elder Li (`D022` Flash explanation), context-specific locked Gym guidance across all 8 Gyms (retiring generic `StoryWait`), distinct HG/SS intros and defeat lines (including Whitney's emotional reaction before composing herself), `MUS_OBTAIN_BADGE` fanfare on **all 8 Johto badges**, real TM explanations, post-badge revisits, and repeatable post-badge / Champion rematches (without clearing earlier rematch victories on a subsequent loss).
  - **Dragon's Den Shrine Trial & Clair Recognition:** Expanded the Elder's 3-question Dragon-user trial; Clair's Gym sprite remains hidden until the Elder accepts all three answers, steps visibly beside the player and Elder for the Rising Badge (`MUS_OBTAIN_BADGE`) and TM02 Dragon Claw recognition, then exits and stays hidden on re-entry.
  - **Silver's Complete Johto Rivalry Arc:** Upgraded Cherrygrove (`855`, with automatic eastbound return stepping Silver from `(60, 11)` to `(61, 9)` visibly above the text box), Sprout Tower 3F, Azalea Town (`2970` / slot `937`), Burned Tower 1F (`2971` / slot `938`), Goldenrod Radio Tower 1F (pre/during/post-takeover home-vs-guest story beat), and Victory Road (`2972` / slot `939`) using his authentic HG/SS sprite & portrait, Rival `T+2` scaling (`HORIZON_OPPONENT_BOSS`), and stolen home-region counter-starter substitution verified across all 6 starters.
  - **Order-Aware Team Rocket Johto Campaign & Permanent Retreats:** Upgraded Slowpoke Well Proton (`0x4AE`), Lake of Rage shiny Red Gyarados & Lance, Mahogany Rocket HQ Petrel (`0x4AF`), Ariana (`0x4F9`), 6 Electrodes & Lance, and Goldenrod Radio Tower Archer (`0x4FA`, branching cleanly on `HorizonKanto_FirstClimax` for both Radio-Tower-first and post-Silph-Co. completion orders + Radio Director gratitude). All 4 hide flags are globally unique across all `1,229` linked maps and synchronize on `ON_TRANSITION`, `ON_RESUME`, and `HorizonM5_RestoreContinueObjects` (`v1.0.0` cold Continue).
  - **Iconic Johto Set Pieces, All 7 `D022` Field-Action Gifts & Indigo League:** Upgraded Route 36 Sudowoodo & Florist, Burned Tower 3 Legendary Beasts awakening + Eusine cameo (`CONTEST_JUDGE`), Olivine Lighthouse Amphy & Cianwood Pharmacist (prioritizing post-cure state over potion receipt), Ecruteak Dance Theater Kimono Girls / Ho-Oh & Lugia lore (truthful to the 151 staged Johto maps), all 7 Johto `D022` field-action gifts (with distinct first-time skill vs. repeat `ITEM_RARE_CANDY` dialogue), Bill / Olivine Harbor / S.S. Aqua / Magnet Train cohesion, and Indigo Plateau Elite Four (Will, Koga referencing Janine, Bruno, Karen's iconic philosophy), Champion Lance (base, Regional Champion, and World Champion branches), and the Indigo Hall of Fame.

## 2. Reproducible Build & Budget Measurements (Final M8.4 Gate)

Dual sequential clean `--profile m5` builds matched byte-for-byte:

- **Linked ROM size:** `20,961,588 B` (`19.99 MiB / 30 MiB` private CI ceiling; `33,554,432 B` padded on disk)
- **`SaveBlock1` headroom:** `1,728 B` free after `1,024 B` `HZSV` v3 (`>= 512 B` minimum reserve)
- **Peak audited OBJ palettes:** `11/16` across all 151 Johto maps (`14/16` across all M5 regions)
- **Widest linked Johto dialogue line:** `208 px` (`<= 208 px` limit; `0` retired stubs across `586+` linked entries)
- **ROM SHA-256:** `f11d4382aee5d49560e502df7de50713bf01ef96d3d2a2f439a0db2d23c329d2`
- **ELF SHA-256:** `71a5dd738705268dc4d85f4b3b6386138985adb032d3e57b27a892d5b6f68b29`

## 3. Sequential Verification Matrix (Final M8.4 Sign-Off Gate)

| Suite | Result | Notes |
| --- | --- | --- |
| Dual clean `--profile m5` builds | **PASS (2/2 byte-identical)** | `ROM f11d4382…`, `ELF 71a5dd73…` |
| `make check` (default `python3`) | **441 passed, 0 failed, 5 skipped** | Links, hygiene, locks, host & Johto story/world tests |
| Stdlib-only `python3 -B -S` unittest | **337 passed, 0 failed, 109 skipped** | Stdlib parity |
| Asset-free stdlib unittest | **305 passed, 0 failed, 135 skipped** | Public CI parity without `.local/` donors |
| Native mGBA `Horizon` + `HZSV` | **169 + 9 passed, 0 failed** | Verified in Round 1 (zero C changes in Fix Round 1); covers Silver `T+2` & all 6 counter-starters |
| `tools/gba_m8_verify.py` (`M8.1` + `M8.2`) | **19 + 42 passed, 0 failed** | Frame-0 & controller-only opening regression pass |
| `tools/gba_m83_verify.py` / `gba_m83b_verify.py` | **39 + 47 passed, 0 failed** | Kanto living world & story regression pass |
| `tools/gba_m84_verify.py` (`M8.4a`) | **36 passed, 0 failed** | All `36,324` directed entrance pairs & `587` baseline interaction routes preserved |
| `tools/gba_m84b_verify.py` (`M8.4b`) | **68 passed, 0 failed** | All Johto story arcs, home vs. guest Silver canon, Clair shrine appearance, Goldenrod Silver, both Archer orders, all 4 `v1.0.0` Rocket cold Continues, repeat Rare Candy gifts, Whitney rematch persistence, and Indigo League (`397` 3× captures) |
| `tools/gba_m5_verify.py` (with `--pinned`) | **654 passed, 0 failed** | Includes 67 historical FLASH1M saves & all 4 frozen `m2a`–`m4` pins |
| `tools/gba_m56_playtest.py` | **225 passed, 0 failed** | Full 4-region playtest regression pass |

Local verification artifacts and 3× mGBA captures are stored git-ignored under `.local/artifacts/m8_4b/`.

## 4. Independent Audit & Sign-Off

- Round 1 `gpt-6.2-astra` review flagged 4 Majors and 2 Nits: Gym rematch `cleartrainerflag` erasing an earlier win on loss, missing Goldenrod Silver beat, Clair speaking at Dragon's Den Shrine without appearing on screen, all 7 field-action givers describing the skill instead of Rare Candy on repeat acquisition, automatic Cherrygrove trigger leaving Silver behind the text box, and Cianwood Pharmacist post-cure ordering (plus Coordinator's Eusine sprite polish).
- Fix Round 1 resolved all 6 findings and swapped Eusine to `CONTEST_JUDGE` with zero C modifications, running the full final M8.4 dual-clean-build & regression sign-off gate.
- Round 2 `gpt-6.2-astra` re-review issued **`approve`** (`0` findings), independently verifying all 8 rematch scripts (`2973–2980`) and slot `942` preservation, Radio Tower 1F Silver across all 3 phases, Clair's visible Shrine sequence, all 7 repeat Rare Candy gift scripts, Cherrygrove `(60, 11) -> (61, 9)` auto-approach, Cianwood post-cure dialogue, Eusine's sprite, zero diff on `tools/gba_build.py` and patches `00`–`10`, byte-identical dual ROM/ELF hashes on disk, and all sequential suite logs.

[Milestones](milestones.md) · [v1.1.0 Playability Plan](gba-v1-1-playability-plan.md) · [GBA Migration Plan](gba-migration-plan.md) · [Decisions (`D025`)](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a)

# M4.1 Hoenn Rollout Evidence

The M4 profile extends the M3 four-region hub through the native Hoenn Pokémon League. It uses the same pinned Emerald and map donor inputs and the same 1,024-byte HZSV v3 layout. The Route 104 boundary opens in Hoenn. Johto, Kanto, and Sinnoh retain their M3 frontiers.

## Hoenn progression

- The existing Hoenn map registry covers the pinned Emerald towns, routes, interiors, dungeons, underwater maps, League, and Frontier. Pallet and the three imported map groups retain their region assignments.
- All eight native Gym reward scripts write their Hoenn badge and grant the corresponding reusable TM. The prospective badge counts toward each Leader's ace level, which is capped at 60. Norman's Wally tutorial remains in place. After it, access to his Gym rooms and battle checks the Hoenn badge bank for four badges. Norman's local dialogue and Match Call treat him as the Petalburg Gym Leader.
- The Devon chase resumes after Roxanne, including when loading a career that cleared Roxanne under M3. Native Briney sailing remains available during the Devon deliveries. The Route 104 sailor and the regional attendant inside Slateport Harbor operate the Horizon crossings. Visiting the Harbor after the prologue records it as a transfer point. After reaching both piers, the Hoenn crossing offers a choice. The first authorized Hoenn visit still begins in the truck.
- The eight native Hoenn field actions use global acquisition and their corresponding Hoenn badge. Every duplicate Hoenn HM reward gives a Rare Candy and completes the same local receipt flag after successful delivery. Fly filters visited destinations by the current region.
- Hoenn tutors charge ¥4,000 per successful lesson, including the Frontier tutors. Leaving the picker or failing to teach the move incurs no charge. Fallarbor's Move Reminder keeps its own service.
- Victory Road and the League checkpoint require all eight Hoenn badges. The Elite Four use T+7 and Wallace uses T+11 for their ace levels. The Hall of Fame grants the Hoenn qualification once and saves the career through the native Hall of Fame flow. Continue resumes inside the Ever Grande Pokémon Center. After the League, the Slateport ferry attendant handles both the one-time Latias or Latios choice and the S.S. Tidal ticket. Each records its own completion.
- The M3 regional recovery slots also cover the later Hoenn Pokémon Centers. Visiting a Center sets the Hoenn recovery point, and crossing back into Hoenn restores that point.

## Verification

All 61 host tests passed, and the nine-patch stack applied to the pinned engine. The native mGBA suites passed 72 Horizon tests and six HZSV tests, including the Devon chase from an M3 checkpoint, Briney's two local sailings, Fly eligibility, tutor payment, and the one-time roamer choice.

The native Gym tests enter the production post-battle reward scripts and check all eight rewards and their flags. The Roxanne test plays the full battle. The release League case starts with eight Hoenn badges and a trained party, then enters Wallace's room through the field warp and plays the battle, Hall of Fame, credits, and Continue flows. The full journey through the eight Gyms and Elite Four still requires a continuous playthrough.

    make check
    python3 tools/gba_build.py --check-patches
    python3 tools/gba_build.py build --profile m4 --clean
    python3 tools/gba_build.py test --profile m4 --filter Horizon
    python3 tools/gba_build.py test --profile m4 --filter HZSV
    python3 tools/gba_m4_hoenn_verify.py
    python3 tools/gba_m4_hoenn_preview.py

The clean release build linked **16,870,128 bytes** of the 30 MiB budget. SaveBlock1 has **1,728 bytes** of headroom with the 1,024-byte HZSV record. The release ROM SHA-256 is `92ba52f66db82f1b76107b1ed3e85f9b408b7cc3ce8daf808fb69b214684a9e5`.

All four release cases passed in separate save and Continue processes. The Hoenn case checked qualification after the initial win and rematch. The other cases saved in Johto, Kanto, and Sinnoh. Each restart preserved the full 128 KiB cartridge save.

The preview tool writes private 720×480 nearest-neighbor PNGs to a temporary `m4-hoenn-preview/` directory by default. The handoff captures from the audited release are under `.local/evidence/gba-m4-hoenn/`.

## Legacy ROMs

The rebuilt legacy profiles matched their reference SHA-256 hashes.

| Profile | SHA-256 |
| --- | --- |
| M2a | `57bae9e16c1e2d3a2b9afd671c186f451f6e82a0a46931565f611d79dff7856e` |
| M2b | `b74778aef27875b3d57ab92917591a9d0289cdf2b897b4686677f98af752c4cc` |
| M3 | `d5f321c2c0fe70637eb7a9c9c9bb291ba82e7caaf7bfa991d655b8edbdfa9a98` |

## Handoff

- Build from the repository root with the pinned checkouts listed in [the GBA lock file](../config/gba-engine.lock.json). The build publishes the private ROM and its audit receipt under `.local/artifacts/gba/builds/` and records the bundle in `.local/artifacts/gba/latest.json`. Pass `--bundle <directory>` to the verifier or screenshot tool to select that build explicitly.
- [Patch 08](../patches/gba/08_hoenn_m4_full.patch) contains the M4.1 integration and [the M4 engine module](../engine/gba/horizon_gba_m4.c) contains the Hoenn badge checks, field-action gifts, pier choice, and roamer initialization. [The release verifier](../tools/gba_m4_hoenn_verify.py) covers the League and all four save regions.
- M4.2 starts with the existing Johto pilot and its frontier. The next milestone extends Johto to eight badges and Indigo League eligibility. The League accepts eight badges from either Johto or Kanto. Mt. Silver requires all 16 and a League win. [Johto pilot converter](../tools/ds_to_gba/pilot.py) · [Johto alpha frontier](../engine/gba/horizon_gba_m2b.c) · [M3 travel boundary](../engine/gba/horizon_gba_m3.c) · [Roadmap](gba-migration-plan.md) · [Indigo progression rules](game-design.md#johto-and-kanto)

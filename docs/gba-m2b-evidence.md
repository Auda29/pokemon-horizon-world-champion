# M2b Johto Public Alpha

Build the Johto opening with `python3 tools/gba_build.py build --profile m2b --clean`. The default build profile remains `m2a` for Hoenn. The build runner reads both pinned source trees from private checkouts and publishes the ROM, symbol ELF, and build receipt under `.local/artifacts/gba`. [Engine lock](../config/gba-engine.lock.json) · [Build runner](../tools/gba_build.py)

## Playable route

1. Leave the bedroom in New Bark Town, meet Mom, and choose Chikorita, Cyndaquil, or Totodile at Elm's lab. The aide has supplies, and Mom can heal the party.
2. Walk west through Route 29 and Cherrygrove. Continue north to Mr. Pokémon's house on Route 30 for the Mystery Egg and Oak's National Pokédex. Defeat Silver on the way back through Cherrygrove and bring the Egg to Elm.
3. Follow Routes 30 and 31 to Violet City. Battle the Sages and meet Silver in Sprout Tower, then defeat Elder Li to receive HM05 Flash and qualify to challenge Falkner.
4. Defeat Falkner for the Zephyr Badge and reusable TM51 Roost. Elm calls when you leave the Gym. Meet his assistant at Violet's Poké Mart with an open party slot to receive the Togepi Egg.
5. Leave the Mart to see the final scene and the one-time completion message. Save through the menu to keep your progress. New Bark Pier can be registered after the errand, and its crossing requires four badges and a travel pass.

Cherrygrove and Violet both have healing, storage, and shops. The Route 46 gate, Dark Cave, Violet's Routes 32 and 36 exits, the route east of New Bark, and link reception are closed. Converted warp anchors land in place so automatic exit movement cannot step into an impassable tile.

## Verification scope

The release verifier uses the published ROM and its matching symbol ELF. The continuous Cyndaquil case uses controller input from the bedroom through Mom, Elm and his aide, Route 29, Cherrygrove, Route 30, Mr. Pokémon and Oak, Silver at Cherrygrove's east exit, and the return to Elm over Route 29's southbound ledge. It then walks back through Routes 29 and 30, crosses Route 31 and its gatehouse, and climbs Sprout Tower. It defeats Sages Nico, Chow, and Jin along the stairs, meets Silver on 3F, and defeats Elder Li for HM05 Flash. It walks to the Gym and defeats Falkner for the Zephyr Badge and reusable TM51 Roost, takes Elm's call on exiting, collects the Togepi Egg at the Mart, and sees the completion announcement outside. A second Mart exit confirms the message appears only once. The run then walks back through the gatehouse and routes to register New Bark Pier, verify the one-badge travel refusal, and Save. Continue opens at the pier in a second process. The run uses zero checkpoint warps, including after Continue.

All three starter cases use a level-45 helper with Strength, fast text, Set battle style, and battle animations off. The continuous run selects Run in the battle menu for wild encounters and uses the normal battle system for trainers. Chikorita and Totodile walk to Elm, then use checkpoint warps for story and revisit coverage. The fresh case saves in the bedroom before meeting Elm. Each case compares all 1,024 HZSV v3 bytes in the 131,072-byte FLASH1M file with the live records in both processes. All three starter cases compare party bytes and check National mode and the starter's Seen and Caught flags after Continue. [Release verifier](../tools/gba_m2b_verify.py)

The native tests check the Seen and Caught flags before and after Oak's handoff and open the actual Pokédex from the field for each starter. They inspect the National list for the caught starter and close the menu back to field control. The blackout test drives the post-blackout callback into New Bark's home scene, observes Mom's welcome and her advice naming Prof. Elm, and checks restored HP and field control in the player's house. The same test checks counter healing, follower restoration, blackout respawn, and PC interaction from `(12, 11)` at both Johto Pokémon Centers. It walks the service corridor from `(8, 13)` to `(13, 8)` and checks that both Mart clerks are visible and can be approached and spoken to. The converter integration test independently walks all 28 maps and checks each reachable interior tile against an allowlist of compiled floor and warp art. A regression test rejects a horizontally mirrored wall on a walkable tile. [Native tests](../tests/gba_native/test_horizon_m2b.c)

## Release measurements

| Metric | M2a baseline | M2b | Change |
| --- | ---: | ---: | ---: |
| Linked ROM | 16,579,604 B | 16,721,860 B | +142,256 B |
| Padded ROM file | 16,777,216 B | 16,777,216 B | 0 B |
| EWRAM | 223,770 B | 223,770 B | 0 B |
| IWRAM | 28,296 B | 28,296 B | 0 B |
| SaveBlock1 | 14,144 B | 14,144 B | 0 B |
| SaveBlock1 headroom after HZSV | 1,728 B | 1,728 B | 0 B |

Two clean builds produced byte-identical M2b ROMs with SHA-256 `b74778aef27875b3d57ab92917591a9d0289cdf2b897b4686677f98af752c4cc`. The converter fits native Emerald art to the donor's collision and map connections. It packs two primary and ten secondary banks in build staging. The compile-time map registry covers 28 maps, 55 warp anchors, 10 directed exterior connections, and 540 encounter slots.

| Tileset bank | Tiles | Palettes |
| --- | ---: | ---: |
| Exterior primary | 179 | 6 |
| Interior primary | 19 | 2 |
| Center secondary | 69 | 6 |
| Exterior secondary | 105 | 5 |
| Gate secondary | 23 | 4 |
| Gym secondary | 28 | 5 |
| Home secondary | 68 | 4 |
| Lab secondary | 37 | 4 |
| Link secondary | 40 | 4 |
| Mart secondary | 44 | 4 |
| School secondary | 31 | 4 |
| Tower secondary | 54 | 3 |

## Verification results

| Check | Result |
| --- | --- |
| `make check` | 43 passed |
| `python3 tools/gba_build.py --check-patches` | Patches 00–06 applied against `79dd436920845ebc145577649de624f65298c209` |
| Native M2b `Horizon` and `HZSV` | 47 and 6 passed |
| M2b published ROM restart | Fresh game and all three starter cases passed in mGBA 0.10.2, including the continuous Cyndaquil route |
| M2a release regression | Clean Hoenn ROM SHA-256 `57bae9e16c1e2d3a2b9afd671c186f451f6e82a0a46931565f611d79dff7856e` and all three Hoenn starter restart cases |

The verified FLASH1M record CRC32 values are `0fae34d2` for a fresh game, `ce05ab2e` for Chikorita, `4b99dd33` for Cyndaquil, and `91509581` for Totodile.

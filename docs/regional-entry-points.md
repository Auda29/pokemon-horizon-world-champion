# Regional Entry Points and Prologue Integration

**Status:** The project owner confirmed the prologue locations on 2026-10-18. [D023](decisions.md#d023-original-regional-harbors-and-emergency-guest-house-return) governs regional transfer points from M4 onward.

## Confirmed Locations

| Region | Regional story entry | M2/M3 transfer point | M4 transfer point |
| --- | --- | --- | --- |
| Johto | New Bark Town player house | New Bark Town pier | Olivine Harbor. The Magnet Train is planned for M4.3. |
| Kanto | Pallet Town home or guest house | Pallet Town pier | Pallet remains open until Vermilion Harbor takes over in M4.3. |
| Hoenn | Littleroot Town moving truck | Route 104 dock | Slateport City Harbor. Mr. Briney's Route 104 dock serves Hoenn's local trips to Dewford and Slateport. |
| Sinnoh | Twinleaf Town guest room | Route 219 pier | Route 219 remains open until Canalave Harbor takes over in M4.4. |

## Story and Travel Contract

The intended in-game new-game choice is **Johto or Kanto**. The player has one home and one mother in that starting region; the other regional openings use guest accommodation. Pallet's new house preserves Red's and Blue's existing houses and their occupants.

The first authorized crossing into a region ends in its approved prologue. Until the ferry terminal is discovered, a return visit also arrives at the prologue map and resumes existing progress. Hoenn continues with Professor Birch's rescue on Route 101 and the regional starter; Sinnoh continues from the guest-room opening into the Platinum story. Johto and Kanto use their professor and regional starter as described in the Game Design. Name selection and the overall game introduction happen once.

Outward regional travel requires four badges and the story travel pass. First-entry authorization must be explicit; later transfers use saved reached destinations. Regional story progress, starter handoffs and one-time rewards must survive saves and revisits without being repeated. The party, PC and inventory are shared throughout the career.

The story-entry location and physical transfer point have separate discovery records. M4 registers Olivine and Slateport on entering their harbor maps. The Pallet and Route 219 attendants register their transitional piers when approached. After discovery, harbor crossings into that region dock at the registered terminal.

In M4, a guest-house host heals the party and can arrange an emergency crossing directly to the player's home region until the local ferry terminal is discovered. This arrives at the home terminal if reached, or outside the home house if it is still undiscovered. After local discovery, the host continues to heal and directs the player to the ferry attendant.

## GBA Delivery Scope

On the `pokeemerald-expansion` base ([gba-migration-plan.md](gba-migration-plan.md)):
- **M2a (Hoenn Engineering Alpha)** qualifies Littleroot through Rustboro Gym and the Route 104 dock refusal on native Emerald maps.
- **M2b (Johto Public Alpha)** qualifies New Bark through Falkner and the New Bark pier.
- **M3 (Four-Region Hub & Prologues)** connects all four confirmed entries and early piers in a single GBA ROM with full save/restart and defeat-recovery qualification.
- **M4** applies D023 while preserving the earlier profile bindings and save formats.

# Game Design: Story and Progression

Pokémon Horizon: World Champion connects Johto, Kanto, Hoenn, and Sinnoh into one continuous trainer career. It culminates in a final cross-regional tournament: the **World Championship**.

## Regional Stories

- Each region keeps its **original story**: Johto from HG/SS, Hoenn from Emerald, Sinnoh from Platinum.
- We only adapt the stories where they collide with a single player character, and add selected elements on top. Apart from that, the regional stories stay fundamentally the same.
- Kanto is a special case, because HG/SS Kanto has almost no story of its own. It gets a new story built from FireRed set pieces (see [Kanto](#kanto)).

### Story Depth & Living World Standard ([D025](decisions.md#d025-full-authentic-regional-storytelling-living-worlds-and-player-first-v110-quality-bar-option-a))

- **Full authentic storytelling (Option A — Hoenn-grade across all four regions):** Regional stories are **not** abbreviated to 1–2-line quest summaries. Johto, Kanto, and Sinnoh must deliver full, characterful Pokémon storytelling on par with native Hoenn:
  - Custom **Pokémon Horizon: World Champion** title screen and opening intro speech.
  - Complete opening and starter ceremonies in all four regions (including visible, disappearing Starter Poké Balls on Oak's and Elm's tables, authentic rival sprites and choreography, and proper Mom/Host/Professor dialogues).
  - Full dialogue, personality, and staged cutscenes for all **32 Gym Leaders**, **Elite Four & Champions**, **Rivals** (Silver, Blue, Barry, Brendan/May), **Villain Teams** (Team Rocket in both Johto & Kanto, Team Magma/Aqua, Team Galactic), and **iconic/legendary story set pieces** (Mr. Pokémon/Egg, Sprout Tower, Slowpoke Well, Sudowoodo, Burned Tower & 3 Legendary Beasts, Olivine Lighthouse Amphy, Lake of Rage Red Gyarados & Lance, Mahogany HQ, Radio Tower, Dragon's Den, Bill, S.S. Aqua, Mt. Moon, Rocket Hideout, Silph Co., Power Plant, Lavender Radio/Snorlax, Copycat/Magnet Train, Red at Mt. Silver, Looker & Cynthia appearances, Valley Windworks, Eterna Building, Celestic Ruins, Three Lakes, Galactic HQ, Spear Pillar, Distortion World/Giratina, and World Stadium).
- **Living worlds (zero placeholder stubs):** Civilian NPCs, indoor residents, and town/route signs across Kanto, Johto, and Sinnoh must carry authentic, context-appropriate dialogue (adapted from our pinned open-source donors with incompatible vanilla quest flags cleanly stripped), varied NPC sprites (respecting GBA OBJ palette caps), natural movement, `T`-scaled route trainers, and field item balls. Generic stubs such as `"Welcome to KANTO!"` or `"Welcome to SINNOH!"` are prohibited.
- **Deferred non-story side systems:** Only non-story minigames and real-time-wait side features remain excluded ([Regional System Inventory](regional-systems.md)): Contests/Super Contests, Pokéathlon, Underground, Game Corner slot/Voltorb minigames, Safari Zone / Great Marsh minigames, Bug-Catching Contest, Battle Frontier side facilities, Sevii Islands, Amity Square, and real-time clock-wait chores (e.g., 24-hour Apricorn forging, 6-hour Honey Trees, radio password trivia, Unown sliding-tile alphabet puzzles, Mirage Island RNG). Core campaigns, rivals, villain arcs, legendaries, and iconic story NPCs remain complete.

### One Home

- The player has **one home and one mother**, located in the starting region:
  - **Johto start:** the HG/SS player house in New Bark Town.
  - **Kanto start:** a new house in Pallet Town. The existing houses are taken: Red's mother lives in Red's house, and Daisy in Blue's house.
- The game intro (introduction and name selection) happens only once. The HG/SS intro with Professor Oak fits both starts.
- In the other regions, the player is a **guest trainer** and stays in a **guest house**. The guest houses are the player houses from the original openings, so the existing maps can be reused. Whichever of the two Johto/Kanto houses is not the home serves as that region's guest house.

### Regional Prologues

The first crossing into a new region is a cutscene that ends exactly where the original story begins. From there, the original story runs as usual, including the regional starter Pokémon from the professor.

- **Hoenn:** The Emerald moving truck stays as a homage: the player arrives in Littleroot Town in the back of the truck with their luggage. Professor Birch is then rescued on Route 101 and hands out the starter, as in the original.
- **Sinnoh:** The player wakes up in the guest room in Twinleaf Town, the TV reports on Professor Rowan, and Barry storms in. From there, the game continues as in Platinum.
- **Johto** (Kanto start only): The player arrives at the guest house in New Bark Town. Professor Elm hands out a Johto starter and sends the player on the errand to Mr. Pokémon, as in HG/SS.
- **Kanto** (Johto start only): The player arrives at the guest house in Pallet Town, and Professor Oak hands out a Kanto starter.

These four prologue locations and their early transfer points are confirmed for [step 6b](regional-entry-points.md). That register tracks the technical entry, recovery and return definitions still needed before content integration.

### Adapted Roles

| Character | Original role | Role in this game |
| --- | --- | --- |
| Norman | Player's father, Petalburg Gym Leader | Petalburg Gym Leader only. His four-badge rule and Wally's catching tutorial stay; only the dialogue changes. |
| Brendan / May | Professor Birch's child and the player's neighbor | Unchanged: Birch's child and rival, now the guest house neighbor. |
| Barry | Player's childhood friend | Guest house neighbor who quickly becomes the rival. |
| Lucas / Dawn | Professor Rowan's assistant | Unchanged. |
| Mothers in Hoenn and Sinnoh | Player's mother | Their few functions are taken over by the host family. |
| Silver | Johto rival who steals a starter from Professor Elm's lab | Rival in both start variants. He steals his starter from the starting region's professor (Professor Oak for a Kanto start) and always picks the one with a type advantage over the player's starter. |
| Blue | Viridian City Gym Leader | For a Kanto start, also a mentor: he tests the player early on Route 22 (a FireRed homage) and is the eighth Kanto Gym Leader. |

### Kanto

HG/SS Kanto has almost no story of its own. It gets a new one that brings FireRed set pieces into the HG/SS present, three years after FireRed.

- **FireRed set pieces:** Team Rocket at Mt. Moon, the Rocket Hideout below the Celadon City Game Corner, and the takeover of Silph Co.
- **HG/SS events:** The existing Kanto events, such as the Power Plant and Snorlax, stay.
- **Dropped:** The Pokémon Tower arc, because the tower has become the Lavender Radio Tower.
- **Rocket story:** It spans Johto and Kanto, and the opponents are the Rocket executives from HG/SS:
  - **Kanto first:** After Silph Co., the executives flee to Johto and prepare the Radio Tower takeover.
  - **Johto first:** After the Radio Tower, Team Rocket disbands. A group in Kanto refuses to accept that. FireRed has a precedent: the Rocket Warehouse on the Sevii Islands after Giovanni's retreat.
  - **Interleaved order:** Whichever climax comes first, Silph Co. or the Radio Tower, decides the variant. All earlier Rocket events use neutral dialogue that works in either order, so a single story state is enough instead of many combinations.
- **Gym order:** It stays open, as in HG/SS, since the Gym Leaders scale with T anyway. The natural route and the necessary barriers are described in [Paths and Story Barriers](#paths-and-story-barriers).
- **New maps:** At least the new house in Pallet Town, the Rocket Hideout, and the Silph Co. floors. To our knowledge, the last two are not accessible in HG/SS.

#### Field Actions (Unified GBA Model)

Under [D022](decisions.md#d022-eleven-team-slot-free-unified-field-actions), all eleven field actions across the four regions—**Cut, Fly, Surf, Strength, Flash, Rock Smash, Waterfall, Dive, Whirlpool, Rock Climb, and Defog**—follow one rule: **permanent global acquisition + local regional badge authorization**, usable directly at map interactions **without occupying a party moveslot**. Duplicate regional pickups grant a regular item while advancing local story flags.

| Action | Kanto badge | Location for a Kanto start | Note |
| --- | --- | --- | --- |
| Cut | Cascade Badge | Captain of the S.S. Aqua in Vermilion City | Homage to the S.S. Anne captain in FireRed |
| Fly | Thunder Badge | Route 16 house, as in FireRed | — |
| Surf | Soul Badge | Fuchsia City coast rescue worker (reachable on foot) | FireRed Safari Zone is closed in the HG/SS timeline |
| Strength | Rainbow Badge | Former Safari Zone Warden in Fuchsia City | — |
| Rock Smash | Boulder Badge | Pewter City worker | Early Boulder Badge gate, mirroring Johto's Zephyr Badge |
| Whirlpool | Marsh Badge | Reserved only if a retained Kanto obstacle requires it | Otherwise obtained in Johto (Glacier Badge) |
| Waterfall | Volcano Badge | Seafoam Islands NPC reachable without Waterfall | — |
| Rock Climb | Earth Badge | Professor Oak's lab after 8 Kanto badges | Mt. Silver still requires 16 Indigo badges + Indigo League |

## Travel

- Travel between regions opens after the **fourth badge**. This lets the player build a team from several regions instead of only the starting region's Pokémon.
- **Story framing:** Professor Elm or Professor Oak tells the player about the World Championship. Professors Birch and Rowan are looking for trainers for their Pokédex projects, as in the originals. The player receives a travel pass.
- **Fly** works only within the current region.
- **Field actions** are obtained once globally and usable directly at map interactions without occupying a party moveslot ([D022](decisions.md#d022-eleven-team-slot-free-unified-field-actions)), authorized only by the matching badge of the region the player is currently in. This keeps the original story barriers intact. Duplicate regional pickups (for example, Surf in Hoenn when the player already has it) become plain gifts while still completing local story flags. The Johto/Kanto border area is an exception (see [Rules Against Getting Stuck](#rules-against-getting-stuck)).

### Transfer Points

[D023](decisions.md#d023-original-regional-harbors-and-emergency-guest-house-return) uses the regions' original harbors as their M4 ferry terminals.

| Region | M4 ferry terminal | Later service |
| --- | --- | --- |
| Johto | Olivine Harbor | Magnet Train (Goldenrod City ↔ Saffron City) in M4.3 |
| Kanto | Pallet Town pier during the transition | Vermilion Harbor replaces Pallet in M4.3 |
| Hoenn | Slateport City Harbor | Mr. Briney serves the local Route 104, Dewford, and Slateport route |
| Sinnoh | Sandgem Town beach pier (Route 219) during the transition | Canalave Harbor replaces Route 219 in M4.4 |

A crossing ends at the target region's prologue or guest house until its ferry terminal is discovered. Future crossings dock at the terminal. A guest-house host heals the party and offers emergency passage directly home until the local terminal is discovered. This passage uses the home terminal if reached and the home town otherwise. The host then switches to healing and directions to the local ferry.

## Paths and Story Barriers

### Basic Principle

Every region is first entered through its story start, in the prologue. The path within a region is therefore the same, whether it is the starting region or a guest region. Only the home or guest house, the place of Silver's theft, and some dialogue differ, so both starts use the same paths.

### Rules Against Getting Stuck

1. **Story triggers count the badges of their own region.** For example, the Radio Tower takeover after the seventh badge counts Johto badges only, and Norman's four-badge rule counts Hoenn badges only. The total number of badges only matters for T.
2. **Guest houses offer emergency passage home** before the local ferry terminal is discovered (see [Transfer Points](#transfer-points)).
3. **Ferry arrivals use the reached terminal or the regional prologue.** Regional badges and story flags persist across crossings.
4. **Shared border.** The matching badge from either Johto or Kanto works on Routes 26 and 27, the Route 28 link, Tohjo Falls, the Victory Road gatehouse and all three floors, Indigo Plateau (including the Pokémon Center, League rooms and Hall of Fame), and the Mt. Silver summit. Routes 22–25 use Kanto badges. Elsewhere, check the badge for the region where the field move is used.
5. **Badge check:** The badge check before Victory Road accepts eight badges from either Johto or Kanto. Mt. Silver requires all 16 Johto/Kanto badges and the Indigo League victory.
6. **Story chains depend on the story state, not the location.** For example, Mt. Moon unlocks the Rocket Hideout in Kanto, and the Rocket Hideout unlocks Silph Co. This way, the open order in Kanto cannot mix up the chain.

### Johto Path

Johto follows the original HG/SS path: Sudowoodo, the Burned Tower, Surf, the medicine for the Olivine Lighthouse Ampharos, Mahogany Town, and the Radio Tower. Only two adaptations are needed:

- Silver's theft at Professor Elm's lab only happens on a Johto start.
- The Rocket variant depends on which climax comes first (see [Kanto](#kanto)).

### Kanto Path

HG/SS Kanto is open post-game content. For a natural flow, it needs a few barriers.

**Natural route:**

1. Pallet Town
2. Viridian City (Gym still closed)
3. Route 22 (Blue's test)
4. Pewter City (Brock)
5. Mt. Moon (Team Rocket)
6. Cerulean City (Misty)
7. Vermilion City (Lt. Surge, S.S. Aqua)
8. Celadon City (Erika, Rocket Hideout)
9. Open order: Janine, Sabrina with Silph Co., and Blaine
10. Finally Blue in Viridian City

**Barriers and adaptations:**

- **Viridian City Gym:** Opens after seven Kanto badges. This replaces the HG/SS meeting with Blue on Cinnabar Island.
- **Misty:** In HG/SS, she is away on a date at Cerulean Cape at first, and the stolen Machine Part is hidden in her Gym. These events are moved so that she can be challenged early. The Power Plant comes later and then gets the Magnet Train running.
- **Snorlax, Surf to the Seafoam Islands, and Rock Climb at Mt. Silver** stay as in HG/SS.

## Trainer Career

### Johto and Kanto

- The career starts in either **Johto or Kanto**, at the player's choice.
- Johto and Kanto share the **Indigo League**. Eight badges from either Johto or Kanto unlock the first league entry. The remaining eight badges are the follow-up challenge.
- Once the player has beaten the Indigo League and holds all **16 badges** from Johto and Kanto, **Red** becomes available at **Mt. Silver** as the final champion-level opponent.
- Defeating Red completes the **Johto/Kanto qualification**.
- Five optional Johto stories give players reasons to revisit the region after the League. They add two maps, bringing the world to 1,360 maps. None changes the qualification requirements.

### Hoenn and Sinnoh

- In each region, the player must collect all **eight regional badges** and then defeat the regional **League, including its Champion**.
- Defeating the Champion completes that region's qualification.
- Four optional Sinnoh stories add partner battles and repeatable challenges after the League. They use existing maps and two bits of the HZSV v3 quest ledger.

### World Championship

The World Championship opens once all three qualifications are complete:

1. Red defeated (Johto/Kanto)
2. Hoenn Champion defeated
3. Sinnoh Champion defeated

```mermaid
flowchart TD
    S["8 badges from Johto or Kanto"] --> IL[Indigo League]
    S --> O[Remaining 8 Johto/Kanto badges]
    IL --> Red[Red at Mt. Silver]
    O --> Red
    Red --> Q1{{Johto/Kanto qualification}}

    HB[8 Hoenn badges] --> HL[Hoenn League + Champion] --> Q2{{Hoenn qualification}}
    SB[8 Sinnoh badges] --> SL[Sinnoh League + Champion] --> Q3{{Sinnoh qualification}}

    Q1 & Q2 & Q3 --> WC([World Championship])
```

## Pokémon and Levels

- **Persistent team:** All Pokémon are kept permanently and can be freely combined across regions. They keep their levels, moves, and other data at all times.
- **No level resets or caps:** Pokémon levels are never reset and never scaled down for battles.
- **Wild Pokémon:** Wild Pokémon keep the original levels of their respective routes.

## Pokémon and Battle Rules

- **Species:** Gen 1–4 only (National Pokédex 1–493). These are exactly the Pokémon of the four regions. Every additional species would need battle sprites, an icon, a cry, Pokédex data, and an overworld sprite for the companion feature, which HG/SS only has for these 493.
- **Mechanics:** Gen 4 is the basis, including its split into physical and special moves. Gen 4 is an established competitive format with plenty of depth, especially combined with the open Move Tutors, egg moves, and reusable TMs.
- **No Fairy type, no post-Gen-IV abilities, and no modern battle gimmicks.** On `pokeemerald-expansion`, `GEN_LATEST = GEN_4` keeps the Gen IV type chart and battle rules while Mega Evolution, Primal Reversion, Z-Moves, Dynamax, and Terastallization remain disabled ([D021](decisions.md#d021-migrate-to-pokeemerald-expansion-1172-gba-base-option-2a)).
- **Data-only modernizations:** Updated base stats from later generations, expanded level-up, TM, and tutor learnsets, and adjusted values of existing moves. These changes need no new graphics or engine code and leave the type chart untouched.

## Target Level (T)

The **target level T** is the level a Pokémon is expected to have at the player's current progress. It is derived from the player's overall progress across all regions: the total number of badges and the completed qualifications.

### Calculating T

**Historical design.** The table and qualification bonuses below describe the original proposal.
For the current M5 values, see [Target and Story State](progression-rules.md#target-and-story-state).
On Normal, the base target reaches 56 at 24 badges and 66 at 32 badges.
The first two qualifications each add four levels.

| Total badges | Base value of T |
| --- | --- |
| 1 | ~9 |
| 8 | ~37 |
| 16 | ~47 |
| 24 | ~53 |
| 32 | ~57 |

- **Qualifications:** T rises by 2 for each completed qualification (Red, Hoenn Champion, Sinnoh Champion), regardless of the order.
- **World Championship:** Once all three qualifications are complete and the World Championship opens, T is set to about 78 instead. This way, the catch-up bonus and Day Care also help to prepare for the World Championship.

### Uses of T

T is the single reference value for all level-related systems:

- **Opponent scaling:** Opponents are tuned around T.
- **Catch-up bonus:** Bonus EXP applies only below T.
- **EXP damping:** EXP is reduced well above T.
- **Day Care:** Day Care training is fast below T and normal from T onwards.

## Opponent Scaling

- Trainers, Gym Leaders, and key story opponents get tuned teams and levels that match the player's **overall badge and league progress** across all regions.
- A single level curve spans all four regions and leads up to the World Championship.
- **Key opponents** (Gym Leaders, Elite Four, rivals, story bosses) get handcrafted teams for each progress tier. The game picks the variant that matches the player's current progress.
- **Regular trainers** are scaled automatically: their levels follow T, their Pokémon evolve once they reach the evolution level, and their moves follow the level-up learnsets.

### Opponent Levels

**Historical design.** The table and examples below used fixed offsets from T and
a flat Gym cap of 60. See the [M5 difficulty and level caps](progression-rules.md#difficulty)
for the beta-3.6.0 rules and gradual increases at 20–24 badges.

| Opponent | Level |
| --- | --- |
| Regular trainers | T−3 to T |
| Gym Leader ace | T+3, **at most 60** |
| Elite Four | T+7 |
| Champion | T+11 |
| Red | T+15, at most 80 |
| World Championship | Fixed, 80 to 90 in the final (T is about 78 at that point) |

- **Gym Leaders:** The Gym Leader who awards the player's n-th badge uses T at n badges. All other opponents use the current T.
- **Resulting Gym Leader curve:** Without qualifications, the Gym Leader aces are at 12, 40, 50, 56, and 60 for the 1st, 8th, 16th, 24th, and 32nd badge. The curve is steep early on and flattens out later, because each level costs more EXP at higher levels and newly caught Pokémon must be able to catch up.
- **Small qualification steps:** With larger steps per qualification, T would exceed the Gym Leader cap of 60 before the last gyms, and late Gym Leaders would fall below T.
- **Leagues** reach about 72 at most (Champion with 32 badges and two qualifications).
- **Red** stays the strongest regional opponent: about 4 levels above the Champions and 12 above the Gym Leaders. Depending on when he is challenged, he is at about level 62 to 76 (the HG/SS original is 80–88). Because of EXP damping, the team typically sits at about T+3 to T+5. A larger lead would leave a gap that never closes, since Red scales with T.
- The World Championship should be difficult mainly because of its teams, held items, and smarter AI, not only because of levels.

These initial targets informed playtesting.

## Catch-up Mechanics

These mechanics let late-caught, low-level Pokémon catch up without excessive grinding, while existing progress stays intact. They also keep the team from outpacing the level curve.

### Catch-up Bonus

Any Pokémon below T receives bonus EXP from battles, including the Exp. Share. The bonus ends once the Pokémon reaches T. In the Day Care, the catch-up bonus is represented by the steps-per-level rule instead (see [Day Care](#day-care)).

In battle, the bonus depends on the gap to T:

| Gap to T | EXP multiplier |
| --- | --- |
| 15 levels or more | ×3 |
| 5–14 levels | ×2 |
| 1–4 levels | ×1.5 |
| At or above T | ×1 (see [EXP Damping](#exp-damping)) |

### EXP Damping

With trainers from four games and a flat late-game curve, normal EXP alone would push the team past the Gym Leaders. T therefore works in both directions: well above T, battle EXP (including the Exp. Share) is reduced.

| Levels above T | EXP multiplier |
| --- | --- |
| 0–3 | ×1 |
| 4–7 | ×0.5 |
| 8 or more | ×0.25 |

- This is **not a level cap**. Pokémon can still be trained beyond T; it just takes considerably longer. Levels are never scaled down.
- The Gym Leader ace sits at about T+3, exactly where the damping starts, so the team arrives at a gym roughly on par with the ace.
- Each new badge raises T, and EXP flows normally again.
- The exact values must be verified in playtesting.

### Exp. Share

The Exp. Share works as in Gen 6 and later: it shares EXP with the whole party and can be switched on and off. Pokémon that did not take part in the battle receive 50% of the EXP.

### Day Care

- Below T, Day Care training uses a fixed number of **steps per level**, which becomes more efficient as the player progresses. From T onwards, the Day Care grants the normal 1 EXP per step.
- A steps-per-level rule keeps the Day Care useful at high levels, where a fixed EXP multiplier would lose its effect.
- The steps-per-level rule **already represents the catch-up bonus**. The battle EXP multipliers (catch-up bonus and EXP damping) are not applied to Day Care training on top of it.
- If a Pokémon reaches T during Day Care training, it continues at 1 EXP per step.

| Progress stage | Below T | From T onwards |
| --- | --- | --- |
| Before the first league victory | normal (1 EXP per step) | normal |
| After the first league victory | ~200 steps per level | normal |
| From 16 badges | ~120 steps per level | normal |
| From 24 badges | ~80 steps per level | normal |
| From 32 badges | ~50 steps per level | normal |

- Day Care training **protects existing moves**, so learned moves are not overwritten. Moves the Pokémon would have learned are offered through the Move Reminder at pickup.
- **Pending level-up evolutions** take place when the Pokémon is picked up.

## Moves and Team Building

The World Championship is demanding, so players must be able to build truly competitive teams.

- Pokémon never lose their moves automatically.
- **Move Tutors** in all regions can be used any number of times (in Emerald, each tutor teaches only once).
- Move Tutors charge a uniform cost instead of different currencies such as BP or shards.
- Every region has a **Move Reminder**, who also teaches egg moves.
- **TMs are reusable**, as in Gen 5 and later.

## Open Questions

Not all of these need to be settled before the first technical prototype. They are listed in the order in which we want to decide them.

### Before the First Playable Section

1. **Kanto field actions:** Verify Whirlpool necessity in [Field Actions (Unified GBA Model)](#field-actions-unified-gba-model) when importing Kanto routes from `pokefirered`.
2. **First playable section:** Plan the scope of the first playable section, based on the [Paths and Story Barriers](#paths-and-story-barriers) for Johto and Kanto.

### Later

- **Hoenn and Sinnoh paths:** Work out their paths and story barriers by the same [rules](#rules-against-getting-stuck).
- **Difficulty:** Set or Switch battle style? Healing items in trainer battles? Which rules apply throughout the game, and which only in the tournament?
- **World Championship:** Rough venue, participants, and tournament format. The big goal should become tangible early in the game.
- **Legendary Pokémon:** When does the player obtain them, and may they be used in the leagues and the World Championship? This matters for balancing.
- **Shared world:** How do characters acknowledge the titles the player has already earned? A Champion should not get the full beginner tutorial from the next professor.
- **Worldbuilding:** Connecting rules for a shared timeline, the role of the Pokémon League as organizer, and a plausible reason for the player's travels. Partly covered already: the HG/SS present as the common time (three years after FireRed), and the travel pass with the professors' Pokédex projects.

Individual side quests, all trainer teams, and the complete Hoenn map can be created later.

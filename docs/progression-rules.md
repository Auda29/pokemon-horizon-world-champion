# Progression and Battle Rules, Version 1

The beta-3.6.0 Public Beta uses the M5 rules in `engine/gba/horizon_gba_rules.c`.
The [trainer data](../content/rules/trainers.json) records the current values under
`m5`. The top-level interpolation anchors and two-level step belong to the frozen
M2a–M4 profiles.

## Target and Story State

Read the base target from the total number of badges across all four regions.
The first two qualifications each add **4**. Earning all three sets **T to 78** on Normal.
Red, Hoenn and Sinnoh count in any order. The engine recalculates T from the
save each time. It rejects counts outside 0–32 badges or 0–3 qualifications.

| Total badges | Base T in badge order |
| --- | --- |
| 0–8 | 5, 9, 13, 17, 21, 25, 29, 33, 37 |
| 9–16 | 38, 39, 40, 42, 43, 44, 45, 47 |
| 17–24 | 48, 49, 50, 51, 52, 54, 55, 56 |
| 25–32 | 57, 58, 59, 60, 62, 63, 64, 66 |

Regional story and field actions keep their own requirements. Traveling preserves
the levels of the player's team. Ordinary wild encounters keep local levels.

## Difficulty

During a career, open **START → OPTION → SELECT**. Left and Right cycle
through Story, Normal, Hard and Expert. The next battle uses the new setting.
Use the normal in-game Save command to keep it. The base curve above and
the examples below describe **Normal**, including saves from alpha-2.2.0
and earlier.

| Mode | Effective T | First-clear Gym cap at 0–19 / 23+ badges | Rematch cap | Champion cap | Red cap | World Stadium |
| --- | --- | --- | --- | --- | --- | --- |
| Story | base − 3 | 60 / 72 | 76 | 85 | 80 | 77–87 |
| Normal | base | 60 / 72 | 76 | 85 | 80 | 80–90 |
| Hard | base + 4 | 64 / 76 | 80 | 89 | 84 | 84–94 |
| Expert | base + 8 | 68 / 80 | 84 | 93 | 88 | 88–98 |

Count badges already held before previewing the next Gym. At 20–24 badges, the first-clear cap rises by three levels per badge until it reaches the upper limit at 23. The next ace can be below that limit. With two seals on Normal, for example, the ace rises from Lv. 60 at 19 badges to Lv. 68 at 24.

| Badges held | 19 | 20 | 21 | 22 | 23 | 24 |
| --- | --- | --- | --- | --- | --- | --- |
| Story and Normal cap | 60 | 63 | 66 | 69 | 72 | 72 |
| Hard cap | 64 | 67 | 70 | 73 | 76 | 76 |
| Expert cap | 68 | 71 | 74 | 77 | 80 | 80 |
| Normal ace with two seals | 60 | 63 | 65 | 66 | 67 | 68 |

Apply the modifier after qualifications and clamp T to 5–100. A first Gym
battle previews the next badge before applying that modifier. Support offsets
still apply after the ace cap. The Stadium shifts every team member by the
listed modifier. Expert also enables checks for ineffective moves, potential
knockouts and move viability for opposing campaign trainers.

The Trainer Card, Envoy, trainer levels and battle EXP damping use the
difficulty-adjusted target. Legendary encounters retain their individual floors and caps.
Regional Poké Marts and Day Care catch-up use the **base career T** from badges
and qualifications, before applying difficulty. The Linking Cord unlocks in regional
Marts at `T >= 21` (four badges without seals) on every difficulty. The Follower
switch hides the lead Pokémon while leaving story companions and normal
indoor restrictions intact.

Your home starter joins at Lv. 5. A guest starter uses `min(30, max(5, base T − 20))` on all four difficulties. Guest starters arrive unevolved. For example, a Lv. 30 Turtwig can evolve on its next two level gains.

## Mythical encounters

The [seven wild quests](player-guide.md#mythical-quests) scale with your career. Add the bonus to base T including qualifications, then clamp to the tier. Difficulty changes have no effect on the preview or battle level.

| Encounter | Minimum | Bonus | Cap |
| --- | ---: | ---: | ---: |
| Mew, Celebi, Jirachi, Shaymin | 50 | +3 | 82 |
| Darkrai | 60 | +5 | 84 |
| Deoxys | 52 | +6 | 70 |
| Arceus | 80 | +10 | 90 |

At 12 badges with one seal, base T is 46 and Deoxys appears at Lv. 52. With three qualifications, base T is 78 and Arceus appears at Lv. 88 on every difficulty. Only a catch retires a wild encounter. The Manaphy gift records receipt once the Egg enters the party. Breeding with Ditto gives Phione. All 493 species count for full recognition, while the National diploma requires the 484 non-Mythicals.

## Teams at Battle Setup

Regular trainer teams keep their original species/form and size, then apply T and
deterministic offsets 0 to −3, with the last member at T. Before the battle,
unconditional, single-branch level evolutions are resolved repeatedly, at most
three times. Branching, friendship, gender, personality, trade, item, location,
beauty and special-form evolutions are **not guessed**. Use authored species for
those exceptions. Players can use a Linking Cord from League Marts for solo
trade evolutions. Trainer scaling never spends player items.
The final species receives its native last four level-up moves, native ability,
recalculated stats and full HP/PP. Source templates are never rewritten by scaling.

Campaign teams use five tiers starting at 0, 4, 8, 16 and 24 badges.
The [M5 generator](../tools/gba_gen_m5.py) applies roster changes to a copy of
the regional data. Mars and Jupiter keep one signature ace each. Silver and
Lake Verity Barry evolve their counterstarters at the scaled battle level.
Gym aces retain their signature moves. Boss move checks ensure each party
member can attack. From eight badges, League opponents keep the moves and held items assigned to the scaled species. In the Blue and Wallace title defense, Cynthia and Red also change tactics.

| Role | Ace level before support offsets |
| --- | --- |
| Regular trainer | T |
| Gym Leader, badge not yet owned | `min(cap, T(b+1,q)+3)` below 24 badges, then `min(cap, T(b,q)+4)` using the [first-clear cap](#difficulty) |
| Gym rematch, badge already owned | `min(76, T(b,q)+3)` |
| Elite Four | T+7 |
| Regional Champion | `min(85,T+11)` |
| Red | `min(80,T+15)` |
| Rival / story boss | T+2 |
| World Stadium | Fixed teams at levels 80–90 |

Regional support members are 0–3 levels below that ace, bounded below by level 1. Thus the
1st/8th/16th/24th/32nd new Gym aces are 12/40/50/59/68 without qualifications.
From 24 badges, the preview adds just one level to T before the Gym bonus. On Normal, with 24 badges the next
Gym ace is Lv. 60 with no seals and Lv. 68 with two. At 31 badges those
levels are 68 and 72. With two seals the immediate rematch reaches Lv. 76.
The earlier alpha-2.2.0 had a flat Lv. 60 first-clear ceiling.

Link, Frontier, first-battle and catching tutorials, Safari and Pal Park battles are
excluded. Hoenn's Route 103 rival battle scales to T+2, including for visiting
trainers. Allied trainers and every player-owned party are excluded. All 32 Gym
Leaders can train a team for the Stadium through repeat battles.

| Badges | Qualifications | T | Gym rematch | Elite Four | Regional Champion | Mt. Silver Red |
| --- | --- | --- | --- | --- | --- | --- |
| 16 | 0 | 47 | 50 | 54 | 58 | 62 |
| 24 | 1 | 60 | 63 | 67 | 71 | 75 |
| 32 | 2 | 74 | 76 | 81 | 85 | 80 |
| 32 | 3 | 78 | 76 | 85 | 85 | 80 |

### Optional Johto stories

<details class="spoilers">
<summary>Postgame battles and gift conditions (spoilers)</summary>

The Dragon’s Den tag battle requires the Rising Badge, a Victory Road win against Silver and an Indigo League victory. Choose three healthy Pokémon. A win unlocks unlimited Silver rematches at Indigo Plateau.

At the Ilex Forest Shrine, Celebi in the party takes priority until Giovanni falls. Bring Pichu without Celebi or return after that victory to receive Spiky-eared Pichu. Take Arceus to the Ruins of Alph and then to Cynthia for a single Lv. 1 choice on the Mystri Stage. Both gifts can go to the PC. If storage is full, the choice remains open.

</details>

### Optional Sinnoh stories

<details class="spoilers">
<summary>Spoilers · Four Sinnoh postgame stories (Platinum)</summary>

After Cynthia, the Snowpoint ferry opens the Battle Zone. These optional events grant no Stadium qualification. Both 2v2 battles require three fit Pokémon. Cancelling leaves the event open and a loss heals the team for another attempt.

- **Fight Area.** Team up with Barry against Flint and Volkner. Only a victory records bit 19.
- **Survival Area.** Bit 19 moves Barry here and unlocks repeatable six-Pokémon rematches.
- **Stark Mountain.** Join Buck against Mars and Jupiter of Team Galactic. Looker arrests Charon after the win, setting bit 20. Return the Magma Stone via Buck at the Battleground to awaken Heatran. If the stone was already returned, an uncaught Heatran appears immediately after the arrest. A prior catch stays recorded.
- **Survival Area Battleground.** The five Stat Trainers offer repeatable battles. Cheryl, Riley, Mira and Marley are available independently of Barry. Buck joins them once he has the stone and offers battles after returning it.

</details>

### Johto Wings

Ho-Oh and Lugia both have a Lv. 45 floor. Neither encounter requires catching the other.

After Goldenrod Radio Tower, the Ecruteak sage gives the Rainbow Wing.
Ho-Oh on Tin Tower's roof uses `min(80, max(45, T+6))`. The sage also gives
the Silver Wing once the player has won the Indigo League. Lugia in the Whirl
Islands uses `min(70, max(45, base T + 5))`. The Wings are permanent event flags.
The chamber checks the Silver Wing directly, including on earlier saves.

The Johto Beasts use `min(50, max(28, base T + 5))` regardless of difficulty. In Kanto, Mewtwo uses `min(70, max(53, base T + 6))`. The 16-badge gate makes Lv. 53 the earliest encounter without seals. Both Mewtwo and Lugia ignore difficulty modifiers, including on retries.

## Battle EXP

When you visit a region, its professor explains how to toggle Exp. Share in the Bag and gives directions to the local source if you still need it.

Use the native enemy base yield: `floor(baseYield * enemyLevel / 7)`.
Each healthy participant receives the full base; there is no participant-count
division. With party EXP Share on, each healthy nonparticipant receives half,
rounded down. Participants do not receive that half a second time. Holding the
old EXP Share no longer creates a separate distribution pool.

Apply native bonuses in this order, rounding down after each: Lucky Egg ×1.5,
trainer battle ×1.5, then foreign ownership ×1.5 or ×1.7 for a different language.
Own-language Pokémon with the player's ownership data get no trade bonus.
Then spend that raw award using the recipient's level relative to the current T:

| Recipient level | Multiplier |
| --- | --- |
| At least 15 below T | ×3 |
| 5–14 below T | ×2 |
| 1–4 below T | ×1.5 |
| T through T+3 | ×1 |
| T+4 through T+7 | ×0.5 |
| T+8 or above | ×0.25 |

Recompute the multiplier at **every level boundary within one award**. A large
gain cannot retain ×3 after passing T. Arithmetic uses exact integer budget units:
one raw EXP is twelve units; one awarded EXP costs 4/6/8/12/24/48 units. Remaining
units carry into the next level within this award and are discarded at the end.
A positive raw award grants at least one EXP below level 100. Stop at the native
species' level-100 cumulative EXP; excess is discarded. Eggs, fainted Pokémon and
level 100 receive zero. Native learning/evolution and EXP-bar tasks remain in use.
This is damping, not a cap below 100. Native EV awards follow eligible recipients.

Use **Exp. Share** in the Bag or toggle **Exp. Share All** in Career Options.
Both controls change the same setting without consuming the item. Sharing defaults
to OFF. Byte 400 of the **1,024-byte GBA HZSV v3** record stores the preference.

The shared gift receipt permanently confirms ownership. Once you receive the gift,
boxing the holder or moving the item to the PC leaves sharing available. On a save
without the receipt, the Bag or a party-held copy also proves ownership. Only on
those saves does moving every copy out of the Bag and party suspend sharing and
show LOCKED in Career Options. The preference is preserved.

The global progression fields use zero-based offsets from the start of HZSV.

| Bytes | Saved value |
|---|---|
| 400 | Exp. Share switch (0 off, 1 on) |
| 401–402 | Day Care walking credit, one byte per slot |
| 403 | Breeding phase in the 256-step cycle |
| 404–405 | Field action mask, 11 actions in a little-endian word |
| 406 | Bits 0–1 store Normal (0), Story (1), Hard (2) or Expert (3). Bit 2 hides the follower. Zero means Normal and follower ON. |

Guest professors explain the Bag switch and point trainers without the gift to
Route 15's west gate upstairs, Mr. Pokémon on Route 30 after the Lake of Rage
event or four Johto badges, Mr. Stone on Devon Corp. 3F after delivering the letter to Steven, or Route 206's south gate.

## Daycare and Move Protection

Daycare is separate from battle EXP: no trainer, item, traded, catch-up or damping
multipliers are applied. Below T it grants one next-level threshold per exact
period; at or above T it grants one EXP per walking step. Periods are 200 after a
league victory, 120 at 16 badges, 80 at 24, and 50 at 32. Before any of those
milestones, every step grants one EXP. A Hoenn or Indigo League win or any completed
qualification counts as a League victory. Higher badge milestones take precedence.

Each occupied slot earns credit toward the current period. At the threshold,
the Pokémon gains just enough EXP to level up and its credit resets. At T,
fractional credit clears. A shorter period can let saved credit mature on the
next step. Credits move with their slots and reset on deposit or withdrawal.
The native `DaycareMon.steps` counter holds earned EXP so previews, pickup
levels and fees agree.

Breeding uses the separate phase byte to check compatibility every 256 walking
steps. Egg cycles and hatching also follow walking steps, regardless of EXP.

Pickup recalculates level/stats without learning or deleting moves. After the
complete native conversation, payment and window cleanup, a queued task offers
the native cancellable level-up evolution for the retrieved Pokémon, respecting
native conditions and Everstone. It then opens an optional, cancellable Move
Reminder: eligible missing native level-up moves and base-family egg moves are
deduplicated and offered; replacements require the player's normal choice. No
protected slot is overwritten by daycare. Evolution-specific moves likewise use
the native prompts. Use the Linking Cord or the required evolution item
separately after withdrawal. The queue resolves still-present Pokémon
by personality plus a digest of their boxed data, prefers their original slots,
handles multiple retrievals and ignores deposited/changed entries. It never
opens a second application while the daycare conversation owns its windows. The
field is restored and explicitly faded in after the reminder closes.

## Shop prices and PC release

The [shop price table](player-guide.md#shopping) sets standard and rare stones at ₽3,000 and ₽5,000. The Linking Cord and earlier trade items cost ₽6,000, including the Prism Scale. The seven advanced evolution items cost ₽8,000. Incenses cost ₽9,600. Department store TMs cost ₽6,000 or ₽12,000. Marts pay half the purchase price. Only the ten repeatably sold TMs bypass the reusable machine sale restriction. The seven fossils and Odd Keystone retain their sale and disposal protection.

When a family still has an uncaught National Pokédex entry, the PC blocks release of its last member. This covers the 12 starter families, seven fossil families and the Porygon, Riolu, Togepi, Tyrogue, Beldum, Drifloon and Eevee lines, including every Hitmon branch. A second member or Egg in any party, box or Day Care slot satisfies this check. Completing the family also clears the restriction. Aerodactyl is a family of one, so reviving it immediately clears that restriction. The PC checks cursor-held Pokémon even after they leave their original slot. A separate rule protects the last Manaphy until Phione is registered as caught. A Phione Egg cannot replace Manaphy. Native party, Egg, mail and required move checks still apply. The six NPC trades request wild species outside these families.

## Reusable Machines and Scope

TMs and HMs are reusable. Teaching still requires ownership, compatibility
and a move-slot choice when all four slots are full. The World Stadium lobby
offers a free Move Reminder and tutors that charge ₽4,000 per move.

## Reproduction and Checks

Run `make check` for the portable M5 and frozen rule matrices. After a clean M5
build, run `tools/gba_m172_verify.py` with `--bundle` and `--out`. To test a save
with the original Silver Wing, pass a build bundle from before the Indigo
League requirement as `--previous`.

For the current GBA checks, run the focused rules suite with
`python3 -m unittest tests/test_gba_rules.py`. It uses synthetic inputs.

The archived DS rules also mapped the anonymous PASSERBY encounter (class 119)
to the Silver archetype (class 23). That lookup applied the T+2 role and native
counterstarter policy while preserving the original trainer name and sprite.

# Shigeki (gex list): what the simulator found, and how

All numbers are from the goldfish simulator in this repository: no opponents, no interaction, a game ends on the
turn an infinite mana loop can start. "Turns" = the mean of that turn; negative = faster. Interaction, protection,
fogs and win-cons are worth exactly 0 here, so they were held fixed and only priced. Dashboard with every chart:
https://claude.ai/artifact/HVXTD12FPrBJxeXW7GtPmy (private until shared).

## Result

| List (Monte Carlo pilot, 4,000 games, same seeds) | mean turn |
|---|---|
| Starting list | 5.531 |
| − Mole Man, Winding Way, Midnight Tilling, Something Worth Saving, Explore; + Shared Summons, Time of Need, Overgrowth, 2 Forest | 5.402 |
| v3: + Skateboard − Molt Tender | 5.359 |
| **v4 (now `decklist_gex.txt`): + Rofellos's Gift − Road of Return** | **5.354** |
| v4 with Road of Return in the Reap slot (pods without black permanents) | 5.335 |

About 0.18 turns faster with the best pilot (planner pilot 5.821 → 5.621, rule pilot 6.413 → 6.153, same seeds).

## Findings

1. **Self-mill: cut everything but Malevolent Rumble.** Past one or two dedicated mill cards, each costs about
   0.01–0.02 turns against a Forest (planner curve: 1 card ±0, 3 cards +0.024, 5 cards +0.053). Shigeki's own spin
   mills three a turn, and the mill regrowths (Grapple, Say Its Name) dig too. Rumble is the exception: its Spawn
   pays a mana back. Shriekhorn stays as a win-con (its speed cost is about 0.01, within noise). This is the one clear
   disagreement with Goldwyn's primer (12+).
2. **More tutors: the strongest lever.** Each tutor below 9 costs a lot (6: +0.112, 7: +0.068, 8: +0.021) and 10–11
   are still slightly faster (−0.009, −0.023). A creature tutor is also a haste piece (Shang-Chi) and finds
   Llanowar Druid or Keeper. v4 runs 10. Green Sun's Zenith, Natural Order and Finale of Devastation were the best
   cards from outside the deck (+0.035 to +0.05 turns against a Forest), better per euro than any fast mana.
3. **Haste: 4–6** (3 costs +0.030; a 7th, Surrak, +0.041). Skateboard is the cheapest addition.
4. **1-mana ramp: 9–13 is flat**, so 12 is fine; below 8 it costs (5: +0.103). The pilot mulligans for a turn-1
   ramp piece, which is why turn-1 ramp shows up in 88% of games, not the 66% the hypergeometric gives.
   Molt Tender and Rift Sower are the weakest (tied); Molt went.
5. **Bigger ramp: 2–5, and the kind matters.** Auras that make a Forest tap for more (Overgrowth, Market Festival,
   Wild Growth, Utopia Sprawl) beat land-fetch ramp (Far Wanderings, Harrow, Sakura-Tribe Elder: 0.02–0.03 worse
   than a Forest), because Early Harvest, Rude Awakening, Llanowar Druid and Keeper all scale with Forests.
6. **Regrowth: 9 or more** (8: +0.039, 7: +0.088). **Rofellos's Gift** is the cheapest Shigeki regrowth ({G}): the
   Early Harvest loop goes infinite from 11 Forests with it, 12 with Regrowth. In place of Road of Return or
   Evolution Charm: −0.008 / −0.009 turns (planner).
7. **Lands: a wide plateau.** Fewer than about 37 Forests costs; 37–42 is flat. Three lands in the first seven is the
   fastest opener (mean 5.56); one land or six are the slowest.
8. **Flex slot (Reap):** with two black permanents in the pod Reap is worth −0.069, with one −0.043; with none, Road
   of Return (−0.027), Wildwood Rebirth (−0.026) and Survivors' Bond (−0.025) are all clearly better than a dead
   Reap. Road's commander mode isn't modelled, which favours it further.
9. **How v4 wins:** 77% of wins are frankenstein lines (extra regrowths re-buy an untapper); Llanowar Druid is in
   about 80% of winning loops and alone in 61%. A tutor found a piece in the winning turn in 46% of games.
   The best opening-hand cards: Sol Ring (−0.27 turns when in the first seven), Keeper (−0.20), Joraga, Celestial
   Reunion, Shared Summons, Arbor Elf.
10. **What every interaction slot costs:** about 0.03 turns against a Forest, so a dozen of them cost roughly 0.4
    turns. That is the price of playing against people, and the simulator can't say if it is worth it.

## After v4: weak cards, and how much mill to keep

Every modelled green or colorless card was measured against a Forest in v4 (`tools/best_in_class.py`,
`data/best_in_class.json`). v4 already runs the best in class almost everywhere; the strongest card not in it is
Heartbeat of Spring (+0.030 against a Forest, planner), which also ramps the opponents.

Five cards measured below a Forest on both pilots: Rift Sower, Boreal Druid, Far Wanderings (always cast at
threshold by the pilots, but threshold comes on turn 4-5, and it is dead in an opening hand), Ominous Cemetery and
Trenchpost. Worldly Tutor was neutral (planner +0.010, Monte Carlo −0.013) and stays.

| v4 with the five cut (same seeds) | dedicated mill | Forests | planner (12k) | Monte Carlo (4k) |
|---|---|---|---|---|
| + 5 Forests | 2 | 42 | −0.070 ± 0.021 | −0.072 ± 0.033 |
| v5a: + Midnight Tilling, Something Worth Saving, Dredger's Insight, 2 Forests | 5 | 39 | −0.045 ± 0.021 | −0.037 ± 0.033 |
| v5b: v5a with Winding Way for a Forest | 6 | 38 | −0.010 ± 0.021 | −0.068 ± 0.032 |

Self-mill costs about 0.01–0.02 turns a card in a goldfish, about what each weak card cost, and buys what the
goldfish can't see: digging for answers and rebuilding after Shigeki is removed. Putting it in the weak cards' slots
keeps the list at least as fast as v4 (`decklist_gex_v5a.txt`, `decklist_gex_v5b.txt`).

## v5: the paper list (the main list since 2026-12-07)

The owner kept more self-mill for agency and resilience (finding answers, rebuilding after Shigeki is removed),
which the goldfish can't value. Starting from the paper list (the original list − Explore, Trenchpost, Molt Tender
+ Forest, Shared Summons, Overgrowth; 36 Forests, 5 mill + Shriekhorn), v5 = − Far Wanderings, Return of the Mole Man
+ Skateboard, Time of Need, and Rofellos's Gift over Road of Return.

| (same seeds) | planner (12k) | Monte Carlo (4k) |
|---|---|---|
| Paper list | 5.708 | 5.415 |
| **v5** | **5.660 (−0.048 ± 0.022)** | **5.389 (−0.026 ± 0.033)** |
| v4 (2 mill, 37 Forests) | 5.636 (−0.073) | 5.367 (−0.048) |

v5 keeps 12 one-mana ramp and four mill cards plus Shriekhorn, for about 0.02 turns against v4: roughly the price
measured for three extra mill cards. Options measured on the way: cutting Overgrowth for Skateboard and Time of Need
gains nothing (Overgrowth is the best bigger ramp); Time of Need alone for Far Wanderings −0.011 / −0.014;
Return of the Mole Man → Dredger's Insight is the best upgrade inside the mill slots (about −0.027, planner).

## v7 (main list since 2026-12-22)

v6 with Sol Ring cut for Search for Tomorrow: a choice to tone the deck down, not an upgrade. Same shuffles, turns
added: rule +0.047 ± 0.005 (40k), planner +0.041 ± 0.009 (6k), Monte Carlo +0.040 ± 0.015 (2k, rule mulligans).
Infinite by turn 4 drops from 6.8% to 5.6% (that Monte Carlo run). Molt Tender in the slot costs about twice as much
(+0.070 / +0.082 / +0.088).

## v6 (main list 2026-12-08 to 2026-12-22)

v5 with Time of Need cut for a 37th Forest (plenty of tutors; Time of Need only finds Shang-Chi or Dosan). Same
seeds: planner 5.660 → 5.644 (−0.016 ± 0.022), Monte Carlo 5.389 → 5.379 (−0.010 ± 0.032): as fast or a hair faster.

## How we got there

1. **Engine fixes and new card models** (see README, "Changes in this fork"): Emerald Medallion and other support
   permanents were valued as blanks; multi-target regrowths used only one slot; Rofellos's Gift was invisible to the
   combo solver; Bala Ged was never played as a land; Thousand-Year Elixir's untap, Wrenn and Seven and about 30
   other cards were added. Each fix was measured on fixed seeds and kept only if it held up.
2. **Paired comparisons.** Every comparison replays the same shuffled games (common random numbers), so a 0.01-turn
   difference is measurable in 10–60k games.
3. **Three pilots.** The rule pilot is fast and was used to explore; the 2-turn planner and the Monte Carlo pilot
   (rollouts at each decision) confirm. Lesson learned: the rule pilot exaggerates composition effects about
   twofold (planner ≈ 2.3 + 0.54 × rule over 51 decks), and it first suggested cutting ramp and the Elixir; the
   planner showed both are fine.
4. **Card values and swaps.** Each card replaced by a Forest or a blank (`tools/card_value.py`); candidates from the
   maybeboard and outside the deck dropped into a slot (`tools/swaps.py`).
5. **Composition.** A greedy search over Goldwyn's categories (`tools/categories.py`), then a design of experiments:
   801 random decks with a fitted response surface (`tools/doe.py`, R² 0.99), and finally one-factor curves around
   the optimum with the planner, 6,000 games per point (`tools/doe_curves.py`).
6. **Specific questions**, each run with all three pilots on the user's list: Molt vs Rift Sower vs Skateboard,
   Rofellos's Gift against every regrowth, the Reap slot by pod, Shriekhorn's speed cost.
7. **Opening hands and win types** from 40,000 recorded planner games (`tools/hand_stats.py`, `tools/dash_data.py`).

## Limits

- A goldfish: no removal, counters, stax or combat. Dorks are worth less in real games (sweepers), which only
  strengthens the case for Forests over weak ramp.
- Not valued: interaction, protection (Dosan, Veil, Halfling's uncounterable spells), win-cons (Shriekhorn),
  Survivors' Bond's two-for-one, Road of Return's commander mode, Wildwood's instant speed.
- The pilots are good but not perfect players; the Monte Carlo pilot is the best and the slowest.
- Each planner curve point is ±0.02 turns, so "flat" means within about 0.02.

## v6: where a 38th Forest comes from, and what's missing (2026-12-08)

Every card against a Forest in its slot, rule pilot, 20k paired games, goldfish / casual / high pods (a card with no
effect on speed scores about -0.045 / -0.07 / -0.07). Weakest non-interaction cards in all three: Rift Sower -0.030 /
-0.046 / -0.049, Shriekhorn -0.026 / -0.055 / -0.066 (kept as a win condition), Delighted Halfling -0.021 / -0.044 /
-0.057 (kept by choice), Winding Way -0.025 / -0.053 / -0.034, Boreal Druid -0.022 / -0.050 / -0.035. One-mana dorks
lose value against a Forest once opponents wipe the board. Defensive cards against that baseline: Elephant Grass
-0.026 and Glacial Chasm -0.032 in casual (about +0.04 better than a dead card), Veil -0.017 / Beast Within -0.022 in
high.

Planner, 6k paired (goldfish / casual): -Rift Sower +Forest -0.024 / -0.028, -Winding Way +Forest -0.016 / -0.023,
-Boreal Druid +Forest -0.014 / -0.030 (none significant alone; same direction as the rule pilot), -Rift Sower
+Green Sun's Zenith -0.059 (significant) / -0.045. From best_in_class: Green Sun's Zenith (+0.022 rule / +0.035
planner) and Heartbeat of Spring (+0.042 / +0.030; symmetric: opponents' ramp isn't modelled) are the positive
cards not in the list; Natural Order +0.012 / +0.025.

Lightning rod (Aftermath Analyst for Elephant Grass): opponents preferring to kill it (fear 95 vs 5) is worth
-0.02 turns, holding removal or not; Elephant Grass itself was worth 2-3 points of combat deaths.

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

## Generic cards: what the deck wants when the card pool is no limit (`tools/generic.py`)

The four combo pieces stay real; everything else is one made-up card per category, in unlimited copies, and Forests
fill the rest. 1-mana ramp = a {G} aura that adds one mana to a land (Wild Growth) or a {G} mana creature; 2-mana
ramp = {1}{G} for an untapped Forest (Nature's Lore); 3-mana ramp = a {2}{G} aura that adds two (Overgrowth);
regrowth = {1}{G}, any card; tutor = {1}{G}, a creature to hand; haste = a {1} equipment with equip {1}; mill =
{1}{G}, mill four and take a permanent. Interaction slots are blanks. The generic Regrowth and mana creature price
exactly like the real Regrowth and Llanowar Elves (+0.008 each against a Forest), so the made-up cards play as real
ones do.

Mean turns are the planner pilot's, 8,000 games on the same seeds. "Counts from" says which pilot searched for
the counts: the planner's are the ones to trust (point 7).

| deck | Forest | 1-mana ramp | 2-mana | 3-mana | regrowth | tutor | haste | mill | interaction | counts from | mean turn |
|---|---|---|---|---|---|---|---|---|---|---|---|
| v4, real cards | 40 lands | 11 | 2 | 2 | 10 | 10 | 5 | 2 | 13 | | 5.626 |
| v4 with every card made generic | 40 | 11 creatures | 2 | 2 | 10 | 10 | 5 | 2 | 13 | | 5.819 |
| **fastest, 13 interaction slots** | 36 | 14 auras | 0 | 0 | 12 | 10 | 10 | 0 | 13 | planner | **5.418** |
| **fastest, no interaction** | 38 | 20 auras | 2 | 0 | 13 | 11 | 11 | 0 | 0 | planner | **4.993** |
| **fastest with the real supply** (point 8) | 40 | 7 creatures + Wild Growth, Utopia Sprawl, Sol Ring | 0 | Overgrowth | 13 | 13 | 4 + Shang-Chi | 0 | 13 | planner | **5.366** |
| v4's counts with the real supply | 41 | 8 creatures + the same three | 2 | Overgrowth | 10 | 10 | 4 + Shang-Chi | 2 | 13 | | 5.483 |
| 13 slots, mana creatures for auras | 42 | 10 creatures | 0 | 0 | 10 | 11 | 9 | 0 | 13 | rule | 5.621 |
| 13 slots, tutors at {2}{G} | 38 | 14 auras | 0 | 6 | 10 | 6 | 8 | 0 | 13 | rule | 5.612 |
| 13 slots, plus Sol Ring and Shang-Chi | 40 | 12 auras | 0 | 0 | 10 | 12 | 6 | 0 | 13 | rule | 5.237 |

With the Monte Carlo pilot (2,000 games, same seeds): v4 5.376, its generic twin 5.654 (+0.278 ± 0.053), the
13-slot optimum 5.309 (−0.067 ± 0.049 against v4), the no-interaction optimum 4.881 (−0.495 ± 0.045).

1. **The shape is the same with or without interaction: about 37 Forests, 12–13 regrowths, 10–11 tutors, 10–11
   haste pieces, no mill, almost no 2–3 mana ramp.** The 13 slots freed by dropping interaction go mostly to 1-mana
   ramp (14 → 20). They are worth 0.43 turns together, 0.033 each: the price point 10 above gives.
2. **A 1-mana aura beats a 1-mana creature by about 0.013 turns a card**, with no sign of levelling off (rule pilot:
   all ten creatures as auras −0.135 ± 0.005). The aura makes mana the turn it lands on an untapped Forest and is
   untapped again by Early Harvest, Rude Awakening and Llanowar Druid. **But only two exist at one mana (Wild
   Growth, Utopia Sprawl), and v4 runs both.** The dearer ones do not carry the effect: in v4, against a Forest
   (planner, 8,000 games), a {1}{G} aura adding one (Fertile Ground, Shimmerwilds Growth, Wolfwillow Haven) is
   +0.006 ± 0.007, a second Overgrowth −0.005 ± 0.007, a {3}{G} aura adding two (Dawn's Reflection, Market
   Festival) +0.013 ± 0.007. Ordeal of Nylea enchants a creature and fetches its lands only after three attacks.
3. **Without Shang-Chi the deck wants 9–11 haste equipment.** One is enough once it is on the battlefield; the
   count is about drawing it early, and tutors cannot find equipment. v4 gets there with Shang-Chi, which every
   creature tutor finds: with Shang-Chi in the generic deck the optimum drops to 6 haste pieces and rises to 12
   tutors. In the 13-slot deck, 5 pieces instead of 8 costs +0.220 ± 0.023 (planner).
4. **What a mana is worth (rule pilot, a whole category repriced):** a regrowth at {G} instead of {1}{G} saves
   about 0.01 turns a card, and at {2}{G} costs as much. A tutor at {2}{G} costs 0.02–0.03 a card, and the fastest
   deck then runs 6 of them, not 10, with six 3-mana auras in their place. A {2} equipment with equip {0}
   (Lightning Greaves) is about 0.005 a card better than {1} with equip {1}; {2} with equip {1} (Swiftfoot Boots)
   about 0.015 worse.
5. **The combo pieces are the binding constraint, and there are no more of them.** One card against a Forest in the
   13-slot deck (rule pilot): a second Early Harvest −0.078, a second Llanowar Druid −0.044, a second Keeper
   −0.036; no category card there does better than −0.011. No such second copies exist (Early Harvest, Rude
   Awakening, Llanowar Druid and Keeper are the whole pool), so these are prices of *reaching* a piece, not cards
   to add. Early Harvest's is the highest because nothing in the deck searches for it: tutors find creatures only,
   and the two spells come from the draw, the mill and a regrowth. Shang-Chi (−0.064) and Sol Ring (−0.050) are
   the two non-combo cards priced that high, and v4 runs both.
6. **Four real cards carry v4; the rest are worse than their generic stand-ins.** v4 with every card made generic
   is 0.19 turns slower than v4 (planner; 0.28 with the Monte Carlo pilot). Put Sol Ring, Shang-Chi, Wild Growth
   and Utopia Sprawl back and it is 0.34 ± 0.03 faster, which is 0.14 ± 0.03 *ahead* of v4. So v4's other regrowths
   and tutors are together 0.14 turns worse than a plain {1}{G} Regrowth and a {1}{G} "any creature to hand":
   Regrowth itself is the stand-in, and most real tutors are dearer or conditional. A generic optimum is a shape to
   aim for, not a speed to expect.
7. **The two fast pilots disagree on lands.** The rule pilot's search ends at 40–41 Forests with auras, the
   planner's at 36–38; when the planner plays both decks, its own is 0.070 ± 0.021 faster with 13 slots and
   0.026 ± 0.019 with none. The rule pilot also casts a {G} tutor on turn 1 ahead of a mana creature, which makes
   1-mana tutors look worse than 2-mana ones: no real card has that shape, so no rule covers it.

8. **With the real supply, the answer is more regrowths and tutors, not more ramp.** Sol Ring, Shang-Chi, Wild
   Growth and Utopia Sprawl fixed, at most three 2-mana auras and one Overgrowth, 13 interaction slots: the
   planner's optimum is 40 Forest, 7 one-mana creatures, Overgrowth, 13 regrowths, 13 tutors, 4 haste equipment, no
   2-mana aura and no mill (5.366). Against v4's own counts in the same cards that is −1 mana creature, −2 two-mana
   ramp, −2 mill, +3 regrowths, +3 tutors: −0.117 ± 0.017. The catch is quality: those six would have to be as
   good as Regrowth and a 2-mana creature tutor, and the real pool's next six are not (points 2 and 6 of the first
   list; point 4 here prices the difference).
9. **Far Wanderings loses to a Forest even with threshold always on.** In v4, against a Forest in its slot
   (planner, 8,000 games): the real card +0.020 ± 0.007, a version that never has threshold +0.034 (a blank is
   +0.032), a version that always fetches three +0.009 ± 0.007. In recorded v4 games the graveyard reaches seven
   cards by turn 3 in 7% of games, by turn 4 in 60%, by turn 5 in 85–95%; 30% of its turn-4 casts and 80–95% of
   its turn-5 casts have threshold. The lands enter tapped, so a turn-5 cast pays on turn 6, by when 88% of the
   planner's games are over. Threshold timing is half the problem; the other half is three mana on turn 3–4 for
   nothing that turn.

How: a random design over the seven counts with the rule pilot (400 decks × 20,000 games) put the fitted optimum on
the edge of the box and fitted badly (residual four times the noise), so the rule-pilot optima come from a paired
local search instead (every one-card move screened on 20,000 games, the best three confirmed on 60,000 others).
The planner's optima come from a design in a narrower box around those (160 decks × 6,000 games, 12 planner
samples; residual below the noise) and were then confirmed with the full planner.

## Limits

- A goldfish: no removal, counters, stax or combat. Dorks are worth less in real games (sweepers), which only
  strengthens the case for Forests over weak ramp.
- Not valued: interaction, protection (Dosan, Veil, Halfling's uncounterable spells), win-cons (Shriekhorn),
  Survivors' Bond's two-for-one, Road of Return's commander mode, Wildwood's instant speed.
- The pilots are good but not perfect players; the Monte Carlo pilot is the best and the slowest.
- Each planner curve point is ±0.02 turns, so "flat" means within about 0.02.

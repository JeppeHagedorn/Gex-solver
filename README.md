# Shigeki goldfish simulator

Monte Carlo estimate of **the turn this Shigeki deck makes infinite mana**, for comparing decklists.

> **This copy** is a fork of [auxermen/shigeki-solver](https://github.com/auxermen/shigeki-solver) (imported at
> `833e122`), set up for the list in `decklist_gex.txt` (maybeboard: `maybeboard_gex.txt`). What it adds is
> listed under [Changes in this fork](#changes-in-this-fork); the deck analysis is in [FINDINGS.md](FINDINGS.md). Quick start for this list:
>
> ```
> python3 -m shigeki_sim decklist_gex.txt                                   # Monte Carlo pilot
> python3 tools/card_value.py decklist_gex.txt -n 40000                     # turns each card saves (rule pilot)
> python3 tools/swaps.py decklist_gex.txt maybeboard_gex.txt -n 40000       # turns each maybeboard card would save
> python3 tools/ab.py decklist_gex.txt X -n 20000                           # paired A/B of an engine switch (AB=X)
> ```

```
python3 -m shigeki_sim decklist.txt                      # 10,000 games, all CPU cores, Monte Carlo pilot (~1 min)
python3 -m shigeki_sim decklist.txt --no-mc              # rule-based pilot: ~25 s, ~0.25 turns slower
python3 -m shigeki_sim decklist.txt variant.txt -n 50000 # compare lists (first one is the baseline)
python3 -m shigeki_sim decklist.txt --trace 3            # play-by-play of 3 games
python3 tests/test_solver.py                             # combo-math checks from the primer
```

The games are played by the engine in `engine/` (Rust), which is built automatically with `cargo` the first time
anything needs it (install Rust from https://rustup.rs). Python (`shigeki_sim/`) holds the card data, the command
line, the viewer and the tools; they all send their games to the engine.

Step-through viewer (opens a local web page):

```
python3 -m shigeki_sim.viz decklist.txt [variant.txt ...]   # then open http://localhost:8765
python3 -m shigeki_sim.viz decklist.txt --reload            # restarts itself when the code changes
```

* **New game** starts a random game. **Slow game** / **Fast game** keep generating games until one goes infinite on turn ≥ N
  (or never) / ≤ N. By default they try up to 5,000 games (Monte Carlo) or 50,000 (other pilots), so even
  turn-10 games (about 0.1%) turn up; **search up to N games** in the ⚙ options changes that. The seed is shown
  and saved in the URL, so a game can always be reloaded.
* Step through every play, mulligans included: ← → for steps, ↑ ↓ for turns, or click a play in the left column.
  Cards that changed zone in the current step are highlighted. Hover a card to see its rules text and its
  simulator type.
* **Card images** (toggle in the header): cards are shown as Scryfall images, with full-size images on hover.
  The server downloads each image the first time it's needed and caches it in `data/images/` (about 15 KB per
  thumbnail, 100 KB per full-size image). After that the viewer works offline. Uncheck the toggle for compact
  text chips.
* The **Combo check** panel shows why the solver can't combo yet: a missing untapper or Regrowth, or a loop
  that is short by N mana. It also shows the closest loop and where the haste equipment and Keeper are.

The same viewer also runs without a server, at https://auxermen.github.io/shigeki-solver/ (GitHub Pages). There,
the Rust engine is compiled to WebAssembly and plays the games in the browser, so a seed gives the same game as on
the command line. A Monte Carlo game takes well under a second, and **Slow game** uses every core. The site has
Monte Carlo mulligan values for max turns 12 only (calibrating them in a browser is too slow); other settings use
the rule mulligans and say so. A GitHub Action (`.github/workflows/pages.yml`) rebuilds the site on every push to
`master`. To build it yourself (needs `rustup target add wasm32-unknown-unknown`):

```
python3 tools/build_site.py              # every decklist*.txt -> site/
python3 -m http.server -d site 8000      # then open http://localhost:8000
```

Terminal tools:

```
python3 tools/replay.py SEED [--no-mc] [--diag TURN]   # print a viewer game step by step (same seed = same game)
python3 tools/slow_games.py [-n 4000] [--no-mc]         # find games that take 9+ turns and tally why
python3 tools/card_value.py decklist.txt [--pilot rule|plan|mc] [--with Forest]  # turns each card saves
```

Options: `--max-turns 12`, `--seed 1`, `--jobs N`, `--no-mulligan`, `--keeper-early`
(cast Keeper of Progenitus as plain ramp), `--hierarch-connect 1.0`.

The output gives the mean turn with a 95% confidence interval, the median, a per-turn histogram,
which combo lines were used, and how many mulligans were taken. When comparing lists it says
whether each difference is statistically significant. The same seed gives the same games.

## What a game is

* Solo goldfish: no opponents, no interaction. The game ends when an infinite mana loop can be **started this turn**.
* London mulligan with a free first mulligan. The rule pilot's keeps loosely follow the primer's hand advice: 2–5
  lands (Traverse and Analyze count as lands) and at least one 1-mana ramp piece for 7-card hands; any 2–5 lands
  at 6 cards; always keep at 5 (the engine's simplification, not the primer's). The Monte Carlo pilot judges every
  hand against the value of mulliganing again, with no limit (it keeps 96% of 4-card hands).
* You draw on turn 1 (multiplayer rules).
* All mana is floated at the start of main phase 1. There's no reason to hold mana up without opponents.

## How combos are found (`engine/src/solver.rs`)

After every action, the solver checks whether some loop from the primer is mana-positive *and* can be started
from the current state:

* **Untappers:** Early Harvest (basics), Rude Awakening (all lands), Llanowar Druid (forests; needs haste equipment).
* **Regrowths:** each one has its own legal targets (e.g. Peerless Recycling and True Ancestry only return
  permanents, so they can bring back Shigeki or the Druid but not Early Harvest). Call Damage Control,
  Season of Renewal and gifted Peerless Recycling return Shigeki **and** Druid together.
* **Frankenstein lines:** extra Regrowths re-buy an untapper inside the loop, using the primer's rule
  "total produced > total cost".
* **Setup:** Shigeki on the battlefield (activate to return it to hand), in the command zone (needs haste) or in the
  graveyard (needs a Regrowth in hand). Keeper of Progenitus and haste equipment can come from hand, or from the
  graveyard by including them in the first Channel. A Druid already on the battlefield or untappers in hand
  can be used once as rituals. With the land drop unused and no land in hand, a Regrowth in hand can return a land
  from the graveyard to play first.
* **Keeper ordering:** a Keeper cast from hand is assumed to go down before the Forests are tapped. Every Forest
  not needed to pay for it taps for double.
* **Command Zone Channeling (CZC, primer "Key Card Interactions"):** with haste equipment available, the first
  Channel can fetch only some of the loop's untappers (plus haste equipment / Keeper from the graveyard) and send
  Shigeki to the command zone. The untappers resolve, then Shigeki is recast with commander tax, equipped and
  returned to hand, and the normal loop starts. This wins when the board's mana is already tapped and the
  first untap has to come before the full Channel. The primer's example (8 Forests, Ring of Valkas, Keeper and
  Shigeki in hand, Early Harvest + True Ancestry in the graveyard, tax 2) is a test.
* **Setup Channel:** Channel Shigeki to get back a tutor or Keeper (plus a Regrowth and haste equipment if
  needed), then go off with Shigeki in the graveyard and Regrowth it back, or, with haste, send Shigeki to the
  command zone and recast it. For example: Channel for Celestial Reunion + Dryad's Revival + Skateboard,
  Reunion for Llanowar Druid, Revival Shigeki, loop.
* **Tutors:** Traverse (delirium), Analyze the Pollen (evidence) and Celestial Reunion (beholding two Elves
  puts the card onto the battlefield) are tried for Keeper or Druid if that would win this turn. Evidence for
  Analyze can exile anything: the combo check tries several sets, cheapest first (non-combo cards, then mills,
  regrowths, tutors / equipment, untappers, Keeper; keeping a Shigeki regrowth and an untapper if it can).

The first two loop iterations are played out with exact mana, so a combo is only counted when you can actually
pay for it, not just when the steady-state math works.

## Lookahead planner (on by default, `--no-plan` to turn off)

At the start of each main phase, and again after a Shigeki spin that reveals something useful, the pilot
lists setup plans of up to two moves:
- tutor for Keeper or Llanowar Druid (Celestial Reunion beholding two Druids/Elves puts it onto the battlefield)
- Regrowth a tutor, Keeper or haste equipment
- cast Keeper or haste equipment
- cast The Huntsman's Redemption (chapter II tutors Keeper or Druid next turn), ahead of ramp and the spin
- keep Shigeki in hand at end of turn

Each plan, including "no plan", is scored by playing out this turn and the next with the normal pilot over 48
samples of the unknown draws (`--plan-samples`). A win this turn scores 2 and a win next turn scores 1
(`--plan-horizon 2`, the default; 3 is slower and no better on average). A plan is used only if it beats "no plan"
by at least 2 points. (12 samples is 4x faster but about 0.02 turns worse: noisy scores let lucky plans win, e.g.
keeping Shigeki in hand instead of recasting it for next turn's spin.)

When the chosen plan tutors and a self-mill spell in hand leaves the plan exactly the same mana, the pilot casts the
mill first and plans again with what it showed (e.g. Mulch before committing Celestial Reunion). "The same mana"
matters: Keeper put onto the battlefield doubles the Forests whose mana is still unspent.

With the Monte Carlo pilot, a plan to keep Shigeki in hand is checked by rollouts to the end of the game (holding
gives up next turn's spin, whose payoff the 2-turn planner can't see).

Separately, before recasting Shigeki at end of turn, the pilot checks whether next turn's combo only works with
Shigeki still in hand (Channel needs it there), and if so it keeps it.

| Pilot | Mean turn (this list) | 10k games |
|---|---|---|
| `--no-mc --no-plan` | 6.45 | < 1 s |
| `--no-mc` (planner) | 6.03 | ~25 s |
| default (planner + Monte Carlo mulligans/choices) | **~5.81** | ~1 min |

(Times on 8 cores.)

Use `--no-mc --no-plan` for quick screening of many variants, and the default for final comparisons (5k games give about
±0.035 turns).

**`--keeper-combo-only`** (viewer: "Keeper only on combo turn"): Keeper of Progenitus may only enter the battlefield
on the turn you go infinite, as the primer advises at real tables. Tutors then fetch it to hand (Reunion doesn't
behold), and the planner never casts it early. On this list it costs about 0.1 turns (6.43 → 6.54).

## The pilot (`engine/src/game.rs`)

A fixed priority list, roughly following the primer's "Mana Curve" section: Sol Ring, then 1-drop ramp and land
auras, then cast Shigeki, then free Flare / big ramp, then spin Shigeki (activate + recast), then self-mill,
then haste equipment, then a land tutor if you're out of lands, then Regrowth a mill or ramp spell, then
Grapple / Say Its Name (cast as ordinary self-mill whenever there's spare mana), then Huntsman's Redemption,
then extra spins with haste. A land that reaches the hand after the land step (Satyr Wayfinder, Town Greeter, ...)
is played at once if the turn's land drop is unused. Far Wanderings without threshold waits until after this turn's
spin, whose mill may turn threshold on (its lands enter tapped, so nothing is lost). With haste equipment out and
mana to equip and spin a summoning-sick Shigeki but not to recast him, it equips and spins anyway: the mana would be
lost, and the combo starts from Shigeki in hand. A land aura cast after the mana is tapped only adds mana this turn if
the enchanted land's mana is still unspent; Arbor Elf, if its mana is unspent too, untaps the enchanted Forest instead
of a plain one, so a land aura that pays for itself right away is cast before anything else. Self-mill of any kind (mill spells and creatures, Shriekhorn, Grapple / Say Its Name, Molt Tender)
goes before the plays that don't depend on it (land drop, ramp, Joraga, Keeper, equipment, casting Shigeki) when
those plays then happen exactly the same, with the same mana: it shows more cards before anything is committed.
Leveling an untapped Joraga is free this turn (it taps for GG at once). Molt Tender taps for mana (exiling a spare graveyard card) only when that mana lets
the pilot do something more this turn or completes the combo; otherwise it mills at the end of the turn. It holds back mana for
Shigeki when that matters.

**The number measures this deck played by this pilot.** A strong human will be somewhat faster. See also the
Monte Carlo pilot below. Things neither pilot does: Early Harvest or Druid as rituals just to dig (the Monte Carlo pilot does cast an
untapper as a ritual to pay for a bigger Shigeki Channel, which can bring it back), sequencing that plans
turns ahead.

## Monte Carlo pilot (default; `--no-mc` to turn off, `engine/src/search.rs`)

```
python3 -m shigeki_sim decklist.txt -n 5000                 # Monte Carlo mulligans + card choices
python3 -m shigeki_sim decklist.txt --mc-rules-mulligan      # card choices only
```

Some decisions are made by search: the option is applied to a copy of the game, the **unknown library is
reshuffled** (the search can't peek at upcoming draws), and the rest of the game is played by the rule pilot.
This is repeated many times, and the option with the best average turn to infinite wins. Every option is
tested on the same shuffles, and clearly worse options stop being tested early (up to `--mc-rollouts`, default
64, per option).

* **Decisions searched:** keep or mulligan, Channeling Shigeki for value mid-game (back come a Regrowth for
  Shigeki itself, haste equipment so it can spin several times a turn, a tutor / Keeper, and self-mill spells to
  dig with spare mana, Grapple with the Past and Say Its Name included: they also return Shigeki; the rule pilot
  never does this, and the 2-turn planner can't see its payoff), the card to take from Midnight Tilling, Cache Grab, Something Worth
  Saving and Malevolent Rumble, Huntsman's Redemption chapter II, what Grapple with the Past and Say Its Name
  return, Regrowth-for-value targets, and the Traverse / Analyze target when out of lands.
* **Spare mana vs Shigeki:** the rule pilot keeps mana back to spin / recast Shigeki (with haste equipment on the battlefield: to
  cast, equip and spin it). Once per turn, as soon as
  that reserve changes the next play (a step is tried on a copy with and without it), the search picks: keep the
  mana for Shigeki, spend it (Shigeki gets what's left), or spend it and keep Shigeki in hand. Example: with
  Town Greeter in hand, casting it and keeping Shigeki in hand to Channel next turn can beat recasting Shigeki.
  Worth about 0.05 turns on this list (5.94 → 5.89 over the same 10,000 games).
* **Mulligans:** before the first game, each decklist gets a table of what a mulligan to each depth is worth
  (about 10 s the first time, then cached in `data/mulligan_tables.json` until the decklist, options or engine change). A hand is kept if its own rollouts beat the value of the next mulligan.
  After a keep at 6 or 5 cards, every distinct choice of bottom cards is played out from turn 1 and the best is
  bottomed. The rule table ranks Regrowth effects low, but they're often worth more than Shriekhorn or a second
  1-mana dork. Hand values for keep/mulligan still assume the rule table's bottoms, the same as the calibration.
* **Cost:** about 650 rollouts per game, so roughly 100x slower than the planner pilot: about a minute for 10k games
  on 8 cores.
* **Viewer:** "Monte Carlo pilot" is ticked by default (untick for the rule pilot). Each searched decision shows its estimates, e.g.
  `keep ≈ 6.59 vs mulligan ≈ 7.17`, or `Forest 6.41, Keeper 6.88 [rules would pick Keeper]`.

Results on this list, from the same 3,000 games: rules 7.26 → Monte Carlo card choices 7.07 → plus Monte Carlo
mulligans **6.86**. The Monte Carlo pilot mulligans more (keeps the first 7 only about a third of the time, vs ~60% for the rules) and
mostly keeps hands with an untapper in them. Caveats:
* In a real game, mulligans also cost you in the long game and against interaction, so the goldfish value of
  mulliganing is an upper bound.
* Close card choices (estimates within about 0.3 turns) are partly noise.
* The mulligan table decides and values each hand on separate rollouts, so it isn't biased toward mulligans.

## Reading results / caveats

* **Interaction always looks bad.** Beast Within, Lignify, Lizard, Trickster's Elk, Voracious Varmint, Oblivion
  Stone, Wear Down, Scavenging Ooze and Spore Frog do nothing here, except as sacrifice fodder. Swapping them for
  ramp will always "improve" the number. Compare lists with the same amount of interaction.
* Autumn's Veil, Fog and Seedtime do nothing in this opponent-free goldfish. Archdruid's Charm uses its land or
  creature search; Evolution Charm uses its basic-land search or creature regrowth; Nature's Rhythm searches for a
  creature from hand, but its graveyard harmonize ability is not modeled. Creature-tutor choices are limited to
  the setup cards the pilot considers.
* Crop Rotation and Planar Engineering only sacrifice unenchanted lands; the pilot does not currently model which
  auras fall off a sacrificed land.
* Emerald Medallion reduces only the generic portion of green spell costs, including commander tax and X costs,
  not Channel, equip or other activated abilities. Heartbeat of Spring adds one mana per land tap, stacking
  additively with Keeper, not multiplying land-aura bonuses.
* Mesmeric Orb mills for actual untaps, including lands, mana creatures, artifacts, Arbor Elf and land-untap
  spells/abilities. Milling an empty library is harmless; trying to draw from it loses the game.
* Rofellos's Gift reveals other green cards still in hand (including Shigeki there) and returns up to that many
  enchantments, Shigeki from the graveyard first. The Gift itself and cards it returns cannot count toward that
  cast's reveal.
* Shang-Chi grants activation haste, not combat haste. Its mana can pay for Shigeki's activation/Channel or
  Joraga's level-up, never spells, equipment abilities or Pact upkeep.
* Shared Summons finds up to two differently named creatures. Summoner's Pact finds only green creatures and
  requires a separate 2GG payment per cast at the next upkeep, before drawing or playing a land. Unpaid Pacts and
  empty-library draws are losses, counted as turn `max_turns + 1`. With a Pact due, the pilot skips plays that
  would leave the next upkeep unpaid unless they win this turn; mana left over after the payment is lost.
* Win conversion isn't modelled. Infinite mana with this deck's loopers is treated as the win.
* Colorless mana is tracked for Sol Ring, Demolition Field, Boreal Druid and Eldrazi Spawn. "Any color" mana counts as green.
* About 0.1 turns is the smallest difference worth trusting at 20k games. Check the "significant" line.

## Changes in this fork

Viewer:

* **Stats tab**: your list against Goldwyn's (`decklist.txt`): mean turn, spread, turn distribution, how each wins,
  each card's value (blank swap, rule and planner pilots) and lands in the first seven. Data: `tools/board_runs.sh`
  (resumable; hours), then `python3 tools/board_data.py`. The tab warns when a list or the engine changed since.
* **Puzzles stay current**: they record the decklist and engine they were made from, and the site build remakes
  them when either changes. Answers show the solver's step-by-step line.

Card support (oracle text checked on Scryfall):

* **Peerless Recycling draws the opponents out**: cast every round with the gift promised, an opponent draws a card
  each time, so a loop that only breaks even (net 0 mana per round) is a win too, shown as "(draw-out)". Only mana
  is modelled, no win-condition check: a mana-positive loop is assumed to find one. Paired: rule −0.0175 ± 0.0010
  turns (330 faster / 1 slower), planner −0.017 ± 0.003, Monte Carlo −0.011 ± 0.006.

* **Thousand-Year Elixir** (`elixir`): activation haste for creatures, like Shang-Chi without the mana (Shigeki's
  spin, Llanowar Druid). Its `{1},{T}` untap is used once per turn after everything is tapped (`elixir_untap`):
  Arbor Elf again on its best Forest (a Wild Growth / Utopia Sprawl Forest nets +1 or more), a levelled Joraga
  (+1), or a green dork paid with colorless (Sol Ring's mana turned green). Rule −0.0041 ± 0.0005 turns (100k
  paired, 459 faster / 57 slower), planner −0.003 ± 0.002. It also untaps **Shang-Chi** ({1} for 2 more creature-ability
  mana): rule −0.0008 ± 0.0003, planner neutral, Monte Carlo −0.0025 ± 0.0019. **Surrak and Goreclaw** uses the same kind (haste for
  creatures entering after it).
* **Return of the Mole Man** (`mole_man`): every land entering mills two.
* **Chord of Calling** (tutor `chord`, X = the creature's mana value, onto the battlefield; convoke not modelled),
  **Uncage the Menagerie** (`uncage`: up to X creatures with mana value X, e.g. Llanowar Druid + Shang-Chi for 4),
  **Weird Harvest** (`weird`, X = 1 only), **Time of Need** (`legend`: Shang-Chi).
* **Worldly Tutor** (`top_tutor`): cast at the end of the turn with spare mana; the creature is drawn next turn.
  The Monte Carlo pilot's reshuffles keep a known top card in place (`known_top`).
* **Explore** (`cantrip` with `extra_land`), **Winding Way** (mill `take: choice`: names land with no land in hand,
  else creature; always-land and always-creature measured worse), **Aftermath Analyst** (mill only; the sacrifice
  is not modelled).
* **Bala Ged Recovery** (regrowth; played as Bala Ged Sanctuary, tapped, when the land drop would go unused with
  fewer than 6 lands: −0.015 ± 0.002 turns against never, 60k paired; counts as a land for mulligans),
  **Wrenn and Seven** (`wrenn`: 0 puts the lands left in hand onto the battlefield tapped, else +1; −0.053 against
  a Forest: too slow for goldfish speed), **Road of Return** (regrowth of a permanent; the
  commander-to-hand mode and entwine are not modelled), **Pull Through the Weft** (two permanents + up to two
  graveyard lands onto the battlefield), **Verdant Confluence** (three modes: permanents worth a mode, the rest fetch
  basics), plus Revive the Shire, Nature's Spiral, Unnatural Restoration, Survivors' Bond.
* **Delighted Halfling** as a colorless dork (conservative: it makes any color for Shigeki); Strip Mine, Ominous
  Cemetery, Trenchpost, Command Beacon, Eden as colorless lands; **Glacial Chasm** is never played.
* Ramp from the maybeboard: Fertile Ground, Wolfwillow Haven, Shimmerwilds Growth (land auras), Untamed Wilds,
  Shared Roots, Glimpse the Core, Sakura-Tribe Elder (basic fetches), Roots of Wisdom, Dredger's Insight (mills).
* **Rofellos's Gift** is a regrowth of enchantments for {G} (Shigeki is one) that needs another green card in hand.
  It used to be invisible to the combo solver; now it is the cheapest Shigeki regrowth in the loop (Early Harvest
  goes infinite from 11 Forests, Regrowth from 12). In place of Road of Return or Evolution Charm: planner
  −0.008 ± 0.003 / −0.009 ± 0.004 turns.
* Upgrade candidates outside the deck (`outside_candidates.txt`): **Green Sun's Zenith** (tutor `gsz`, X = mana
  value, green creature onto the battlefield, shuffles itself back), **Finale of Devastation** (`finale`; the
  graveyard search and X ≥ 10 not modelled), **Natural Order** (`natural`: sacrifices a green non-combo creature),
  **Chrome Mox** / **Mox Diamond** (`mox`: imprint the hand's least useful green nonland card / discard a spare
  land; tap for green), **Arcane Signet** (green rock), **Ancient Tomb** (land `mana: 2`), **Gemstone Caverns**
  (from the opening hand it begins on the battlefield 3 games in 4, i.e. not the starting player in a 4-pod,
  exiling the least useful card, and taps for green), **Concordant Crossroads** (`elixir` on an enchantment; the
  plain haste for fresh mana creatures is not modelled), **Exploration**, **Azusa**, **Dryad of the Ilysian Grove**
  (`explorer`: extra land drops; Dryad's land types not modelled), **Icetill Explorer** (`explorer` with lands from
  the graveyard and landfall mill 1), **Burgeoning** (three opponents each play a land per round). Not modelled:
  Elvish Spirit Guide, Lotus Petal, Mana Vault, Sylvan Scrying, Survival of the Fittest, Gaea's Cradle.
* Modal double-faced cards use their front face's types (Bala Ged Recovery used to read as a land).
* **Held**: Crop Rotation (cast as ramp it measured −0.006 ± 0.005 turns on the gex list) and Kenrith's
  Transformation are blank, like the other interaction. Reap is blank (no opponents with black permanents).
  Not modelled at all: Krosan Restorer, Restore, Tooth and Nail, Wrenn and Seven, Codex Shredder.

Pilot changes (paired over the same seeds; rule = `--no-mc --no-plan`, planner = `--no-mc`):

* **Support permanents valued**: Emerald Medallion, Thousand-Year Elixir, Shang-Chi, Worldly Tutor and Mole Man
  used to fall through to the default bottom value (bottomed after a mulligan like a blank) and a want score of 1
  (never taken from Midnight Tilling and the like, never a regrowth target); the Monte Carlo rollouts inherit this.
  Gex list: rule −0.051 ± 0.005 (30k games), planner −0.043 ± 0.012 (4k).
* **Multi-target recursion**: Call Damage Control, Season of Renewal, gifted Peerless Recycling, Pull Through the
  Weft and Verdant Confluence used their extra slots only inside the combo; regrowing Shigeki or a value target now
  also returns the best other legal cards (and Pull's lands / Confluence's basics). Gex list: rule −0.013 ± 0.002,
  planner −0.012 ± 0.006; `decklist.txt`: rule −0.014 ± 0.002.
* The `{0}` equip crash (Lightning Greaves) was already fixed upstream at the import.

| `decklist_gex.txt` | mean turn |
|---|---|
| rule, `-n 10000 --seed 1 --no-mc --no-plan` | 6.150 (v7: Search for Tomorrow for Sol Ring; v6 6.101; 6.138 before end-of-turn spare mana; 6.165 before the haste-cast fix; 6.185 before draw-out; v5 6.168; v4 6.153; the starting list 6.413) |
| rule, same, `--protect` | 9.011 (v6 8.993; 9.068 before end-of-turn spare mana) |
| planner, `-n 2000 --seed 1 --no-mc` | 5.652 (v6 5.619; 5.643 before end-of-turn spare mana; 5.652 before the haste-cast fix; 5.671 before draw-out; v5 5.643; v4 5.621; starting list 5.821) |
| Monte Carlo, `-n 2000 --seed 11` | 5.387 (v6 5.322; 5.335 before end-of-turn spare mana; 5.342 before the haste-cast fix; 5.356 before draw-out; 256 mulligan rollouts; 5.361 with 64; v5 5.378; v4 5.378; starting list 5.524) |

Options added here: `--black-permanents N` (Reap returns up to N cards; default 0, Reap is blank) and `--protect`
(a combo only counts with Dosan the Falling Leaf on the battlefield or Veil of Summer in hand; before going off the
pilot casts, tutors or regrows Dosan, or regrows Veil, when the combo still starts after paying for it). Both are
also flags of `tools/card_value.py`, `tools/swaps.py` and `tools/replay.py`. Glacial Chasm is only ever fetched by
Crop Rotation as damage protection, so with no opponents both are held.

## Deck composition (`tools/categories.py`, `decklist_gex_optimized.txt`)

How many of each of Goldwyn's categories makes `decklist_gex.txt` fastest, using cards from the maybeboard.
Interaction, fogs and protection are held fixed: they are worth nothing in a goldfish, so the simulator can only
price them. A move takes the least useful card out of one category and puts the best unused card of another one in.
Every move is screened on 20k games (rule pilot), the best three are re-measured on 60k other games, and a move is
kept only if it saves time beyond its 95% interval. The search ran to a local optimum after 14 moves.

| category | Goldwyn | `decklist_gex.txt` | optimum (owned cards) |
|---|---|---|---|
| lands | ~42 (< 39 is hard) | 38 (35 Forest) | 44 (41 Forest) |
| 1-mana ramp | 10–15 | 12 | 9 (−Birds, Boreal, Halfling, Molt Tender; +Search for Tomorrow) |
| bigger ramp | 5–7 | 4 | 3: Medallion, Overgrowth, Market Festival (−Far Wanderings, Explore, Rift Sower) |
| regrowth | 9–11 | 10 | 11 (+Pull Through the Weft) |
| untappers | 3 | 3 | 3 |
| tutors | 4–10 | 8 | 9 (−Worldly; +Shared Summons, Time of Need) |
| haste | 5 (3 with Shang-Chi) | 4 | 5 (−Thousand-Year Elixir; +Skateboard, Ring of Valkas) |
| self-mill | 12+ | 6 + Grapple, Say Its Name | 1 (Malevolent Rumble) + Grapple, Say Its Name |
| interaction / fogs / protection | 3+ each, 0–2 fogs | 13 | not measurable: each costs 0.034 ± 0.003 turns against a Forest |

| pilot | `decklist_gex.txt` | optimized | difference |
|---|---|---|---|
| rule (40k, seed 3) | | | −0.378 ± 0.015 (card swaps alone −0.254, six Forests alone −0.121) |
| planner (6k, seed 5) | 5.821 | 5.575 | −0.246 ± 0.031 (card swaps −0.148, Forests −0.104) |
| Monte Carlo (2k, seed 11) | 5.524 | 5.301 | −0.223 ± 0.047 |

Why so many Forests: Early Harvest, Rude Awakening, Llanowar Druid and Keeper of Progenitus all scale with Forests
on the battlefield, so a Forest is never a dead draw. A mana creature only matches a Forest when it is a 1-mana green
dork (Llanowar / Elvish Mystic / Fyndhorn: ±0.002), and land-fetch ramp (Far Wanderings, Harrow, Sakura-Tribe Elder,
Untamed Wilds) comes out 0.02–0.03 worse than a Forest. Auras on Forests (Wild Growth, Utopia Sprawl, Overgrowth)
come out better. Each colorless utility land costs 0.016 turns against a Forest. Caveats: the search is greedy (a
local optimum), it is driven by the rule pilot (the other two pilots confirm the direction), and a goldfish doesn't
punish dorks dying to sweepers or reward self-mill for rebuilding after removal.

### Planner-pilot curves and the minimal-change list (`tools/doe_curves.py`, `decklist_gex_v2.txt`)

The rule pilot exaggerates composition effects about 2x (planner ≈ 2.3 + 0.54 × rule over 51 planner DOE decks), so
the counts were re-measured with the planner: one category at a time around 42 Forests / 8 one-mana ramp + Delighted
Halfling (held fixed, uncounterable legendary spells) / 3 big ramp / 10 regrowth / 9 tutors / 5 haste / 1 mill,
Forests taking up the slack, 6000 games each (± about 0.022, tighter for tutor / haste / mill):

| category | flat (within noise) | costs |
|---|---|---|
| 1-mana ramp (with Halfling) | 9–13 | 5: +0.103, 6: +0.056, 7: +0.028 |
| bigger ramp | 2–5 | 0: +0.046, 1: +0.035, 6: +0.029 |
| regrowth | 9–13 | 7: +0.088, 8: +0.039 |
| tutors | more is better up to 11 | 6: +0.112, 7: +0.068, 8: +0.021, 10: −0.009, 11: −0.023 |
| haste | 4–6 | 3: +0.030, 7 (Surrak): +0.041 |
| self-mill | 0–2 | 3: +0.024, 4: +0.032, 5: +0.053 |

`decklist_gex_v2.txt` = `decklist_gex.txt` − Return of the Mole Man, Shriekhorn, Winding Way, Midnight Tilling, Explore,
Rift Sower + Shared Summons, Time of Need, Skateboard, Overgrowth, 2 Forest (keeps the 12 one-mana ramp and the
Elixir; 40 lands, 43 counting Bala Ged / Traverse / Analyze):

| list | planner (6k, seed 5) | Monte Carlo (4k, seed 21) |
|---|---|---|
| `decklist_gex.txt` | 5.823 | 5.531 |
| `decklist_gex_v2.txt` | 5.633 (−0.190 ± 0.031) | 5.356 (−0.176 ± 0.032) |
| `decklist_gex_optimized.txt` | 5.573 (−0.250 ± 0.031) | 5.327 (−0.204 ± 0.033) |
| `decklist_other.txt` (a third player's list; 18 blanks here) | 6.006 (+0.183 ± 0.035) | 5.638 (+0.106 ± 0.037) |

## Opponents who interact (`--pod casual|high|cedh`)

Three opponents, at rates set per pod level (`shigeki_sim/interaction.py`; override any with `--interact
key=value,...`, e.g. `--interact counter=0.3,gy_hate=0.1`). The rates are judgement calls about play aimed at you,
not measured data; per game of about six rounds they give roughly:

| | casual | high power | cEDH |
|---|---|---|---|
| removal spells on your permanents | 0.7 | 1.3 | 1.4 |
| someone holds a counter on a given turn | 9% | 25% | 70% |
| a must-answer permanent lands | 9% | 25% | 45% |

- **Their turns:** targeted removal on your most important permanent (Llanowar Druid, Shang-Chi, Keeper, Dosan,
  equipment, Sol Ring, Shigeki on the battlefield … a dork only when nothing better is out; an early Shriekhorn
  never), board wipes (a quarter of destroy wipes also hit artifacts and enchantments), graveyard hate (usually the
  whole yard), discard, mill, combat damage (life 40) and must-answer permanents: Rest in Peace, Rule of Law, Liesa
  (life loss per spell), Cursed Totem (no creature abilities: no dorks, no spin, no Druid line), Null Rod (no Sol
  Ring, no equip lines), Thalia (each spell in the loop costs 1 more).
- **Your turn:** an opponent may hold a counterspell (key permanents you cast get countered), a Stifle-like ability
  counter (Shigeki's Channel) or instant removal. When the combo is found they answer it: counter its untapper or
  Shigeki regrowth, Stifle the Channel, or kill the Druid / Shang-Chi / Keeper; the pilot then looks for another
  line with what is left.
- **The pilot uses your answers:** Dosan before going off when the combo still works after paying for it (nobody can
  respond), Veil of Summer in response (stops counters and blue/black removal), Beast Within / Wear Down / Voracious
  Varmint / Lizard / Ominous Cemetery / All Is Dust on a must-answer permanent (All Is Dust last: your colored
  permanents go too), Spore Frog / Elephant Grass against combat damage, and **Glacial Chasm**: from hand the pilot
  saves the land drop for it (played at the end of the turn) once life is within three expected rounds of combat
  damage; with Crop Rotation and {G} left unspent it fetches Chasm at instant speed in front of a lethal (or 10+)
  attack. Chasm sacrifices our least useful land as it enters (Crop Rotation another), prevents all damage to us,
  stops Hierarch from attacking, and its cumulative upkeep (2 life per age counter) is paid while the damage it
  prevents is worth more, else it's sacrificed.
- **How removal removes:** a fifth of spot removal exiles (gone for good: no regrowth), about a tenth bounces
  (Cyclonic Rift, Into the Roil: back to hand), some are edicts (you sacrifice your least valuable creature, a Spawn
  token first), the rest destroy (dies, -X/-X counters). Wipes rarely exile (Farewell, half the time with your
  graveyard) and sometimes bounce everything (overloaded Rift: land auras back to hand too, and their lands lose the
  mana; any wipe that takes enchantments takes the auras' mana). The same split applies to instant removal on the
  combo. Shigeki leaves to hand when bounced, else to the command zone (to the graveyard when it died and a regrowth
  in hand can bring it back). Rates per pod: exile 20%, bounce 12-15%, edict 8% casual / 12-15% higher.
- **Combat:** a combo deck with no real blockers and nothing that punishes attacks is a favourite target, above all
  in casual, where combat is the main way the deck loses. Each opponent attacks you some turns (55% casual, 45% high,
  30% cEDH), and hard when they do: per game each opponent's board has a strength of 0.5-1.5x, and each attack swings
  0.5-1.5x, so some games one opponent runs you over by turn 7 and others nobody bothers you. The mean per opponent
  per turn is 1.8 from turn 4 in casual (1.5 from turn 5 high, 0.5 from turn 6 cEDH), growing a quarter each turn.
- Not modelled (yet): the pilot doesn't play around interaction (holding pieces, baiting counters); Rule of Law and
  Thalia only affect the combo, not your setup turns; Chasm's other land and Crop Rotation's are your least useful
ones, not chosen by search. Monte Carlo
  mulligans use the rules with opponents on (the calibrated tables are goldfish values). The viewer has the same
  option (⚙ → opponents) and shows your life and their permanents.

v6, mean turn to infinite (not infinite by turn 12 counts as 13; then the share not infinite by turn 12 and the
share that died to combat first):

| pilot | casual | high power | cEDH |
|---|---|---|---|
| rule, 10k | 7.59 (13.2%, combat 12.0%) | 8.86 (23.4%, 17.1%) | 10.66 (45.5%, 0.3%) |
| planner, 6k | 6.82 (8.3%, combat 7.4%) | 8.09 (17.1%, 12.3%) | 10.01 (36.8%, 0.2%) |

In casual, combat is now 9 in 10 of the games the deck doesn't win by turn 12. Exile / bounce / edict instead of
destroy-only removal made the deck slightly faster (rule: casual -0.06, high -0.15, cEDH -0.15): edicts hit a token
or a dork rather than the Druid, bounce hands the piece back, and a destroyed piece was rarely regrown anyway.
Defensive cards against a Forest (rule pilot, 40k games; casual / high): Elephant Grass -0.048 / -0.076, Glacial
Chasm -0.050 / -0.061, Crop Rotation -0.066 / -0.072, Spore Frog -0.069 / -0.090. A Forest is faster, partly because
turn to infinite can't count games a fog keeps you alive in past turn 12. Glacial Chasm vs a Forest, casual, rule,
20k paired: combat deaths 12.9% -> 12.2%, not infinite by turn 12 13.9% -> 13.2%, mean +0.043 turns slower.

Ominous Cemetery vs Kenrith's Transformation (now also an answer to creature must-answers, drawing a card) vs a
Forest in its slot, rule pilot, 20k paired games: Kenrith is slower than Cemetery everywhere (goldfish +0.027, casual
+0.060, high +0.066, cEDH +0.060; cast as a cantrip instead of held: +0.014 / +0.033, not significant). Most of the
gap is that Cemetery is a land. A Forest is level with Cemetery (-0.02 to +0.00, not significant in the pods).

Lightning rods: `--interact removal_hold=1` (opponents keep a removal spell that found no target worth it, up to two,
for the next one) and `fear=Card Name:60|Other:40` (how much opponents want a card gone; built-in: Llanowar Druid 100,
Shang-Chi 90, Keeper 85, Dosan 80, haste equipment 70, Elixir 60, Sol Ring / mox 55, Medallion 50, Joraga 45, dorks
35; removal needs 30). Aftermath Analyst in Elephant Grass's slot, rule pilot, 20k paired: opponents treating it as
the scariest thing on board (fear 95) vs ignoring it (5) is worth -0.016 to -0.023 turns (casual and high, holding
removal or not): removal aimed at us is too rare (0.6-1.3 a game) for a decoy to save much. Elephant Grass itself
was worth more than that against combat: combat deaths 13.8% -> 11.8% (casual), 19.7% -> 16.7% (high).

Before removal modes and the combat rework (destroy-only removal, combat deterministic): planner high 7.81, cEDH 9.78.
Keeper only on the combo turn was worse in both (7.99 and 10.02): playing Keeper early stays right. Interaction
cards against a blank (high power, rule pilot): Ominous Cemetery +0.075, Voracious Varmint +0.066, Beast Within
+0.064, Veil +0.052, Wear Down +0.051, Dosan +0.037, All Is Dust / Lizard +0.03, Spore Frog about 0.

## Combo puzzles (viewer: **Puzzles**)

Positions from simulated games of `decklist_gex.txt` (planner pilot), to practise spotting lines, frankenstein lines
above all: the board at the start of a turn (land drop made, everything tapped and floating), and one question:
can you go infinite this turn? "Yes" positions are turns the deck went infinite without needing a lucky reveal; the
answer shows the loop the solver found (untapper, the card that regrows Shigeki, the extra regrowths that re-buy the
untapper, Keeper, haste, any setup Channel or tutor) and the engine's plays. "No" positions are the turn before a
win, when the closest loop falls a few mana short. Filters: all, frankenstein lines, hard ones. The score is kept per
deck in the browser. "Open the game" replays the whole game (planner pilot, Monte Carlo off).

A **mana tracker** sits above the question: it starts from the floating mana, a click on a card in hand, graveyard or
the command zone pays its printed cost (green first for {G}, generic from colorless first), buttons add an untap of
basics / Forests / all lands (Keepers on the battlefield counted), pay a Channel for any X, and adjust by one; Undo,
Reset and a running log. The answer shows the solver's **loop ledger**: the mana each part of one loop adds or costs
(Channel's {G}{G}, {2} per card it returns, each untap minus its untapper, each regrowth), summing to the net per
loop. The game viewer's combo panel shows the same ledger on the winning step.

    python3 tools/puzzles.py decklist_gex.txt -n 4000     # data/puzzles/decklist_gex.json (360 puzzles)

The published site (`.github/workflows/pages.yml`, on every push to `main`) carries the puzzles of each deck that has
a file in `data/puzzles/`.

## Adding / changing cards

1. Put the card in a decklist and run `python3 tools/fetch_oracle.py yourlist.txt`. This adds its cost and type
   from Scryfall to `data/oracle.json`.
2. If the card fits an existing template, add one line to `KINDS` in `shigeki_sim/cards.py`, e.g.
   ```python
   "Wildwood Rebirth": ("regrowth", {"target": "creature"}),
   "Cultivate":        ("fetch", {"n": 1, "tapped": True, "to_hand": 1}),
   "Boreal Druid":     ("dork", {"mana": 1, "colorless": True}),
   ```
   Templates: `dork`, `rock`, `land_aura`, `fetch`, `untapper`, `druid`, `keeper`, `regrowth`, `mill`,
   `shriekhorn`, `haste_equip`, `tutor`, `saga_tutor`, `cantrip`, `body`, `land`, `medallion`, `heartbeat`, `orb`,
   `shang_chi`, `gift`, `elixir`, `mole_man`, `top_tutor`, `blank_land`, `mox`, `explorer`, `burgeoning`
   (rock / mox param `green_mana`, land param `mana`). Regrowth params `slots`, `land_slots`,
   `fetch_modes`; tutor modes `chord`, `uncage`, `weird`, `legend`, `gsz`, `finale`, `natural`; mill `take: choice | none`; cantrip `extra_land`. Cards without an entry are "blank" (never cast), and the run prints a note listing them.
3. Cards that don't fit a template need code in `engine/src/game.rs` (and in `engine/src/solver.rs` if they affect
   combos), plus their kind in `engine/src/cards.rs`.

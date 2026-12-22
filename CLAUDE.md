# Developer notes (for Claude sessions)

Goldfish simulator for the Shigeki, Jukai Visionary EDH deck in `decklist.txt` (plan: `primer.txt`). Goal: the
average turn the deck makes infinite mana, so decklists can be compared. User-facing docs: `README.md`.

**This repository is a fork** (JeppeHagedorn/gex-solver) of auxermen/shigeki-solver at `833e122`. Its owner's list
is `decklist_gex.txt` (v7 since 2026-12-22: v6 with Search for Tomorrow for Sol Ring, by choice, to tone the deck down, not for speed: don't suggest it back; the analysis and its history are in FINDINGS.md; maybeboard `maybeboard_gex.txt`, not a deck: no commander); `decklist.txt` is upstream's
list and still the reference for the baseline table below. Fork changes are listed in README "Changes in this
fork". In this cloud container cargo *is* on the PATH (the PowerShell note below is upstream's Windows setup).

## Fork notes
- New kinds: `elixir` (activation haste, artifact or creature: `creature_haste`), `mole_man` (landfall mill 2 in
  `add_land`), `top_tutor` (Worldly Tutor, `top_tutor_eot` from `end_turn`; `known_top` keeps it on top through
  `determinize`, and draw / mill / shuffle shrink or reset it). Tutor modes `chord` (onto the battlefield), `uncage`
  (`do_tutor` adds more same-MV creatures via `tutor_pick`), `weird` (X = 1), `legend` (Shang-Chi only). Mill
  `take: choice` (Winding Way) / `none`. Cantrip `extra_land` (`Game::extra_land`, reset each turn).
- Outside candidates: kinds `mox` (`imprint_land` = Mox Diamond), `explorer` (`n` extra drops via
  `extra_drops()` at `begin_turn` / on cast; `gy_lands` + `mill` = Icetill; landfall mills share `mole_men()`),
  `burgeoning` (in `end_turn`); rock param `green_mana`; land param `mana` (Ancient Tomb: `produce_land` and the
  solver's `land_counts`); `Game::luck` (Gemstone Caverns, `gemstone_start` at `Point::Start`, 3 in 4 games;
  consumes one RNG draw only when the Caverns is in the opening hand); tutor modes `gsz`, `finale`, `natural`
  (`sac_fodder(true, false)`). `creature_haste` also looks at enchantments (Concordant Crossroads).
- Thousand-Year Elixir's untap: `elixir_untap` at the end of `float_all` (Arbor Elf / Joraga / green dork paid
  with colorless; once per turn, the Elixir taps). Rule −0.0041 ± 0.0005, planner −0.003 ± 0.002.
- Bala Ged's land side: param `mdfc_land` (`mdfc_land_drop` in `a_land_drop`, < 6 lands; green in `produce_land`
  and the ledger). Wrenn and Seven: kind `wrenn`, kept in `artifacts` (no planeswalker zone), `a_wrenn` once a turn
  (`wrenn_used`) from `a_land_drop`.
- `tools/doe.py`: mixture design over category counts (fixed slots `FIXED`, best-first fill `ORDER`); results in
  `data/doe_*.json`. A full quadratic underfits (steps per card); cumulative per-level dummies + pairwise
  interactions fit to R^2 0.99.
- Rofellos's Gift is a `regrowth` with `target: enchantment` + `gift` (it used to be kind `gift`, invisible to the
  solver: it never formed a loop). `gift_ok` needs another green card in hand (solver's from-graveyard start and
  `a_regrow_shigeki`); `a_gift` keeps the multi-return value play. Early Harvest loop from 11 Forests (Regrowth 12).
  Gift for Road of Return / Evolution Charm: rule −0.015, planner −0.008 ± 0.003 / −0.009 ± 0.004.
- `tools/hand_stats.py` (traces record `first7` / `kept` in the game's stats map) and `tools/dash_data.py` build the
  deck-stats dashboard's data (`data/dash/`).
- Puzzles: `tools/puzzles.py` -> `data/puzzles/<deck>.json`, viewer Puzzles mode (`PZ`, `decoratePuzzle`, mana
  tracker `PZ.mana`), `/api/puzzles` in viz.py, `d.puzzles` in site.json. `ComboRes::loop_steps` (`loop_breakdown`
  in solver.rs, same arithmetic as the candidate search; sums to `net_per_loop`) is in `combo_json`.
- Opponents (`--pod`, `Opts::inter: Option<InterCfg>`): `engine/src/game/interaction.rs` (child module of game, so
  it sees private fields): `opp_begin_turn` (held responses), `opp_end_turn` (counters on permanents cast this turn,
  then each opponent's events), `threat_blocks` + `opp_protect_first` + `opp_respond` in `check_once` (re-check after a
  disruption), `a_answer` (action 27, first in `step_skip`), Cursed Totem / Null Rod in `float_all` / `can_activate`.
  No RNG draw without `--pod`: goldfish games are unchanged. Presets in `shigeki_sim/interaction.py`; mulligan cache
  keys on them; tools take `--pod` / `--interact`.
  Removal modes (`Rm`: destroy / exile / bounce / edict; `spot_mode`, `removal_spell`, `shigeki_leaves`; Shigeki on
  the battlefield is a removal target, score 40) and lumpy combat (`attack` chance, per-game `opp.power`, per-attack
  swing; mean stays `damage`). `run_position` op `opp_turn` runs `opp_end_turn` (tests). Sim stats carry
  `opp ...` counts; the CLI prints them and "lost to combat damage". Pod baselines (v6): rule 10k casual 7.584,
  high 8.857, cEDH 10.661; planner 6k 6.824, 8.091, 10.006 (before draw-out; not re-run).
  Land auras: `aura_off` (in `remove_perm`, and for wipes that take enchantments) takes the bonus off a land.
  Glacial Chasm stays a blank card; on the battlefield it is `opp.chasm` (card, age), outside `lands` (no mana):
  `a_answer` saves the land drop (`chasm_drop`, played in `opp_end_turn`), Crop Rotation fetches it in the damage
  step when `pool_g` >= 1 is left over (unspent mana = an untapped land), `sac_land` for the ETB / Crop's cost,
  upkeep in `opp_begin_turn`, Hierarch can't attack. Snapshot key `chasm` (age); position `set` takes `life`.
  `InterCfg::removal_hold` (opponents' removal stock, `opp.stock`, max 2) and `fear` (name -> score, overrides
  `threat_score`); Python `--interact removal_hold=1,fear=Name:60|Other:40`. Both off by default.
- Fixed with the pods (goldfish never reached them): `determinize` clamps `known_bottom` to the library (milled
  down past the mulligan bottoms: slice panic), and haste spins check equip + spin with
  `can_pay_equip_and_ability` (equip can't use `pool_a`: Delighted Halfling's mana; pay panic).
- Keep / mulligan decisions get their own rollout budget, `Opts::mc_mull_rollouts` (256; in-game decisions keep
  `mc_rollouts` 64): at 64 a close keep was half a turn off (user's seed 826845188, hand #3: 6.78 at 64 rollouts,
  6.25 at 512 and 2048, a keep against the mulligan's 6.74). Paired MC 4k: -0.0075 +- 0.014 (267 faster / 252
  slower), +16% rollouts. MC baseline 5.361 -> 5.356.
- `tutor_whatif` logs the tutor line itself, naming every card the tutor fetched (Shared Summons' second creature,
  Uncage's extras; the what-if runs quiet, so their own lines were lost), *before* a ritual or Shang-Chi cast the
  what-if found; `ComboRes::tutored` names them too. User's seed 389157580 read "cast Llanowar Druid" before the
  Summons that fetched it. Log-only: baselines unchanged.
- Win explanations: `ComboRes::story` is the solver's own check (`simulate_inner`, arg `narr`) re-run with narration
  for the found candidate: one line per play with the pool after it (opener from the current position, round 1 in
  full, round 2 as a total, the per-round gain). Only when `Game::explain` (set on the traced game in `play_one`,
  copied by `clone_game`, off in MC rollouts and `pilot_game`); a cache hit without a story is re-solved for it.
  The INFINITE log line is a sentence now (`combo_repr`), not a dict; the viewer shows the story with the old
  steady-state `loop_steps` folded under it, and counts Shang-Chi / Elixir as the Druid's haste. User's seed
  746100760 ("X=7 from 4G + 2C?": round 1 is X=6 after Druid + True Ancestry from hand). Baselines unchanged.
- Draw-out (`p.gift_draw`, Peerless Recycling): a loop that casts it every round (Shigeki regrowth or extra) wins at
  net 0 too: the gift makes an opponent draw each cast, so a break-even loop draws them out. Candidates take
  `nk == 0` with a gift card, `simulate_inner` accepts equal round totals, `min_loop_production` / the game's
  `combo_possible_soon` gate are one lower when one is in reach; line suffix "(draw-out)". No outlet check (user's
  call: mana-positive loops find a win con). Paired vs before: rule −0.0175 ± 0.0010 (330 faster / 1 slower, 20k),
  planner −0.017 ± 0.003 (103 / 38, 4k), MC −0.011 ± 0.006 (74 / 51, 2000).
- Thousand-Year Elixir also untaps Shang-Chi ({1} for 2 creature-ability mana, +1; loses ties to unrestricted mana).
  Paired after draw-out: rule −0.0008 ± 0.0003 (31 / 13), planner +0.0003 ± 0.0007 (3 / 4), MC −0.0025 ± 0.0019
  (9 / 3); "only when nothing else" measured the same.
- `a_haste_spin` with activation haste (Shang-Chi / Elixir: `eq_on_bf` = Some(0)) cast Shigeki from hand and then
  returned false when no spin + recast could follow, so `main_loop` ended the turn with Shigeki just cast and mana
  floating (user's seed 467490697, T3: Medallion + Shang-Chi, 3G: cast {G}, then 2G unused instead of a second
  spin). A cast now counts as a play. Paired: rule −0.024 ± 0.001 (1001 faster / 86 slower, 40k), planner
  −0.005 ± 0.0015 (51 / 21, 6k), MC −0.0015 ± 0.007 (64 / 62). Seed 467490697: turn 6 -> 5.
- End of turn, mana that would empty (`spare_mana_eot`, after Worldly Tutor in `end_turn`): Llanowar Druid (unsick
  next turn: one free Forest untap, then in the graveyard for the loop), haste equipment, Shriekhorn (cast with its
  counters and tapped at once). Found by an end-of-turn audit (unspent mana vs castable cards in hand: mills, dorks
  and land auras were never left; Druid 2.3% of turns, equipment ~1%). Paired: rule −0.036 ± 0.001 (1473 faster /
  151 slower, 40k; Druid alone −0.031, equipment + Shriekhorn −0.006), planner −0.018 ± 0.003 (153 / 51, 6k),
  MC −0.0075 ± 0.008 (109 / 97).
- Freshness: `engine.source_hash(deck)` fingerprints a decklist + cards.py + engine/src. Puzzle files store it
  (`source`); `tools/build_site.py` remakes a deck's puzzles (`puzzles.current` / `puzzles.main([path])`, ~2 min a
  deck) whenever it no longer matches, so the Pages build never serves puzzles from an old list or engine. Puzzles
  exist for all four site decks. The Stats tab (`data/board/stats.json`, `tools/board_runs.sh` resumable +
  `tools/board_data.py`, hours of runs) is never remade by the build: its decks carry their fingerprint and the tab
  warns when one is out of date (`stale`, set by viz.py's /api/stats and build_site). Puzzle answers and the
  viewer show `ComboRes::story`; the story names haste equipment already on the battlefield.
- Viewer layout (2026-12-22), the skeleton shared with edh-pod-sim and 60-card-mtg-games: name + tabs on top, board
  left, log right, player bar at the bottom (« ‹ Play › », scrubber; ←/→ step, Shift+←/→ turn, space plays), click /
  tap a card for the large one, on phones board then log with the bar pinned. Colours stay each site's own.
  `render()` builds the view as a string and `show()` / `morph()` patches it into the page: anything that must survive
  a step needs a stable `data-k` or id (cards: zone + uid); don't assign `#view.innerHTML` for a step (it reloaded
  every picture). `setView` / `openTab` switch tabs; `LOADS` drops answers that arrive after a newer load or tab.
  Static site: puzzles_<deck>.json and stats.json are fetched when their tab opens (site.json 4.2 MB -> 144 KB), and
  every file is requested with `?v=<build hash>`. New deck on the site: add its name to `DECK_LABELS` in viz.html.
- `tools/categories.py`: deck-composition local search over Goldwyn's categories (−1 of A, +1 of B; screen on one
  seed block, confirm the best 3 on another).
- `extra_recursion(r, used)`: the other slots of a multi-target regrowth (slots, `land_slots`, `fetch_modes`) after
  `a_regrow_shigeki` / `a_regrowth_value`; `a_big_recursion` casts Pull Through / Confluence for value. Because
  `a_regrow_shigeki` (a `PLAIN_ACTS` id) can now return other cards, `mill_first` gives up when the aura it found
  was returned only on its copy (it panicked in `cast_land_aura`).
- `bottom_value` / `want_score` cover Medallion, Elixir, Shang-Chi, Worldly, Mole Man (they fell to the defaults).
- `cards.py`: MDFCs use the front face's type line; `blank_land` exports a land as a non-land blank (Glacial Chasm).
- Tools: `tools/ab.py` (paired A/B: engine reads env var `AB` in a temporary check), `tools/swaps.py` (each
  candidate in place of a goldfish-blank slot, comparable with `card_value.py`).
- `--protect` (`Opts::protect`, `protected`, `protect_then_check` at the top of `check_once`) and
  `--black-permanents` (Python only: `engine.card_json(c, opts)` rewrites Reap into a regrowth with N slots; pass
  opts wherever cards are exported). Dosan / Veil kinds are never cast without `--protect`.
- Measured, not kept: Winding Way always-land (+0.002), always-creature (+0.010), creature-only-when-missing-a-piece
  (same as the kept rule). Crop Rotation as ramp (−0.006 ± 0.005, so it's held).
- Measured, not kept: `mull_pilot=1` (planner-valued mulligan table and keep rollouts) vs the default rule pilot,
  MC games, 2000 paired seeds: −0.0055 ± 0.026 (217 faster / 208 slower), ~100× the compute (table 40 min,
  games 95 min vs 1 min). The planner table is ~0.55 turns lower across the board, so keep/mulligan calls barely move.

## Layout
The engine is Rust (`engine/`); Python (`shigeki_sim/`) is the card data, CLI, viewer server and tools, and talks to
the engine through `shigeki_sim/engine.py` (JSON over stdin/stdout; it runs `cargo build --release` itself when
`engine/src` is newer than the binary). cargo isn't on the bash PATH: run it via PowerShell with
`$env:USERPROFILE\.cargo\bin` added. (A Python reference engine existed until 2026-12-03 and was removed; the
Rust one was checked game-for-game against it, viewer snapshots included.)
- `shigeki_sim/cards.py`: card kinds (`KINDS` name -> kind + params), `load_decklist`. New card? Add it to `KINDS`
  (or `KNOWN_BLANK`) and run `python3 tools/fetch_oracle.py decklist.txt` for its oracle data and image URLs. A new
  kind also needs `engine/src/cards.rs`.
- `engine/src/solver.rs`: `find_combo` (is an infinite loop startable right now?). Exact; cached on `state_hash`.
  `find_combo_diag` gives the blocker / closest loop (viewer snapshots).
- `engine/src/game.rs`: the pilot. `main_loop` is a priority list of `a_*` actions; `check()` runs the solver plus
  tutor / setup-Channel / Molt Tender what-ifs; the lookahead planner is `plan_moves`/`maybe_plan`;
  `decide()` is a Monte Carlo decision point; `snapshot()` is the viewer's state per log line; `run_position`
  builds hand-made positions for the tests.
- `engine/src/search.rs`: Monte Carlo (determinized rollouts, common random numbers, pruning) and the mulligan
  calibration; no mulligan limit (`MAX_DEPTH` 8 = 0 cards; 4 cards before, neutral: 96% of 4-card hands are kept,
  0.1% of games go lower; the rule pilot still always keeps 5). `shigeki_sim/mulligan.py` caches the table on disk (`data/mulligan_tables.json`).
- `engine/src/lib.rs`: the tasks (`sim`, `trace` [+snapshots], `traces`, `calibrate`, `position`) in `handle`;
  `main.rs` is the stdin/stdout wrapper. `lib.rs`'s `mod wasm` is the WebAssembly interface (alloc / run /
  out_ptr, no wasm-bindgen) for the static site: `tools/build_site.py` -> `site/` (viz.html with
  `window.STATIC_SITE`, `shigeki_sim/viz_worker.js`, engine.wasm, site.json with the decks and mulligan tables);
  `.github/workflows/pages.yml` publishes it on every push to master. `handle` clears the solver / what-if caches
  (one wasm instance serves many requests and decks; card ids would collide). The wasm build was checked
  game-for-game against native (rule, planner, MC, snapshots).
- `engine/src/rng.rs` emulates CPython's MT19937/`shuffle`, and search.rs CPython's Neumaier float `sum()`: no longer
  needed for parity, but changing them changes every seed's game (the user's reported seeds would stop matching).
- `shigeki_sim/viz.py` + `viz.html`: step-through viewer. The user runs `python3 -m shigeki_sim.viz decklist.txt
  --reload` (auto-restart on .py changes; the engine rebuilds itself on the next request) and views it on a phone
  through a cloudflared tunnel to port 8765.
- Speed work on the Rust engine: `python3 tools/profile_engine.py mc 150` (probes `crate::prof!(i)`, self time per
  probe; no sampling profiler is installed). Cache keys are 128-bit hashes (`H128`, `state_hash`). Tried and
  reverted: a pool-monotone failure cache (correct, but slower than re-solving).
- Measured and reverted: a Monte Carlo recast-vs-hold-Shigeki decision (neutral, +20% rollouts) and dropping the
  planner's hold move (planner pilot 0.03 worse). 48 planner samples instead of 12 did help (both pilots).
- Mill before a planned tutor (`mill_before_tutor`): only when the plan keeps exactly the same mana after the mill.
  Without that check it lost Keeper's doubling of unspent Forests (+0.003 turns over 60k paired games); with it,
  neutral (421 games faster, 414 slower). Paired games differ mostly by luck: the tutor's shuffle changes what's milled.
- Mill first (`mill_first`, every main-loop step): if the next plays are `PLAIN_ACTS` followed by a mill
  (`MILL_ACTS`: mill spells/creatures, Shriekhorn, Grapple, Molt Tender), mill now when a copy playing the usual
  order (combo checks included) and a copy with an empty library playing the mill then the same plays end with the
  same mana. Paired: rule 23 faster / 4 slower, planner 52 / 32, MC 10k 118 / 77.
- The planner can cast The Huntsman's Redemption (`MoveFn::Cast`, saga tutor; only the rule action at priority 14
  existed, after ramp and the spin had spent the mana; user's seed 197805059: chapter II -> Keeper, a sure turn 4).
  Planner 6.096 -> 6.079, MC 5.838 -> 5.832 (2000) and 5.853 -> 5.846 (10k).
- Land drop unused and no land in hand: `land_regrow_check` (in `check()`) tries a regrowth on a graveyard land, plays
  it, and solves (user's seed 998805484: Recollect a Forest, Keeper + Early Harvest frankenstein, turn 5 -> 4). Keeper
  from hand is cast before the regrowth, so `whatif_pool_g` counts the regrowth's Forest mana as doubled.
  Rule 6.476 -> 6.470, planner 6.079 -> 6.073, MC 5.832 -> 5.813 (2000), 5.846 -> 5.843 (10k).
- Mill regrowths (Grapple, Say Its Name) are Channel-for-value diggers too, can return Shigeki from the graveyard
  (`a_grapple`; default when Shigeki is there), and mill when they regrow Shigeki (`a_regrow_shigeki`). User's seed
  189273459: X=2 for Skateboard + Say Its Name. Planner 6.073 -> 6.065, MC 5.813 -> 5.804, 5.843 -> 5.837 (10k).
- Haste equipment on the battlefield: the Shigeki reserve covers cast + equip + spin from hand / command zone, and
  equip + spin for a summoning-sick Shigeki (`reserve()`), so mills don't take the spin's mana (user's seed
  826948396, turn 3: Town Greeter had left too little to equip Ring of Valkas and spin). Paired: rule 474 faster /
  416 slower (20k), planner 161 / 141, MC 106 / 95 (2000) and 470 / 490 (10k: neutral).
- Analyze the Pollen's evidence (`evidence_sets`): minimal sets of graveyard cards with mana value >= 8, cheapest
  first by what they do (non-combo 0, mill 1, regrowth 2, tutor / equipment 3, untapper / Druid 4, Keeper 5; +100
  for the last Shigeki regrowth or last untapper). Nothing is off limits; `tutor_whatif` tries up to 12 sets.
  User's seed 295333575 (exile Elk + Season of Renewal, Keeper, turn 6 -> 5). Only non-combo cards before: rule
  6.462 -> 6.453, planner 6.063 -> 6.039, MC 5.795 -> 5.765 (2000), 5.837 -> 5.807 (10k).
- The planner's "keep Shigeki in hand" goes to Monte Carlo when it is on (`maybe_plan`; the planner's choice is the
  default): holding gives up next turn's spin, whose payoff is past the 2-turn horizon (user's seed 280176800, held
  with no haste piece: turn 10 -> 6). Paired MC: 78 faster / 43 slower (2000), 352 / 223 (10k), -0.016 turns.
  Asking MC at *every* recast was neutral; asking only when the planner wants to hold is not.
- Keeper setup (`a_setup_keeper`: cast Keeper, or tutor it onto the battlefield) in the real game too, not just in
  rollouts / planner samples (user's seed 571833549: never infinite -> turn 6). Paired: rule 130 faster / 17
  slower (10k), planner 92 / 7, MC 19 / 2 (2000). Rule 6.453 -> 6.444, planner 6.039 -> 6.030, MC 5.765 -> 5.758.
- Channel for value (`channel_value_sets`): options are the setup pieces plus the mills castable this turn, and
  also as many mills as the Channel itself pays for (cast next turn; user's seed 90655451: X=2 for Rumble +
  Something Worth Saving, turn 10 -> 8). Mills are ordered by net cost (Malevolent Rumble's Spawn pays 1 back).
  An untapper is a piece too, sets come once per distinct tutor in the graveyard (Traverse vs Analyze the Pollen),
  and with MC an untapper in hand may first be cast as a ritual (`m_ritual`) to pay for a bigger Channel (user's
  seed 155695408: Early Harvest, then X=3 for Grapple, Traverse, Early Harvest; turn 6 -> 5). Paired: planner
  79 faster / 44 slower, MC 40 / 10 (2000) and 166 / 64 (10k), about -0.013 turns.
  Before the Channel decision a mill spell in hand goes first if every choice still works as well after it (paid
  for, as many of its returned spells cast this turn; seed 754050045: Rumble before Channel). MC 67 / 37 (10k).
- `tools/replay.py SEED [--no-mc] [--diag TURN]`: replay a viewer game in the terminal. Use it to reproduce the
  user's screenshots (seed is shown in the viewer; default checkboxes = Monte Carlo + planner + mulligans).
- `tools/slow_games.py`: find slow games and classify the blocker at the start of each turn.
- `tools/card_value.py`: each card's worth: one copy replaced by a blank (or `--with Forest`) at the same deck
  position, same seeds (identical shuffles), paired difference per card. Goldfish-blank cards come out ~+0.001.
- Added support for Emerald Medallion (green-spell generic discounts), Heartbeat of Spring (additive land-tap mana),
  Mesmeric Orb (actual untaps), Rofellos's Gift (reveal other green cards, return enchantments), Shang-Chi
  (activation haste and restricted `pool_a`), Shared Summons (two differently named creatures), and Summoner's Pact
  (`pact_due`, mandatory upkeep payment / loss). `pool_a` only pays creature-source abilities, never spells, equip
  or Pact upkeep; empty-library draws lose. Monte Carlo can hold the four support permanents rather than cast them.
  With a Pact due, each main-loop play is tried on a copy first (`guarded_play`) and skipped unless it wins now or
  next upkeep can still pay (`pact_safe`; seed 7001015 on a test deck: Molt Tender exiled the last spare card for
  Honored Hierarch, then 3 Forests couldn't pay 2GG). Mana left after the upkeep payment empties (and its ledger
  taps can't wait for later plays); Arbor Elf untaps a tapped Forest there. Rofellos's Gift returns Shigeki from
  the graveyard first.
  Autumn's Veil, Fog and Seedtime remain intentionally blank.
- Lightning Greaves (`haste_equip`, equip 0). cards.rs rejects 0-valued params (Python truthiness parity) except
  `equip`; a 0 equip used to panic the engine.
- Suspend (Search for Tomorrow) before a 1-mana land aura in `a_ramp1` when the land drop is used and a land waits in
  hand, unless a mana creature is also a candidate: the suspended land comes a turn sooner and the aura cast next
  turn pays for itself (user's seed 258080630). Rule -0.0014 +- 0.0006 turns (200k paired, 884 faster / 671 slower),
  planner -0.0010 +- 0.0014 (40k), MC 5.771 -> 5.767. Suspend first in every case, dorks included, was +0.01 worse.

## Checking a change
- Tests: `python3 tests/test_solver.py` (pytest isn't installed). Add the user's worked lines as tests (`Pos` /
  `state()` build a position; ops: find_combo, check, tutor_whatif, setup_channel_whatif, can_behold, cast_land_aura,
  main_loop, float_all, set).
- Baselines (same seeds every time, so differences are paired):

  | command | current mean turn |
  |---|---|
  | `python3 -m shigeki_sim decklist.txt -n 10000 --seed 1 --no-mc --no-plan` (< 1 s) | 6.382 (fork; upstream 6.447; 6.423 before end-of-turn spare mana; 6.440 before draw-out) |
  | `python3 -m shigeki_sim decklist.txt -n 10000 --seed 1 --no-mc` (~25 s) | 5.993 (fork; upstream 6.034; 6.018 before end-of-turn spare mana; 6.032 before draw-out) |
  | `python3 -m shigeki_sim decklist.txt -n 2000 --seed 11` (Monte Carlo, ~10 s + calibration) | 5.767 (upstream; not re-run in the fork) |
  | `python3 -m shigeki_sim decklist_gex.txt -n 10000 --seed 1 --no-mc --no-plan` | 6.150 (`--protect`: 9.011; v6 with Sol Ring 6.101 / 8.993; 6.138 / 9.068 before end-of-turn spare mana; 6.165 / 9.101 before the haste-cast fix; 6.185 / 9.108 before draw-out) |
  | `python3 -m shigeki_sim decklist_gex.txt -n 2000 --seed 1 --no-mc` | 5.652 (v6 5.619; 5.643 before end-of-turn spare mana; 5.652 before the haste-cast fix; 5.671 before draw-out) |
  | `python3 -m shigeki_sim decklist_gex.txt -n 2000 --seed 11` | 5.387 (v6 5.322; 5.335 before end-of-turn spare mana; 5.342 before the haste-cast fix; 5.356 before draw-out) |

  (Fork moves on decklist.txt: Kenrith's Transformation held as blank, multi-target recursion -0.014.)

  Update this table and README's table when they move.
- Speed-ups must not change any game: compare per-game results (turn, line) for a few thousand seeds before and
  after (`engine.simulate` on a list of seeds). Every speed-up so far that wasn't exact had a real bug (see pitfalls).
- Paired A/B of a rule: put it behind a temporary env var check, run `engine.simulate` both ways on the same seeds
  and count games faster / slower (remove the switch afterwards).
- After a change, replay the user's reported seed with `tools/replay.py` and say what the game does now.

## Pitfalls hit so far
- All lands are tapped up front ("tap everything"). Plays that pay off only if a land is tapped *after* them (a
  land aura on it, Arbor Elf untapping it after the aura, Keeper doubling Forests tapped after it enters) go
  through the turn's `Ledger` (game.rs): every land tap with its output, and per such play the pool left after
  paying for it. A tap can move after a play only if every play it moves past can spare its mana (in total and in
  green). Each play used to check only its own land against the pool, so two plays could count the same mana as
  unspent: seeds 183038531 (one Forest paid for Utopia Sprawl, Wild Growth and Llanowar Elves), 774206554 (Arbor
  Elf), 630369719 (Wild Growth then Overgrowth both "tapped after": 3 green where 1 is right; Keeper "+4" for the
  Forests that paid for Celestial Reunion). Keeper's credit = Forest taps that can wait, cheapest first
  (`keeper_enters`; the solver's what-ifs use `keeper_credit`). What-if snapshots keep only the ledger's lengths
  (a what-if may add taps, never change them; `mods` guards it). Ledger in place: planner 6.032 -> 6.034,
  MC 5.769 -> 5.771, ~4% slower (a full ledger copy per what-if snapshot cost 10%).
- Lands that enter tapped (Shigeki's spin, Far Wanderings, Flare of Cultivation) used to enter *untapped*
  (`add_land` ignored its flag), and a later `float_all` (land-regrowth check) tapped them for mana: user's seed
  517463744 cast Early Harvest with 2 green, turn 3 -> 4. They are now tapped, with no ledger tap (no aura mana
  on them that turn). Rule 6.444 -> 6.447, planner 6.030 -> 6.032, MC 5.758 -> 5.769 (2000).
  So a land aura that pays for itself at once goes before any other spending (`aura_first`; seed 63394034:
  Rift Sower suspended first left too little plain mana to keep Arbor Elf for the Overgrowth Forest). Rarely
  matters (17 of 10k MC games), neutral on the baselines. `mill_first` also pulls a land aura forward when that
  adds mana.
- `decklist.txt` has CRLF line endings (sed edits of variants break).
- Caches (`CACHE` in solver, `WHATIF_NONE` in game) must key on *everything* the result depends on (floating
  colorless vs Spawns, the whole graveyard when delirium/Traverse matter, library contents for tutors).
- `clone_game()` gives the copy its own RNG; copies must never consume the real game's random stream.
- Mulligan calibration runs with `planning = False` (same pilot as the playouts); otherwise it is 100x slower and
  biased. Calibration decides and values each hand on separate rollouts (no max-of-noisy-estimates bias).
- Mana reserve for Shigeki must keep *green* (`leaves_reserve`), not just a mana count.
- Monte Carlo playouts use the rule pilot (no planner, no Channel-for-value), so MC can only see what that pilot can
  play out. The 2-turn planner can't see slow payoffs (engines); those decisions belong in `decide()`.
- Changing code while the viewer calibrates used to orphan pool workers holding the port; `--reload` now kills the
  whole process group.
- Probes must play like the game they copy. `clone_game` turns `planning` off; the rollout pilot's Keeper setup
  used to key on that, so Molt Tender's mana probe saw Keeper cast where the real game never casts it. A
  `setup_keeper` flag then kept the setup (`a_setup_keeper`) to rollouts, planner samples and calibration, which
  let the planner pick plans whose payoff was a play the real game never makes (user's seed 571833549: "hold
  Shigeki" scored 48/48 because every sample then tutored Keeper with Celestial Reunion beholding Shigeki + Elves;
  the real game held Shigeki for 7 turns and never went infinite). The flag is gone: every game does the setup.
- Joraga's level-up is free when it can tap at once; the reserve check missed the GG back (fixed 2026-12-03:
  -0.044 turns for both non-MC pilots).
- Shang-Chi's `pool_a` pays abilities only: check a spell (Shigeki's recast) with `can_pay(shigeki_gen(), 1)`,
  never `can_pay_ability`, and keep the spin thresholds at their full cost (equip + spin + recast). PR #1 had
  them 1-2 mana low (rule 6.447 -> 6.473 on a deck without any of its cards) and crashed with Shang-Chi. Pay an
  ability before a generic cost in the same play: `pay()` spends green before Spawns.
- The solver's fixed order of setup payments can hide a line: a Llanowar Druid on the battlefield must untap the
  Forests right after Keeper, before equipment from hand and Shigeki (user's seed 924420813). `prefix_ok` mirrors
  that order and must change with it.

## The user's preferences
- Wants the genuinely best play, measured. Don't add "sensible-looking" heuristics or tie-breaks that cost turns
  (a "close mulligan -> rules decide" tie-break was rejected and reverted). Measure every change on the baselines.
- Hierarch connects 100% of the time (goldfish). No opponents / interaction.
- Reports misplays as viewer screenshots; explain the cause, fix the engine generally, and report the seed's new
  result plus the baseline change.

## Open ideas (not done)
- Turn patterns Monte Carlo keeps overriding into rules for the base pilot (improves `--no-mc` and MC playouts).
- Search more decisions: what to spend spare mana on (dig vs ramp; reserve-vs-spend and hold-Shigeki are done:
  `maybe_spend_reserve`; haste spin without recast measured better as a rule than as a search), fetch target,
  Molt Tender exile choice, cleanup discards.
- A perfect-information "ceiling" run didn't work: it still uses the rule pilot in playouts and compares an exact
  keep value against an averaged mulligan value. A real ceiling needs deep search.
- Remaining slow games (turn 9+, ~1.3%) are mostly deck-limited: no untapper found, or Llanowar Druid without any
  of the 5 haste equipment.

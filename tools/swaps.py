"""Value of candidate cards for a deck: each candidate replaces one slot (default: a goldfish-blank card, so the
number is directly comparable with tools/card_value.py's per-card values) and the same seeds are replayed.

    python3 tools/swaps.py decklist_gex.txt maybeboard_gex.txt [--slot "Lizard, Connors's Curse"] [-n 40000]
        [--pilot rule|plan]

Prints turns saved by each candidate (+ = faster than the slot's card), 95% interval, games faster / slower."""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shigeki_sim import engine  # noqa: E402
from shigeki_sim.cards import KINDS, KNOWN_BLANK, load_decklist, make_card  # noqa: E402
from shigeki_sim.interaction import config as interaction_config  # noqa: E402
from shigeki_sim.opts import Opts  # noqa: E402


def names_in(path):
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            yield line.split(" ", 1)[1] if line[0].isdigit() else line


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("decklist")
    ap.add_argument("candidates")
    ap.add_argument("--slot", default="Lizard, Connors's Curse")
    ap.add_argument("-n", "--games", type=int, default=40000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--pilot", choices=("rule", "plan"), default="rule")
    ap.add_argument("--protect", action="store_true")
    ap.add_argument("--black-permanents", type=int, default=0)
    ap.add_argument("--pod", default="none", help="opponents interact: casual, high or cedh (shigeki_sim/interaction.py)")
    ap.add_argument("--interact", default="", help="override --pod rates, e.g. counter=0.3")
    a = ap.parse_args()
    opts = Opts(mc=False, plan=a.pilot == "plan", protect=a.protect, black_permanents=a.black_permanents,
                interaction=interaction_config(a.pod, a.interact))
    deck, cmd = load_decklist(a.decklist, quiet=True)
    seeds = [a.seed * 1_000_003 + i for i in range(a.games)]
    max_t = opts.max_turns + 1
    i = next(k for k, c in enumerate(deck) if c.name == a.slot)
    in_deck = {c.name for c in deck}

    def run(cards):
        out = engine.run({"task": "sim", "deck": cards, "commander": engine.card_json(cmd, opts),
                          "opts": engine.opts_json(opts), "seeds": seeds, "jobs": 0})
        return [g[0] if g[0] is not None else max_t for g in out["games"]]

    base_json = [engine.card_json(c, opts) for c in deck]
    base = run(base_json)
    print(f"{a.decklist}: {a.pilot} pilot, {a.games} games, mean {sum(base) / len(base):.3f}; slot: {a.slot}")
    rows, skipped = [], []
    for name in names_in(a.candidates):
        if name in in_deck:
            continue
        r = make_card(name, deck[i].uid)
        if r.kind == "blank" and not r.is_land and not (name == "Reap" and opts.black_permanents):
            skipped.append(name)
            continue
        cards = list(base_json)
        cards[i] = engine.card_json(r, opts)
        res = run(cards)
        d = [y - x for x, y in zip(res, base)]  # + = candidate faster
        m = sum(d) / len(d)
        sd = math.sqrt(sum((x - m) ** 2 for x in d) / max(1, len(d) - 1))
        rows.append((m, 1.96 * sd / math.sqrt(len(d)), sum(x > 0 for x in d), sum(x < 0 for x in d), name))
        print(f"  {name}: {m:+.4f}", file=sys.stderr, flush=True)
    rows.sort(reverse=True)
    print(f"\nturns saved by each candidate in place of {a.slot} (+ = faster); 95% interval; games faster / slower")
    for m, ci, f, s, name in rows:
        print(f"{m:+8.4f}  ±{ci:.4f}  {f:6d} / {s:<6d} {name}")
    if skipped:
        print("\nnot modelled (blank in a goldfish, skipped):", ", ".join(skipped))


if __name__ == "__main__":
    main()

"""Paired A/B of an engine switch: the same seeds with env var AB unset vs AB=<value>.

    python3 tools/ab.py decklist_gex.txt 1 [-n 20000] [--plan] [--mc]

The engine reads AB only where a temporary experiment checks it (remove the check afterwards)."""
import argparse
import os
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shigeki_sim import engine
from shigeki_sim.opts import Opts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("deck")
    ap.add_argument("value", nargs="+")
    ap.add_argument("-n", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--mc", action="store_true")
    a = ap.parse_args()
    o = Opts(plan=a.plan, mc=a.mc, mc_mulligan=False)
    seeds = list(range(a.seed * 1_000_000, a.seed * 1_000_000 + a.n))
    os.environ.pop("AB", None)
    base = [g[0] or o.max_turns + 1 for g in engine.simulate(a.deck, seeds, o)]
    print(f"base: {statistics.mean(base):.4f}")
    for v in a.value:
        os.environ["AB"] = v
        alt = [g[0] or o.max_turns + 1 for g in engine.simulate(a.deck, seeds, o)]
        d = [y - x for x, y in zip(base, alt)]
        se = statistics.stdev(d) / len(d) ** 0.5
        print(f"AB={v}: {statistics.mean(alt):.4f}  diff {statistics.mean(d):+.4f} +- {1.96 * se:.4f}  "
              f"faster {sum(x < 0 for x in d)} slower {sum(x > 0 for x in d)}")


main()

"""One-factor curves around a centre deck (tools/doe.py's categories, Forests as the slack), for a slower pilot.

    python3 tools/doe_curves.py --pilot plan --games 6000 --centre 9,3,10,9,5,1 [--fixed-extra "Delighted Halfling"]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import doe  # noqa: E402
from shigeki_sim import engine  # noqa: E402
from shigeki_sim.cards import make_card  # noqa: E402
from shigeki_sim.opts import Opts  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", choices=("rule", "plan"), default="plan")
    ap.add_argument("--games", type=int, default=6000)
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--centre", default="9,3,10,9,5,1")
    ap.add_argument("--fixed-extra", default="Delighted Halfling")
    ap.add_argument("--span", default="ramp1=5:13,big_ramp=0:6,regrowth=7:13,tutor=6:11,haste=3:7,mill=0:5")
    ap.add_argument("--out", default="data/doe_curves_plan.json")
    a = ap.parse_args()
    for name in filter(None, a.fixed_extra.split(";")):
        doe.FIXED.append(name)
        for lst in doe.ORDER.values():
            if name in lst:
                lst.remove(name)
    doe.FREE = 99 - len(doe.FIXED)
    opts = Opts(mc=False, plan=a.pilot == "plan")
    cmd = engine.card_json(make_card(doe.COMMANDER, 0), opts)
    seeds = [a.seed * 7_000_003 + i for i in range(a.games)]
    centre = tuple(int(v) for v in a.centre.split(","))
    decks = [centre]
    for item in a.span.split(","):
        k, v = item.split("=")
        lo, hi = (int(t) for t in v.split(":"))
        i = doe.CATS.index(k)
        for lv in range(lo, hi + 1):
            x = list(centre)
            x[i] = lv
            if tuple(x) not in decks:
                decks.append(tuple(x))
    out = Path(a.out)
    data = json.loads(out.read_text()) if out.exists() else {}
    base = None
    for x in decks:
        key = ",".join(map(str, x))
        if key not in data:
            deck = [engine.card_json(make_card(n, i + 1), opts) for i, n in enumerate(doe.deck_names(x))]
            res = engine.run({"task": "sim", "deck": deck, "commander": cmd, "opts": engine.opts_json(opts),
                              "seeds": seeds, "jobs": 0})
            data[key] = [g[0] if g[0] is not None else opts.max_turns + 1 for g in res["games"]]
            out.write_text(json.dumps(data))
        t = np.array(data[key], float)
        if base is None:
            base = t
        d = t - base
        print(f"{doe.forests(x):2d} Forests {x}: {t.mean():.3f}  vs centre {d.mean():+.3f} ± "
              f"{1.96 * d.std(ddof=1) / np.sqrt(len(d)):.3f}", flush=True)


if __name__ == "__main__":
    main()

"""Opening-hand statistics for a deck: kill-turn distribution, mulligans, combo lines, lands in the opening hand vs
speed, and each card's effect when it is in the first seven / the kept hand. Writes JSON for the dashboard.

    python3 tools/hand_stats.py decklist_gex.txt -n 40000 [--pilot plan|rule|mc] [--out data/hand_stats.json]

"First seven" = the first seven cards drawn (random: a clean natural experiment, before any mulligan); "kept" = the
hand kept after mulligans and bottoming (selected by the mulligan rule, so it mixes card and keep effects)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shigeki_sim import engine  # noqa: E402
from shigeki_sim.cards import LANDISH, load_decklist  # noqa: E402
from shigeki_sim.opts import Opts  # noqa: E402


def ci(xs):
    n = len(xs)
    if n < 2:
        return None
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return 1.96 * sd / math.sqrt(n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("decklist")
    ap.add_argument("-n", type=int, default=40000)
    ap.add_argument("--pilot", choices=("rule", "plan", "mc"), default="plan")
    ap.add_argument("--seed", type=int, default=17)
    ap.add_argument("--out", default="data/hand_stats.json")
    a = ap.parse_args()
    o = Opts(mc=a.pilot == "mc", plan=a.pilot != "rule")
    if a.pilot == "mc":  # the viewer's pilot, with its cached mulligan table
        import dataclasses
        from shigeki_sim.mulligan import calibrate_cached
        o = dataclasses.replace(o, mull_table=calibrate_cached(a.decklist, o, log=lambda *x: None))
    deck, cmd = load_decklist(a.decklist, quiet=True)
    by_uid = {c.uid: c for c in deck}
    seeds = [a.seed * 1_000_003 + i for i in range(a.n)]
    games = []
    for k in range(0, a.n, 5000):
        r = engine.run({"task": "traces", "deck": [engine.card_json(c, o) for c in deck],
                        "commander": engine.card_json(cmd, o), "opts": engine.opts_json(o),
                        "seeds": seeds[k:k + 5000], "jobs": 0, "snaps": False})
        for g in r["games"]:
            t = g["game"][0] if g["game"][0] is not None else o.max_turns + 1
            games.append((t, g["game"][1], g["game"][2], g["game"][4]["first7"], g["game"][4]["kept"],
                          g.get("result"), g["game"][3]))
        print(f"{len(games)}/{a.n}", flush=True)
    turns = [g[0] for g in games]
    mean = sum(turns) / len(turns)
    out = {"deck": a.decklist, "pilot": a.pilot, "games": len(games), "mean": mean, "ci": ci(turns)}
    out["turns"] = sorted(Counter(turns).items())
    out["mulligans"] = sorted(Counter(g[2] for g in games).items())
    lines = Counter((g[1] or "none").split(" (")[0] if g[1] else "none" for g in games)
    out["lines"] = lines.most_common(12)
    out["lines_full"] = Counter(g[1] or "none" for g in games).most_common(15)

    def landish(c):
        return c.is_land or c.name in LANDISH

    def group(key):
        d = defaultdict(list)
        for g in games:
            d[key(g)].append(g)
        rows = []
        for k in sorted(d):
            gs = d[k]
            ts = [x[0] for x in gs]
            rows.append({"k": k, "n": len(gs), "share": len(gs) / len(games), "mean": sum(ts) / len(ts),
                         "ci": ci(ts), "mull": sum(x[2] > 0 for x in gs) / len(gs),
                         "le5": sum(x[0] <= 5 for x in gs) / len(gs)})
        return rows

    # how the deck wins: one row per (dimension, value)
    ways = defaultdict(list)
    for g in games:
        r = g[5]
        if not r:
            ways[("Line", "Not infinite by turn 12")].append(g[0])
            continue
        unt = "+".join(sorted(r["untappers"]))
        frank = "frankenstein" in (r["line"] or "")
        ways[("Line", unt + (" (frankenstein)" if frank else ""))].append(g[0])
        ways[("Untapper", unt)].append(g[0])
        ways[("Loop type", "Frankenstein (regrowths re-buy untappers)" if frank else "Single loop")].append(g[0])
        ways[("Loop pays", "Breaks even: Peerless Recycling's gift draws them out" if r.get("net_per_loop") == 0
              else "Mana-positive")].append(g[0])
        k = r.get("keeper")
        ways[("Keeper of Progenitus", "Not used" if not k else ("Cast or tutored in the combo turn" if k != "on battlefield" else "Already on the battlefield"))].append(g[0])
        ways[("Card that regrows Shigeki", r["shigeki_regrowth"])].append(g[0])
        n_extra = len(r.get("extra_regrowths") or [])
        ways[("Extra regrowths in the loop", str(n_extra) if n_extra < 3 else "3+")].append(g[0])
        eq = r.get("equipment")
        ways[("Haste equipment used", eq.split(" from ")[0] if eq else "None needed")].append(g[0])
        ways[("Shigeki channelled to the command zone", "Yes" if r.get("czc") else "No")].append(g[0])
        ways[("A tutor found a piece this turn", "Yes" if g[6] else "No")].append(g[0])
    out["win_ways"] = [{"dimension": d, "value": v, "games": len(ts), "share": len(ts) / len(games),
                        "mean_turn": sum(ts) / len(ts)} for (d, v), ts in sorted(ways.items(), key=lambda kv: -len(kv[1]))]
    out["first7_lands"] = group(lambda g: sum(landish(by_uid[u]) for u in g[3]))
    out["first7_real_lands"] = group(lambda g: sum(by_uid[u].is_land for u in g[3]))
    out["kept_lands"] = group(lambda g: sum(landish(by_uid[u]) for u in g[4]))
    out["kept_size"] = group(lambda g: len(g[4]))
    # per card (one entry per distinct name; Forest = at least one Forest)
    names = sorted({c.name for c in deck})
    per = []
    for name in names:
        uids = {c.uid for c in deck if c.name == name}
        for field, idx in (("first7", 3), ("kept", 4)):
            pass
        row = {"name": name, "copies": len(uids), "kind": next(c.kind for c in deck if c.name == name)}
        for field, idx in (("first7", 3), ("kept", 4)):
            with_ = [g[0] for g in games if uids & set(g[idx])]
            without = [g[0] for g in games if not uids & set(g[idx])]
            if len(with_) < 30:
                continue
            m1, m0 = sum(with_) / len(with_), sum(without) / len(without)
            se = math.sqrt((ci(with_) / 1.96) ** 2 + (ci(without) / 1.96) ** 2)
            row[field] = {"n": len(with_), "share": len(with_) / len(games), "mean_with": m1, "mean_without": m0,
                          "delta": m1 - m0, "ci": 1.96 * se}
        per.append(row)
    out["cards"] = per
    Path(a.out).write_text(json.dumps(out, indent=1))
    print(f"mean {mean:.3f}; wrote {a.out}")


if __name__ == "__main__":
    main()

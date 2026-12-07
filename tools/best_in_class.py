"""Best in class: every modelled green or colorless card measured against a Forest in a deck, by category.

A card in the deck is replaced by a Forest (its value = the time it saves); a card not in the deck replaces a Forest.
All on the same seeds. The rule pilot ranks everything; the planner re-measures the top few per category.

    python3 tools/best_in_class.py decklist_gex.txt [--rule 60000] [--plan 8000] [--top 5]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from shigeki_sim import engine  # noqa: E402
from shigeki_sim.cards import KINDS, load_decklist, make_card  # noqa: E402
from shigeki_sim.opts import Opts  # noqa: E402


def category(c):
    k = c.kind
    cost = c.mv
    if k in ("untapper", "druid"):
        return "Combo untappers"
    if k in ("keeper", "heartbeat"):
        return "Mana doublers"
    if k in ("dork", "arbor", "joraga", "hierarch", "molt", "rock", "mox", "land_aura") and (cost <= 1 or c.p.get("suspend")):
        return "1-mana ramp"
    if k in ("rock", "land_aura", "dork", "fetch", "medallion", "explorer", "burgeoning", "wrenn", "cantrip"):
        return "Bigger ramp"
    if k == "regrowth":
        return "Regrowth"
    if k in ("tutor", "saga_tutor", "top_tutor"):
        return "Tutors"
    if k in ("haste_equip", "elixir", "shang_chi"):
        return "Haste"
    if k in ("mill", "shriekhorn", "mole_man"):
        return "Self-mill"
    if k == "land":
        return "Lands"
    return "Other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("decklist")
    ap.add_argument("--rule", type=int, default=60000)
    ap.add_argument("--plan", type=int, default=8000)
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--out", default="data/best_in_class.json")
    a = ap.parse_args()
    oracle = json.loads((ROOT / "data" / "oracle.json").read_text())
    deck, cmd = load_decklist(a.decklist, quiet=True)
    in_deck = {c.name for c in deck}

    def legal(n):
        o = oracle[n]
        cost = (o.get("mana_cost") or "") + "".join((f.get("mana_cost") or "") for f in (o.get("faces") or []))
        return not any(x in cost for x in ("{W", "{U", "{B", "{R", "/W", "/U", "/B", "/R"))
    pool = [n for n, (k, p) in KINDS.items()
            if k not in ("blank", "blank_land") and n not in ("Forest", cmd.name) and n in oracle and legal(n)]

    def measure(pilot, n, names):
        o = Opts(mc=False, plan=pilot == "plan")
        seeds = [41 * 1_000_003 + i for i in range(n)]
        cmd_json = engine.card_json(cmd, o)

        def run(d):
            r = engine.run({"task": "sim", "deck": [engine.card_json(c, o) for c in d], "commander": cmd_json,
                            "opts": engine.opts_json(o), "seeds": seeds, "jobs": 0})
            return [g[0] if g[0] is not None else o.max_turns + 1 for g in r["games"]]
        base = run(deck)
        out = {}
        for name in names:
            d = list(deck)
            if name in in_deck:
                i = next(k for k, c in enumerate(d) if c.name == name)
                d[i] = make_card("Forest", d[i].uid)
                diff = [x - y for x, y in zip(run(d), base)]  # + = the card saves time
            else:
                i = next(k for k, c in enumerate(d) if c.name == "Forest")
                d[i] = make_card(name, d[i].uid)
                diff = [y - x for x, y in zip(run(d), base)]
            m = sum(diff) / n
            sd = math.sqrt(sum((x - m) ** 2 for x in diff) / (n - 1))
            out[name] = (m, 1.96 * sd / math.sqrt(n))
            print(f"{pilot} {name}: {m:+.4f} ± {out[name][1]:.4f}", flush=True)
        return out

    rule = measure("rule", a.rule, pool)
    cats = {}
    for n in pool:
        cats.setdefault(category(make_card(n, 1)), []).append(n)
    top = [n for c, ns in cats.items() for n in sorted(ns, key=lambda n: -rule[n][0])[:a.top]]
    plan = measure("plan", a.plan, top)
    rows = []
    for c, ns in cats.items():
        for n in ns:
            rows.append({"category": c, "card": n, "in_deck": n in in_deck, "rule": rule[n][0], "rule_ci": rule[n][1],
                         "plan": plan[n][0] if n in plan else None, "plan_ci": plan[n][1] if n in plan else None})
    Path(a.out).write_text(json.dumps({"deck": a.decklist, "rule_games": a.rule, "plan_games": a.plan, "rows": rows},
                                      indent=1))
    for c, ns in cats.items():
        print(f"\n{c}")
        for n in sorted(ns, key=lambda n: -(plan[n][0] if n in plan else rule[n][0] - 10)):
            p = f"plan {plan[n][0]:+.3f} ± {plan[n][1]:.3f}" if n in plan else " " * 20
            print(f"  {'*' if n in in_deck else ' '} {n:42s} {p}   rule {rule[n][0]:+.3f}")


if __name__ == "__main__":
    main()

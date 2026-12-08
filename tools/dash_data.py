"""Build the deck-stats dashboard's data files (data/dash/*.json, each {rows, meta}) from the simulator.

    python3 tools/dash_data.py decklist_gex_v3.txt

Inputs: data/hand_stats_v3.json (tools/hand_stats.py), data/doe_curves_plan.json (tools/doe_curves.py), and
Rofellos's Gift swaps run here (rule pilot 60k and planner 12k, paired seeds)."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from shigeki_sim import engine  # noqa: E402
from shigeki_sim.cards import load_decklist, make_card  # noqa: E402
from shigeki_sim.opts import Opts  # noqa: E402

OUT = ROOT / "data" / "dash"
HAND = "hand_stats_v6.json"
CODE = {p: (ROOT / "tools" / p).read_text() for p in ("hand_stats.py", "doe_curves.py", "dash_data.py")}


def write(name, rows, inputs):
    OUT.mkdir(parents=True, exist_ok=True)
    meta = [{"label": f, "value": CODE[f], "type": "code", "lang": "python"} for f in ("dash_data.py",) + inputs]
    (OUT / f"{name}.json").write_text(json.dumps({"rows": rows, "meta": meta}, indent=1))


def paired(a, b):
    d = [x - y for x, y in zip(a, b)]
    n = len(d)
    m = sum(d) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1))
    return m, 1.96 * sd / math.sqrt(n)


def hand(decklist):
    h = json.loads((ROOT / "data" / HAND).read_text())
    n = h["games"]
    cum = 0
    rows = []
    for t, c in h["turns"]:
        cum += c
        rows.append({"turn": t, "games": c, "share": c / n, "cumulative": cum / n})
    write("kill_turns", rows, ("hand_stats.py",))
    write("summary", [{"games": n, "pilot": h["pilot"], "mean_turn": h["mean"], "ci": h["ci"],
                       "by_turn_4": sum(c for t, c in h["turns"] if t <= 4) / n,
                       "by_turn_5": sum(c for t, c in h["turns"] if t <= 5) / n,
                       "keep_7": dict(h["mulligans"]).get(0, 0) / n}], ("hand_stats.py",))
    write("mulligans", [{"mulligans": k, "games": c, "share": c / n} for k, c in h["mulligans"]], ("hand_stats.py",))
    write("combo_lines", [{"line": k, "games": c, "share": c / n} for k, c in h["lines"]], ("hand_stats.py",))
    for key in ("first7_lands", "kept_lands"):
        write(key, [{"lands": r["k"], "games": r["n"], "share": r["share"], "mean_turn": r["mean"],
                     "ci": r["ci"] or 0, "mulligan_rate": r["mull"], "by_turn_5": r["le5"]}
                    for r in h[key] if r["n"] >= 100], ("hand_stats.py",))
    mu = sum(t * c for t, c in h["turns"]) / n
    sd = math.sqrt(sum(c * (t - mu) ** 2 for t, c in h["turns"]) / (n - 1))
    rows = []
    for c in h["cards"]:
        if "first7" not in c or "kept" not in c:
            continue
        rows.append({"card": c["name"], "kind": c["kind"], "copies": c["copies"],
                     "first7_share": c["first7"]["share"], "first7_delta": c["first7"]["delta"],
                     "first7_ci": c["first7"]["ci"], "kept_share": c["kept"]["share"],
                     "kept_mean_turn": c["kept"]["mean_with"],
                     "kept_mean_ci": 1.96 * sd / math.sqrt(c["kept"]["n"]),  # the deck's sd as the spread
                     "kept_delta": c["kept"]["delta"],
                     "kept_ci": c["kept"]["ci"]})
    write("cards", rows, ("hand_stats.py",))
    write("win_ways", h["win_ways"], ("hand_stats.py",))


def curves():
    data = json.loads((ROOT / "data" / "doe_curves_plan.json").read_text())
    cats = ["ramp1", "big_ramp", "regrowth", "tutor", "haste", "mill"]
    label = {"ramp1": "1-mana ramp (with Halfling)", "big_ramp": "Bigger ramp", "regrowth": "Regrowth",
             "tutor": "Tutors", "haste": "Haste", "mill": "Self-mill"}
    centre = (8, 3, 10, 9, 5, 1)
    base = data[",".join(map(str, centre))]
    rows = []
    for key, ts in data.items():
        x = tuple(int(v) for v in key.split(","))
        diff = [i for i in range(6) if x[i] != centre[i]]
        for i in (diff or range(6)):
            if len(diff) > 1:
                continue
            m, ci = paired(ts, base)
            count = x[i] + (1 if cats[i] == "ramp1" else 0)
            rows.append({"category": label[cats[i]], "count": count, "delta": m, "ci": ci,
                         "forests": 78 - sum(x), "centre": not diff})
    rows.sort(key=lambda r: (r["category"], r["count"]))
    write("composition_curves", rows, ("doe_curves.py",))


def flex(decklist):
    """The flex slot (Reap) in pods without black permanents, and Reap with 1 or 2 of them, paired seeds."""
    deck, cmd = load_decklist(str(ROOT / decklist), quiet=True)
    rows = []
    for pilot, n in (("rule", 60000), ("plan", 12000)):
        seeds = [29 * 1_000_003 + i for i in range(n)]

        def run(d, black=0):
            o = Opts(mc=False, plan=pilot == "plan", black_permanents=black)
            r = engine.run({"task": "sim", "deck": [engine.card_json(c, o) for c in d],
                            "commander": engine.card_json(cmd, o), "opts": engine.opts_json(o), "seeds": seeds,
                            "jobs": 0})
            return [g[0] if g[0] is not None else o.max_turns + 1 for g in r["games"]]
        base = run(deck)
        i = next(k for k, c in enumerate(deck) if c.name == "Reap")
        rows.append({"option": "Reap, no black permanents", "pilot": pilot, "games": n, "delta": 0.0, "ci": 0.0,
                     "mean_turn": sum(base) / n})
        for label, card, black in (("Reap, 1 black permanent", "Reap", 1), ("Reap, 2 black permanents", "Reap", 2),
                                   ("Road of Return", "Road of Return", 0), ("Survivors' Bond", "Survivors' Bond", 0),
                                   ("Wildwood Rebirth", "Wildwood Rebirth", 0)):
            d = list(deck)
            d[i] = make_card(card, d[i].uid)
            t = run(d, black)
            m, ci = paired(t, base)
            rows.append({"option": label, "pilot": pilot, "games": n, "delta": m, "ci": ci, "mean_turn": sum(t) / n})
            print(pilot, label, f"{m:+.4f} ± {ci:.4f}", flush=True)
    write("flex_slot", rows, ())


CATEGORIES = [
    # category, Goldwyn's range, the planner curves' flat range (None: not measured), cards
    ("Lands", "~42 (39 is hard)", (42, 42), None, ["Forest"] * 36 + ["Strip Mine", "Ominous Cemetery"]),
    ("1-mana ramp", "10-15", (10, 15), (9, 13), ["Birds of Paradise", "Boreal Druid", "Delighted Halfling", "Elvish Mystic",
     "Fyndhorn Elves", "Llanowar Elves", "Arbor Elf", "Joraga Treespeaker", "Rift Sower", "Utopia Sprawl", "Wild Growth",
     "Sol Ring"]),
    ("Bigger ramp", "5-7", (5, 7), (2, 5), ["Overgrowth", "Emerald Medallion"]),
    ("Mana doublers", "1-2", (1, 2), None, ["Keeper of Progenitus"]),
    ("Combo untappers", "3", (3, 3), None, ["Early Harvest", "Rude Awakening", "Llanowar Druid"]),
    ("Regrowth effects", "9-11", (9, 11), (9, 13), ["Bala Ged Recovery // Bala Ged Sanctuary", "Call Damage Control",
     "Evolution Charm", "Grapple with the Past", "Peerless Recycling", "Regrowth", "Revive", "Rofellos's Gift",
     "Say Its Name", "True Ancestry", "Reap"]),
    ("Tutors", "4-10", (4, 10), (9, 11), ["Analyze the Pollen", "Archdruid's Charm", "Celestial Reunion", "Chord of Calling",
     "Shared Summons", "Summoner's Pact", "Time of Need", "Traverse the Ulvenwald", "Uncage the Menagerie", "Worldly Tutor"]),
    ("Haste enablers", "5 (3 with Shang-Chi)", (3, 5), (4, 6), ["Shang-Chi, Master of Kung Fu", "Lightning Greaves",
     "Lavaspur Boots", "Skateboard", "Thousand-Year Elixir"]),
    ("Self-mill", "12+", (12, 12), (0, 2), ["Malevolent Rumble", "Midnight Tilling", "Something Worth Saving", "Winding Way",
     "Shriekhorn"]),
    ("Interaction", "3+ each kind (9+)", (9, 9), None, ["Beast Within", "All Is Dust", "Wear Down", "Lizard, Connors's Curse",
     "Scavenging Ooze", "Voracious Varmint"]),
    ("Fogs and defence", "0-2 fogs", (0, 2), None, ["Spore Frog", "Elephant Grass", "Glacial Chasm", "Crop Rotation"]),
    ("Protection", "", None, None, ["Dosan the Falling Leaf", "Veil of Summer"]),
]


def categories(decklist):
    deck, cmd = load_decklist(str(ROOT / decklist), quiet=True)
    names = sorted(c.name for c in deck)
    listed = sorted(n for *_, cards in CATEGORIES for n in cards)
    assert names == listed, (set(names) ^ set(listed))
    rows = []
    for cat, gold, grange, srange, cards in CATEGORIES:
        rows.append({"category": cat, "count": len(cards), "goldwyn": gold,
                     "goldwyn_low": grange[0] if grange else None, "goldwyn_high": grange[1] if grange else None,
                     "sim_low": srange[0] if srange else None, "sim_high": srange[1] if srange else None,
                     "cards": ", ".join(sorted(set(cards), key=cards.index)) if cat != "Lands" else
                     "36 Forest, Strip Mine, Ominous Cemetery (+ Bala Ged, Traverse, Analyze: 41)"})
    write("categories", rows, ())


def gift(decklist):
    deck, cmd = load_decklist(str(ROOT / decklist), quiet=True)
    regrowths = [c.name for c in deck if c.kind == "regrowth"] + ["Forest"]
    rows = []
    for pilot, n in (("rule", 60000), ("plan", 12000)):
        o = Opts(mc=False, plan=pilot == "plan")
        seeds = [13 * 1_000_003 + i for i in range(n)]

        def run(d):
            r = engine.run({"task": "sim", "deck": [engine.card_json(c, o) for c in d],
                            "commander": engine.card_json(cmd, o), "opts": engine.opts_json(o), "seeds": seeds,
                            "jobs": 0})
            return [g[0] if g[0] is not None else o.max_turns + 1 for g in r["games"]]
        base = run(deck)
        names = regrowths if pilot == "rule" else ["Road of Return", "Evolution Charm", "True Ancestry"]
        for name in names:
            i = next(k for k, c in enumerate(deck) if c.name == name)
            d = list(deck)
            d[i] = make_card("Rofellos's Gift", d[i].uid)
            m, ci = paired(run(d), base)  # + = slower with the Gift
            rows.append({"replaced": name, "pilot": "rule" if pilot == "rule" else "planner", "games": n,
                         "delta": m, "ci": ci})
            print(pilot, name, f"{m:+.4f} ± {ci:.4f}", flush=True)
    write("rofellos_gift", rows, ())


def lists():
    """Monte Carlo pilot, 4000 games each, seed 21 (same seeds for every list), as printed by
    `python3 -m shigeki_sim <lists...> -n 4000 --seed 21` and saved in data/runs/."""
    import re
    names = {"decklist_gex.txt": None, "decklist_gex_v2.txt": "v2 (6-card change)",
             "decklist_gex_optimized.txt": "Optimized (search)", "decklist_other.txt": "Third player's list",
             "v_molt_skate.txt": "v3 (Skateboard over Molt Tender)",
             "v_both.txt": "v3 − Rift Sower + Forest", "v4_road.txt": "v4, Road of Return in the Reap slot",
             "decklist_gex_v5.txt": "skip"}
    rows = []
    for f, first in (("mc_lists_seed21.txt", "Previous list"), ("mc_v3_seed21.txt", "List before v3"),
                     ("mc_v4_seed21.txt", "v4"), ("mc_v5_seed21.txt", "v5"),
                     ("mc_v6_seed21.txt", "v6 (main list)")):
        text = (ROOT / "data" / "runs" / f).read_text()
        for m in re.finditer(r"=== (\S+)\s+\((\d+) games\)\nmean turn to infinite: ([\d.]+) ± ([\d.]+)", text):
            base = m.group(1).split("/")[-1]
            if names.get(base) == "skip":
                continue  # v5 again (in the v6 run): already its own row
            rows.append({"list": names.get(base) or first, "games": int(m.group(2)),
                         "mean_turn": float(m.group(3)), "ci": float(m.group(4)), "run": f})
    write("lists", rows, ())


if __name__ == "__main__":
    deck = sys.argv[1] if len(sys.argv) > 1 else "decklist_gex_v3.txt"
    lists()
    curves()
    categories(deck)
    hand(deck)
    flex(deck)

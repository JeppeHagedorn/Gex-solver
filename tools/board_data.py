"""Data for the game viewer's Stats tab (v6 against Goldwyn's list): data/board/stats.json.

    python3 tools/board_data.py

Inputs, per deck (gex = decklist_gex.txt, goldwyn = decklist.txt), all made by tools/board_runs.sh:
  data/board/handmc_<deck>.json      tools/hand_stats.py, Monte Carlo pilot (the viewer's), 5,000 games, seed 17
  data/board/hand_<deck>.json        tools/hand_stats.py, planner pilot, 40,000 games, seed 17 (cross-check)
  data/board/value_rule_<deck>.txt   tools/card_value.py, rule pilot, 40,000 paired games per card
  data/board/value_plan_<deck>.txt   tools/card_value.py, planner pilot, 6,000 paired games per card

viz.py serves the file at /api/stats; tools/build_site.py puts it in site.json for the static site.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from shigeki_sim import engine  # noqa: E402
B = ROOT / "data" / "board"
DECKS = (("gex", "v6 (your list)", "decklist_gex.txt"), ("goldwyn", "Goldwyn's list", "decklist.txt"))
MAX_TURNS = 12


def turns_list(h):
    out = []
    for t, c in h["turns"]:
        out += [t] * c
    return out


def quantile(xs, q):
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def values(deck, pilot):
    rows = []
    for line in (B / f"value_{pilot}_{deck}.txt").read_text().splitlines():
        m = re.match(r"\s*([+-][\d.]+)\s+±([\d.]+)\s+(\d+)\s*/\s*(\d+)\s+(.+)$", line)
        if m:
            rows.append({"delta": float(m.group(1)), "ci": float(m.group(2)), "slower": int(m.group(3)),
                         "faster": int(m.group(4)), "card": m.group(5).strip()})
    return rows


def main():
    summary, kill, ways, lands, cards = [], [], [], [], []
    for deck, label, _ in DECKS:
        h = json.loads((B / f"handmc_{deck}.json").read_text())
        hp = json.loads((B / f"hand_{deck}.json").read_text())
        ts = sorted(turns_list(h))
        n = len(ts)
        mean = sum(ts) / n
        sd = math.sqrt(sum((t - mean) ** 2 for t in ts) / (n - 1))
        mulls = dict((int(k), c) for k, c in h["mulligans"])
        summary.append({
            "deck": deck, "list": label, "games": n, "pilot": "Monte Carlo",
            "mean_turn": round(mean, 4), "ci": round(1.96 * sd / math.sqrt(n), 4), "sd": round(sd, 3),
            "median": quantile(ts, 0.5), "p10": quantile(ts, 0.1), "p90": quantile(ts, 0.9),
            "by_turn_4": round(sum(t <= 4 for t in ts) / n, 4), "by_turn_5": round(sum(t <= 5 for t in ts) / n, 4),
            "by_turn_6": round(sum(t <= 6 for t in ts) / n, 4),
            "not_by_12": round(sum(t > MAX_TURNS for t in ts) / n, 4),
            "keep_7": round(mulls.get(0, 0) / n, 4),
            "mean_mulligans": round(sum(k * c for k, c in mulls.items()) / n, 3),
            "plan_mean_turn": round(hp["mean"], 4), "plan_ci": round(hp["ci"], 4), "plan_games": hp["games"],
        })
        cum = 0
        for t, c in h["turns"]:
            cum += c
            kill.append({"deck": deck, "list": label, "turn": t if t <= MAX_TURNS else "never",
                         "games": c, "share": round(c / n, 4), "cumulative": round(cum / n, 4)})
        for r in h["win_ways"]:
            ways.append({"deck": deck, "list": label, "dimension": r["dimension"], "value": r["value"],
                         "games": r["games"], "share": round(r["share"], 4), "mean_turn": round(r["mean_turn"], 3)})
        for r in h["first7_lands"]:
            if r["n"] >= 200:
                lands.append({"deck": deck, "list": label, "lands": r["k"], "games": r["n"],
                              "share": round(r["share"], 4), "mean_turn": round(r["mean"], 3),
                              "ci": round(r["ci"] or 0, 3)})
        for pilot, games in (("rule", 40000), ("plan", 6000)):
            for r in values(deck, pilot):
                cards.append({"deck": deck, "list": label, "pilot": "rule" if pilot == "rule" else "planner",
                              "games": games, **r})
    import datetime
    out = {"made": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"),
           "decks": [{"key": d, "list": label, "file": f, "source": engine.source_hash(ROOT / f)} for d, label, f in DECKS],
           "summary": summary, "kill_turns": kill, "win_ways": ways, "first7_lands": lands, "card_value": cards}
    (B / "stats.json").write_text(json.dumps(out, separators=(",", ":")))
    print({k["deck"]: (k["mean_turn"], k["plan_mean_turn"]) for k in summary}, len(cards), "card rows")

if __name__ == "__main__":
    main()

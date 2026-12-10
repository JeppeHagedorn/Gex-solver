"""Combo puzzles for the viewer: positions from simulated games where you decide whether you can go infinite this turn.

    python3 tools/puzzles.py decklist_gex.txt [-n 4000] [--yes 240] [--no 120]

"Yes" puzzles: the board at the start of a winning turn (land drop made, mana floating). The answer is the loop the
solver found and the engine's plays that turn. Turns whose win needed a random reveal (a Shigeki spin, a mill, a draw)
are left out, since the player couldn't know the outcome. "No" puzzles: the same point on the turn before a win,
when the closest loop is a few mana short (the solver's diagnosis). Games use the planner pilot with the viewer's
default options, so "Open the game" in the viewer replays exactly the same game (Monte Carlo off).

Writes data/puzzles/<deck file name>.json (the viewer's /api/puzzles and tools/build_site.py read it).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from shigeki_sim import engine  # noqa: E402
from shigeki_sim.cards import load_decklist  # noqa: E402
from shigeki_sim.opts import Opts  # noqa: E402

RANDOM = ("spin Shigeki", "milled", "draw", "reveal", "suspend resolves", "Shriekhorn")


def board(st):
    st = dict(st)
    st["result"] = None
    st["diag"] = {}
    st["lib_top"] = []  # the player doesn't know the library's order
    return st


def turn_span(steps, turn):
    head = next((i for i, s in enumerate(steps) if s["text"] == f"=== TURN {turn} ===" or
                 s["text"].startswith(f"=== TURN {turn} ===")), None)
    if head is None:
        return None
    end = next((i for i in range(head + 1, len(steps)) if steps[i]["text"].startswith("=== TURN")), len(steps))
    tap = next((i for i in range(head + 1, end) if steps[i]["text"].startswith("tap everything")), None)
    return head, tap, end


def out_path(decklist):
    return ROOT / "data" / "puzzles" / (Path(decklist).stem + ".json")


def current(decklist):
    """True when the deck's puzzle file was made from this decklist and this engine."""
    f = out_path(decklist)
    return f.exists() and json.loads(f.read_text()).get("source") == engine.source_hash(decklist)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("decklist")
    ap.add_argument("-n", type=int, default=4000)
    ap.add_argument("--yes", type=int, default=240)
    ap.add_argument("--no", type=int, default=120)
    ap.add_argument("--seed", type=int, default=91)
    a = ap.parse_args(argv)
    o = Opts(mc=False, plan=True)
    deck, cmd = load_decklist(a.decklist, quiet=True)
    seeds = [a.seed * 1_000_003 + i for i in range(a.n)]
    yes, no = [], []
    for k in range(0, a.n, 500):
        r = engine.run({"task": "traces", "deck": [engine.card_json(c, o) for c in deck],
                        "commander": engine.card_json(cmd, o), "opts": engine.opts_json(o),
                        "seeds": seeds[k:k + 500], "jobs": 0, "snaps": True})
        for seed, g in zip(seeds[k:k + 500], r["games"]):
            turn, steps = g["game"][0], g["steps"]
            if not turn:
                continue
            win = next((i for i, s in enumerate(steps) if s["text"].startswith("***")), None)
            span = turn_span(steps, turn)
            if win is not None and span and span[1] is not None and span[1] < win:
                plays = [s["text"] for s in steps[span[1] + 1:win]]
                if not any(t in p for p in plays for t in RANDOM):
                    res = steps[win]["result"]
                    yes.append({"seed": seed, "turn": turn, "answer": True, "state": board(steps[span[1]]),
                                "plays": plays, "result": res, "frankenstein": "frankenstein" in res["line"],
                                "extras": len(res.get("extra_regrowths") or [])})
            if turn >= 4:
                span = turn_span(steps, turn - 1)
                if span and span[1] is not None:
                    d = steps[span[1]].get("diag") or {}
                    if d.get("best_loop") and d.get("best_net") is not None and d["best_net"] >= -6:
                        no.append({"seed": seed, "turn": turn - 1, "answer": False, "state": board(steps[span[1]]),
                                   "plays": [s["text"] for s in steps[span[1] + 1:span[2]]], "won_turn": turn,
                                   "best_loop": d["best_loop"], "best_net": d["best_net"],
                                   "blocker": d.get("blocker", "")})
        print(f"{min(k + 500, a.n)}/{a.n} games: {len(yes)} yes, {len(no)} no candidates", flush=True)
    rng = random.Random(a.seed)
    rng.shuffle(yes)
    rng.shuffle(no)
    puzzles = yes[:a.yes] + no[:a.no]
    rng.shuffle(puzzles)
    for i, p in enumerate(puzzles):
        p["id"] = i + 1
    out = out_path(a.decklist)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"deck": a.decklist, "pilot": "planner", "commander_uid": cmd.uid,
                               "source": engine.source_hash(a.decklist), "puzzles": puzzles}, separators=(",", ":")))
    fr = sum(p.get("frankenstein", False) for p in puzzles)
    print(f"wrote {out}: {len(puzzles)} puzzles ({sum(p['answer'] for p in puzzles)} yes, {fr} frankenstein), "
          f"{out.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()

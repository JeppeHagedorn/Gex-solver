"""Deck composition as a design of experiments: how many of each category (Goldwyn's: 1-mana ramp, bigger ramp,
regrowth, tutors, haste, self-mill; Forests fill the rest) makes the deck fastest.

A deck is a vector of category counts; each category is filled best card first (ORDER, measured one card at a time
against a Forest). The fixed slots (FIXED: combo pieces, interaction, utility lands) never change. Random decks are
sampled inside BOUNDS, each played on the same seeds (common random numbers), a full quadratic surface in the six
free counts is fitted (Forests = the rest, a mixture design), and the best integer deck on the surface is reported
with the cost of moving one card away from it in each category.

    python3 tools/doe.py [--points 600] [--games 20000] [--pilot rule|plan] [--out data/doe_rule.json]
    python3 tools/doe.py --fit data/doe_rule.json            # refit / report only
    python3 tools/doe.py --deck 41,9,3,11,9,5,1               # build one deck file from counts
"""
from __future__ import annotations

import argparse
import itertools
import json
import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shigeki_sim import engine  # noqa: E402
from shigeki_sim.cards import make_card  # noqa: E402
from shigeki_sim.opts import Opts  # noqa: E402

COMMANDER = "Shigeki, Jukai Visionary"
FIXED = [
    # combo pieces
    "Keeper of Progenitus", "Early Harvest", "Rude Awakening", "Llanowar Druid",
    # interaction, fogs, protection, loopers (worth nothing in a goldfish; the owner's choice)
    "All Is Dust", "Beast Within", "Crop Rotation", "Elephant Grass", "Glacial Chasm", "Lizard, Connors's Curse",
    "Reap", "Wear Down", "Dosan the Falling Leaf", "Veil of Summer", "Spore Frog", "Scavenging Ooze",
    "Voracious Varmint",
    # utility lands
    "Strip Mine", "Ominous Cemetery", "Trenchpost",
]
# best first (values against a Forest, tools/categories.py)
ORDER = {
    "ramp1": ["Sol Ring", "Utopia Sprawl", "Joraga Treespeaker", "Wild Growth", "Arbor Elf", "Search for Tomorrow",
              "Elvish Mystic", "Fyndhorn Elves", "Llanowar Elves", "Fertile Ground", "Wolfwillow Haven",
              "Shimmerwilds Growth", "Boreal Druid", "Birds of Paradise", "Delighted Halfling", "Molt Tender"],
    "big_ramp": ["Overgrowth", "Emerald Medallion", "Market Festival", "Dawn's Reflection", "Harrow", "Explore",
                 "Rift Sower", "Far Wanderings", "Untamed Wilds", "Sakura-Tribe Elder", "Wrenn and Seven"],
    "regrowth": ["Peerless Recycling", "Call Damage Control", "Say Its Name", "Pull Through the Weft", "Regrowth",
                 "Grapple with the Past", "Revive", "Bala Ged Recovery // Bala Ged Sanctuary", "True Ancestry",
                 "Road of Return", "Evolution Charm", "Verdant Confluence", "Recollect", "Dryad's Revival",
                 "Nature's Spiral", "Revive the Shire", "Unnatural Restoration", "Survivors' Bond",
                 "Wildwood Rebirth"],
    "tutor": ["Celestial Reunion", "Traverse the Ulvenwald", "Time of Need", "Uncage the Menagerie",
              "Shared Summons", "Summoner's Pact", "Chord of Calling", "Analyze the Pollen", "Archdruid's Charm",
              "Worldly Tutor", "Weird Harvest"],
    "haste": ["Shang-Chi, Master of Kung Fu", "Lightning Greaves", "Lavaspur Boots", "Skateboard", "Ring of Valkas",
              "Thousand-Year Elixir", "Surrak and Goreclaw"],
    "mill": ["Malevolent Rumble", "Dredger's Insight", "Midnight Tilling", "Something Worth Saving", "Cache Grab",
             "Satyr Wayfinder", "Town Greeter", "Winding Way", "Mulch", "Roots of Wisdom", "Shriekhorn",
             "Return of the Mole Man", "Aftermath Analyst"],
}
CATS = list(ORDER)
BOUNDS = {"ramp1": (3, 16), "big_ramp": (0, 8), "regrowth": (4, 14), "tutor": (3, 11), "haste": (1, 7),
          "mill": (0, 10)}
FOREST_BOUNDS = (28, 46)
FREE = 99 - len(FIXED)  # Forests + the six categories


def forests(x):
    return FREE - sum(x)


def deck_names(x):
    names = list(FIXED)
    for cat, k in zip(CATS, x):
        names += ORDER[cat][:k]
    names += ["Forest"] * forests(x)
    assert len(names) == 99
    return names


def features(X):
    X = np.asarray(X, float)
    cols = [np.ones(len(X))] + [X[:, i] for i in range(X.shape[1])]
    cols += [X[:, i] * X[:, j] for i, j in itertools.combinations_with_replacement(range(X.shape[1]), 2)]
    return np.column_stack(cols)


def sample(n, rng):
    pts = set()
    while len(pts) < n:
        x = tuple(rng.randint(*BOUNDS[c]) for c in CATS)
        if FOREST_BOUNDS[0] <= forests(x) <= FOREST_BOUNDS[1]:
            pts.add(x)
    return sorted(pts)


def fit(data):
    X = [d["x"] for d in data]
    y = np.array([d["mean"] for d in data])
    F = features(X)
    beta, *_ = np.linalg.lstsq(F, y, rcond=None)
    resid = y - F @ beta
    dof = len(y) - F.shape[1]
    s2 = resid @ resid / dof
    cov = s2 * np.linalg.pinv(F.T @ F)
    return beta, cov, resid, dof


def predict(beta, cov, X):
    F = features(X)
    return F @ beta, np.sqrt(np.einsum("ij,jk,ik->i", F, cov, F))


def grid():
    ranges = [range(BOUNDS[c][0], BOUNDS[c][1] + 1) for c in CATS]
    return [x for x in itertools.product(*ranges) if FOREST_BOUNDS[0] <= forests(x) <= FOREST_BOUNDS[1]]


def report(data):
    beta, cov, resid, dof = fit(data)
    y = np.array([d["mean"] for d in data])
    se_pt = np.mean([d["se"] for d in data])
    print(f"{len(data)} decks; fitted surface: residual sd {resid.std(ddof=0):.4f} vs simulation noise {se_pt:.4f} "
          f"per deck (lack of fit if clearly bigger); R^2 {1 - resid.var() / y.var():.3f}")
    G = grid()
    mu, se = predict(beta, cov, G)
    order = np.argsort(mu)
    print("\nbest decks on the surface (Forests, " + ", ".join(CATS) + "): predicted mean ± se")
    for i in order[:8]:
        print(f"  {forests(G[i]):2d} {G[i]}  {mu[i]:.3f} ± {se[i]:.3f}")
    best = G[order[0]]
    print("\nmoving one card away from the best deck (Forest as the other side), predicted cost in turns:")
    for k, c in enumerate(CATS):
        row = []
        for dk in (-3, -2, -1, 1, 2, 3):
            x = list(best)
            x[k] += dk
            if BOUNDS[c][0] <= x[k] <= BOUNDS[c][1] and FOREST_BOUNDS[0] <= forests(x) <= FOREST_BOUNDS[1]:
                m, _ = predict(beta, cov, [x])
                row.append(f"{dk:+d}: {m[0] - mu[order[0]]:+.3f}")
        print(f"  {c:9s} at {best[k]:2d}   " + "  ".join(row))
    return [G[i] for i in order[:8]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--points", type=int, default=600)
    ap.add_argument("--games", type=int, default=20000)
    ap.add_argument("--pilot", choices=("rule", "plan"), default="rule")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default="data/doe_rule.json")
    ap.add_argument("--fit")
    ap.add_argument("--deck")
    ap.add_argument("--extra", default="", help="semicolon-separated count vectors to include, e.g. 12,4,10,8,4,6")
    ap.add_argument("--bounds", default="", help="narrower sampling box, e.g. forest=33:44,ramp1=6:14")
    a = ap.parse_args()
    global FOREST_BOUNDS
    for item in filter(None, a.bounds.split(",")):
        k, v = item.split("=")
        lo, hi = (int(t) for t in v.split(":"))
        if k == "forest":
            FOREST_BOUNDS = (lo, hi)
        else:
            BOUNDS[k] = (lo, hi)
    if a.deck:
        x = tuple(int(v) for v in a.deck.split(","))
        x = x[1:] if len(x) == len(CATS) + 1 else x
        from collections import Counter
        cnt = Counter(deck_names(x))
        print("".join(f"{v} {k}\n" for k, v in sorted(cnt.items())) + f"\n1 {COMMANDER}")
        return
    if a.fit:
        report(json.loads(Path(a.fit).read_text()))
        return
    opts = Opts(mc=False, plan=a.pilot == "plan")
    cmd = engine.card_json(make_card(COMMANDER, 0), opts)
    seeds = [a.seed * 7_000_003 + i for i in range(a.games)]
    rng = random.Random(a.seed)
    pts = sample(a.points, rng)
    for e in filter(None, a.extra.split(";")):
        pts.insert(0, tuple(int(v) for v in e.split(",")))
    out = Path(a.out)
    data = json.loads(out.read_text()) if out.exists() else []
    done = {tuple(d["x"]) for d in data}
    max_t = opts.max_turns + 1
    for n, x in enumerate(pts):
        if x in done:
            continue
        deck = [engine.card_json(make_card(name, i + 1), opts) for i, name in enumerate(deck_names(x))]
        res = engine.run({"task": "sim", "deck": deck, "commander": cmd, "opts": engine.opts_json(opts),
                          "seeds": seeds, "jobs": 0})
        t = np.array([g[0] if g[0] is not None else max_t for g in res["games"]], float)
        data.append({"x": list(x), "mean": float(t.mean()), "se": float(t.std(ddof=1) / np.sqrt(len(t)))})
        if n % 25 == 0:
            out.write_text(json.dumps(data))
            print(f"{n}/{len(pts)} {forests(x)} {x} {t.mean():.3f}", flush=True)
    out.write_text(json.dumps(data))
    report(data)


if __name__ == "__main__":
    main()

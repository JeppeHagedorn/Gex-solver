"""The fastest Shigeki deck when cards are generic: unlimited copies of one archetype per category.

A deck is the four combo pieces (Keeper of Progenitus, Early Harvest, Rude Awakening, Llanowar Druid), `--blanks`
interaction slots that do nothing, and counts of seven generic categories; Forests fill the rest of the 99. Each
generic card is an existing engine kind with made-up cost and types (ARCH), so no card pool limits a category:
the result says how many of each the deck *wants*, and the price list says what one more card of each archetype
(or the same card a mana cheaper / dearer) is worth.

    python3 tools/generic.py prices [--pilot plan] [--games 20000]         # one card of each archetype for a Forest
    python3 tools/generic.py doe --blanks 0 [--points 400] [--games 20000] [--pilot rule] [--out data/generic_doe.json]
                                 [--bounds forest=26:40,ramp1=10:20]       # a narrower box fits far better
    python3 tools/generic.py fit data/generic_doe.json [--bounds ...]
    python3 tools/generic.py curves --centre 12,2,2,10,10,5,2 --blanks 0 [--pilot plan] [--games 10000]
    python3 tools/generic.py climb --centre 12,2,2,10,10,5,2 --blanks 0   # paired local search (one-card moves)
    python3 tools/generic.py climb --centre 8,0,1,10,12,5,0 --blanks 13 --fill ramp2=aura2 --bounds ramp2=0:3,ramp3=0:1 \
        --core "Sol Ring;Shang-Chi, Master of Kung Fu;Wild Growth;Utopia Sprawl"   # the real supply of auras
    python3 tools/generic.py eval 12,2,2,10,10,5,2 --blanks 13 [--pilot mc] # one deck (counts in CATS order)
    python3 tools/generic.py v4                                            # v4 against its generic twin
"""
from __future__ import annotations

import argparse
import itertools
import json
import random
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shigeki_sim import engine  # noqa: E402
from shigeki_sim.cards import make_card  # noqa: E402
from shigeki_sim.opts import Opts  # noqa: E402

COMMANDER = "Shigeki, Jukai Visionary"
CORE = ["Keeper of Progenitus", "Early Harvest", "Rude Awakening", "Llanowar Druid"]

# archetype -> (mana cost, type line, kind, params)
ARCH = {
    # interaction / protection: never cast
    "blank": ("{1}{G}", "Instant", "blank", {}),
    # --- 1-mana ramp
    "dork": ("{G}", "Creature — Elf Druid", "dork", {"mana": 1}),
    "aura1": ("{G}", "Enchantment — Aura", "land_aura", {"bonus": 1}),
    # --- 2-mana ramp
    "lore2": ("{1}{G}", "Sorcery", "fetch", {"n": 1, "forest_search": True}),      # a Forest, untapped
    "rampant2": ("{1}{G}", "Sorcery", "fetch", {"n": 1, "tapped": True}),          # a basic, tapped
    "dork2": ("{1}{G}", "Creature — Elf Druid", "dork", {"mana": 1}),
    "aura2": ("{1}{G}", "Enchantment — Aura", "land_aura", {"bonus": 1}),
    # --- 3-mana ramp
    "aura3": ("{2}{G}", "Enchantment — Aura", "land_aura", {"bonus": 2}),
    "cultivate3": ("{2}{G}", "Sorcery", "fetch", {"n": 1, "tapped": True, "to_hand": 1}),
    "harrow3": ("{2}{G}", "Instant", "fetch", {"n": 2, "sac_land": True}),
    "aura4": ("{3}{G}", "Enchantment — Aura", "land_aura", {"bonus": 2}),
    "claim4": ("{3}{G}", "Sorcery", "fetch", {"n": 2, "forest_search": True}),
    # Far Wanderings without threshold / with it always on (the real card lies between the two)
    "wander_never": ("{2}{G}", "Sorcery", "fetch", {"n": 1, "tapped": True}),
    "wander_always": ("{2}{G}", "Sorcery", "fetch", {"n": 3, "tapped": True}),
    # --- regrowth
    "regrowth": ("{1}{G}", "Sorcery", "regrowth", {"target": "any"}),
    "regrowth1": ("{G}", "Sorcery", "regrowth", {"target": "any"}),
    "regrowth3": ("{2}{G}", "Sorcery", "regrowth", {"target": "any"}),
    "regrowth_perm": ("{1}{G}", "Sorcery", "regrowth", {"target": "permanent"}),
    "regrowth_creature": ("{1}{G}", "Sorcery", "regrowth", {"target": "creature"}),
    "regrowth_x2": ("{2}{G}", "Sorcery", "regrowth", {"target": "permanent", "slots": 2}),
    "regrowth_mill": ("{1}{G}", "Instant", "regrowth", {"target": "creature_land", "mill": 3}),
    # --- tutor: a creature to hand
    "tutor": ("{1}{G}", "Sorcery", "tutor", {"mode": "creature"}),
    "tutor1": ("{G}", "Sorcery", "tutor", {"mode": "creature"}),
    "tutor3": ("{2}{G}", "Sorcery", "tutor", {"mode": "creature"}),
    "tutor4": ("{3}{G}", "Sorcery", "tutor", {"mode": "creature"}),
    # --- haste
    "haste": ("{1}", "Artifact — Equipment", "haste_equip", {"equip": 1}),
    "haste_2_0": ("{2}", "Artifact — Equipment", "haste_equip", {"equip": 0}),
    "haste_2_1": ("{2}", "Artifact — Equipment", "haste_equip", {"equip": 1}),
    "haste_3_1": ("{3}", "Artifact — Equipment", "haste_equip", {"equip": 1}),
    "haste_static3": ("{3}", "Artifact", "elixir", {}),
    # --- self-mill: four cards, take a permanent
    "mill": ("{1}{G}", "Sorcery", "mill", {"n": 4, "take": "permanent"}),
    "mill1": ("{G}", "Sorcery", "mill", {"n": 4, "take": "permanent"}),
    "mill_lands": ("{1}{G}", "Sorcery", "mill", {"n": 4, "take": "lands_all"}),
    "mill_creature": ("{1}{G}", "Creature — Satyr", "mill", {"n": 4, "take": "land"}),
    "mill_spawn": ("{1}{G}", "Sorcery", "mill", {"n": 4, "take": "permanent", "spawn": 1}),
}
# the seven categories and the archetype each is filled with
CATS = ["ramp1", "ramp2", "ramp3", "regrowth", "tutor", "haste", "mill"]
FILL = {"ramp1": "dork", "ramp2": "lore2", "ramp3": "aura3", "regrowth": "regrowth", "tutor": "tutor",
        "haste": "haste", "mill": "mill"}
BOUNDS = {"ramp1": (4, 22), "ramp2": (0, 10), "ramp3": (0, 8), "regrowth": (4, 20), "tutor": (2, 18),
          "haste": (1, 10), "mill": (0, 8)}
FOREST_BOUNDS = (26, 46)
CAPS = {}  # category -> (lo, hi) given with --bounds: the local search stays inside them (a real card pool's supply)
# v4 (decklist_gex.txt) by category: 13 interaction slots, 40 lands
V4 = (11, 2, 2, 10, 10, 5, 2)
V4_BLANKS = 13


def generic_card(arch, uid):
    cost, type_line, kind, p = ARCH[arch]
    syms = cost.strip("{}").split("}{") if cost else []
    gen = sum(int(s) for s in syms if s.isdigit())
    green = sum(1 for s in syms if s == "G")
    left, _, right = type_line.partition("—")
    types = left.split()
    return {"uid": uid, "name": f"<{arch}>", "gen": gen, "green": green, "mv": gen + green, "types": sorted(types),
            "subtypes": sorted(right.split()), "is_land": False, "is_basic": False, "is_forest": False,
            "is_creature": "Creature" in types,
            "is_permanent": bool({"Creature", "Artifact", "Enchantment"} & set(types)), "is_green": green > 0,
            "landish": False, "kind": kind, "p": p}


def build(x, blanks, fill=None, swap=None):
    """Card dicts of the deck with counts x (CATS order). swap = [(out, in), ...]: one card each, out / in an
    archetype, a real card name or 'forest'."""
    fill = fill or FILL
    names = list(CORE) + ["blank"] * blanks
    for cat, k in zip(CATS, x):
        names += [fill[cat]] * k
    n_forest = 99 - len(names)
    assert n_forest >= 0, "more than 99 cards"
    names += ["Forest"] * n_forest
    for out, new in swap or []:
        out = "Forest" if out == "forest" else out
        names[names.index(out)] = "Forest" if new == "forest" else new
    return [generic_card(n, i + 1) if n in ARCH else engine.card_json(make_card(n, i + 1))
            for i, n in enumerate(names)]


def forests(x, blanks):
    return 99 - len(CORE) - blanks - sum(x)


def pilot_opts(pilot):
    """rule, plan (the 2-turn planner, 48 samples), plan12 (12 samples: 4x faster, for screening), mc."""
    return Opts(mc=pilot == "mc", plan=pilot != "rule", plan_samples=12 if pilot == "plan12" else 48)


_CMD = None


def play(deck, seeds, pilot):
    """Turn of each game (max_turns + 1 when never infinite)."""
    global _CMD
    opts = pilot_opts(pilot)
    if _CMD is None:
        _CMD = engine.card_json(make_card(COMMANDER, 0))
    o = engine.opts_json(opts)
    if pilot == "mc":
        cal = engine.run({"task": "calibrate", "deck": deck, "commander": _CMD, "opts": o, "jobs": 0, "hands": 400,
                          "rollouts": 48, "seed": 12345})
        o["mull_table"] = cal["table"]
    res = engine.run({"task": "sim", "deck": deck, "commander": _CMD, "opts": o, "seeds": seeds, "jobs": 0})
    return np.array([g[0] if g[0] is not None else opts.max_turns + 1 for g in res["games"]], float)


def seeds_for(seed, games):
    return [seed * 7_000_003 + i for i in range(games)]


def pm(d):
    return f"{d.mean():+.3f} ± {1.96 * d.std(ddof=1) / np.sqrt(len(d)):.3f}"


def parse_x(s):
    x = tuple(int(v) for v in s.split(","))
    assert len(x) == len(CATS), f"need {len(CATS)} counts: {', '.join(CATS)}"
    return x


def describe(x, blanks):
    return f"{forests(x, blanks)} Forest, " + ", ".join(f"{k} {c}" for c, k in zip(CATS, x)) + f", {blanks} blank"


# ---------------------------------------------------------------------------------------------- price list
def cmd_prices(a):
    x = parse_x(a.centre)
    seeds = seeds_for(a.seed, a.games)
    base = play(build(x, a.blanks), seeds, a.pilot)
    print(f"centre: {describe(x, a.blanks)}: {base.mean():.3f} ({a.pilot} pilot, {a.games} games)")
    print("one card in place of a Forest, turns (negative = faster):")
    out = {}
    for arch in [k for k in ARCH if not a.only or k in a.only.split(",")]:
        t = play(build(x, a.blanks, swap=[("forest", arch)]), seeds, a.pilot)
        d = t - base
        out[arch] = [float(d.mean()), float(1.96 * d.std(ddof=1) / np.sqrt(len(d)))]
        cost, tl, kind, p = ARCH[arch]
        print(f"  {arch:18s} {cost:8s} {kind:11s} {pm(d)}", flush=True)
    for name in filter(None, a.real.split(";")):
        t = play(build(x, a.blanks, swap=[("forest", name)]), seeds, a.pilot)
        d = t - base
        out[name] = [float(d.mean()), float(1.96 * d.std(ddof=1) / np.sqrt(len(d)))]
        print(f"  {name:38s} {pm(d)}", flush=True)
    if a.out:
        Path(a.out).write_text(json.dumps({"centre": x, "blanks": a.blanks, "pilot": a.pilot, "games": a.games,
                                           "base": float(base.mean()), "prices": out}, indent=1))


# ---------------------------------------------------------------------------------------------- design
def features(X):
    """Full cubic-free model: intercept, linear, squares and pairwise products of the seven counts."""
    X = np.asarray(X, float)
    cols = [np.ones(len(X))] + [X[:, i] for i in range(X.shape[1])]
    cols += [X[:, i] * X[:, j] for i, j in itertools.combinations_with_replacement(range(X.shape[1]), 2)]
    cols += [X[:, i] ** 3 for i in range(X.shape[1])]
    return np.column_stack(cols)


def fit(data):
    X = [d["x"] for d in data]
    y = np.array([d["mean"] for d in data])
    F = features(X)
    beta, *_ = np.linalg.lstsq(F, y, rcond=None)
    resid = y - F @ beta
    return beta, resid, y


def grid_best(beta, blanks, bounds, top=8):
    """Best integer decks on the surface by coordinate descent from many starts (the full grid is too big)."""
    rng = random.Random(0)
    f = lambda x: float((features([x]) @ beta)[0])  # noqa: E731
    ok = lambda x: (all(bounds[c][0] <= v <= bounds[c][1] for c, v in zip(CATS, x))  # noqa: E731
                    and FOREST_BOUNDS[0] <= forests(x, blanks) <= FOREST_BOUNDS[1])
    found = {}
    for _ in range(200):
        x = None
        while x is None or not ok(x):
            x = tuple(rng.randint(*bounds[c]) for c in CATS)
        cur = f(x)
        improved = True
        while improved:
            improved = False
            moves = []
            for i in range(len(CATS)):
                for d in (-1, 1):
                    y = list(x)
                    y[i] += d
                    moves.append(tuple(y))
                    for j in range(len(CATS)):
                        if j != i:
                            z = list(y)
                            z[j] -= d
                            moves.append(tuple(z))
            for y in moves:
                if ok(y) and f(y) < cur - 1e-9:
                    x, cur, improved = y, f(y), True
        found[x] = cur
    return sorted(found.items(), key=lambda kv: kv[1])[:top]


def report(data, blanks):
    beta, resid, y = fit(data)
    se_pt = np.mean([d["se"] for d in data])
    print(f"{len(data)} decks; residual sd {resid.std():.4f} (simulation noise per deck {se_pt:.4f}, mostly shared "
          f"between decks: same seeds); R^2 {1 - resid.var() / y.var():.3f}")
    raw = sorted(data, key=lambda d: d["mean"])[:5]
    print("fastest sampled decks:")
    for d in raw:
        print(f"  {d['mean']:.3f}  {describe(d['x'], blanks)}")
    best = grid_best(beta, blanks, BOUNDS)
    print("best decks on the fitted surface:")
    for x, m in best:
        print(f"  {m:.3f}  {describe(x, blanks)}")
    x0, m0 = best[0]
    print("one category moved from the best deck (Forests take up the slack), predicted change in turns:")
    for i, c in enumerate(CATS):
        row = []
        for dk in (-4, -2, -1, 1, 2, 4):
            x = list(x0)
            x[i] += dk
            if BOUNDS[c][0] <= x[i] <= BOUNDS[c][1]:
                row.append(f"{dk:+d}: {float((features([x]) @ beta)[0]) - m0:+.3f}")
        print(f"  {c:9s} at {x0[i]:2d}   " + "  ".join(row))
    return x0


def cmd_doe(a):
    seeds = seeds_for(a.seed, a.games)
    rng = random.Random(a.seed)
    pts = set()
    while len(pts) < a.points:
        x = tuple(rng.randint(*BOUNDS[c]) for c in CATS)
        if FOREST_BOUNDS[0] <= forests(x, a.blanks) <= FOREST_BOUNDS[1]:
            pts.add(x)
    out = Path(a.out)
    data = json.loads(out.read_text()) if out.exists() else []
    done = {tuple(d["x"]) for d in data}
    for n, x in enumerate(sorted(pts)):
        if x in done:
            continue
        t = play(build(x, a.blanks), seeds, a.pilot)
        data.append({"x": list(x), "mean": float(t.mean()), "se": float(t.std(ddof=1) / np.sqrt(len(t)))})
        if n % 20 == 0:
            out.write_text(json.dumps(data))
            print(f"{n}/{len(pts)} {describe(x, a.blanks)}: {t.mean():.3f}", flush=True)
    out.write_text(json.dumps(data))
    report(data, a.blanks)


def cmd_fit(a):
    report(json.loads(Path(a.file).read_text()), a.blanks)


# ---------------------------------------------------------------------------------------------- around a deck
def cmd_curves(a):
    x0 = parse_x(a.centre)
    seeds = seeds_for(a.seed, a.games)
    base = play(build(x0, a.blanks), seeds, a.pilot)
    print(f"centre: {describe(x0, a.blanks)}: {base.mean():.3f} ({a.pilot} pilot, {a.games} games)")
    out = {"centre": x0, "blanks": a.blanks, "pilot": a.pilot, "games": a.games, "base": float(base.mean()),
           "curves": {}}
    steps = [int(s) for s in a.steps.split(",")]
    for i, c in enumerate(CATS):
        row = {}
        for dk in steps:
            x = list(x0)
            x[i] += dk
            if x[i] < 0 or forests(x, a.blanks) < 0:
                continue
            d = play(build(x, a.blanks), seeds, a.pilot) - base
            row[x[i]] = [float(d.mean()), float(1.96 * d.std(ddof=1) / np.sqrt(len(d)))]
            print(f"  {c:9s} {x[i]:2d} ({dk:+d}): {pm(d)}", flush=True)
        out["curves"][c] = row
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1))


def cmd_climb(a):
    """Paired local search: every one-card move (a category up or down against a Forest, or one category for
    another) on a screening block; the best few again on a fresh block; kept when faster beyond the interval."""
    x = parse_x(a.centre)
    rnd = 0
    while True:
        rnd += 1
        s1 = seeds_for(a.seed + 2 * rnd, a.games)
        s2 = seeds_for(a.seed + 2 * rnd + 1, a.confirm)
        base = play(build(x, a.blanks), s1, a.pilot)
        moves = []
        for i in range(len(CATS)):
            for d in (-1, 1):
                y = list(x)
                y[i] += d
                moves.append(tuple(y))
                for j in range(i + 1, len(CATS)):
                    z = list(y)
                    z[j] -= d
                    moves.append(tuple(z))
        moves = [m for m in dict.fromkeys(moves) if min(m) >= 0 and forests(m, a.blanks) >= 0
                 and all(CAPS[c][0] <= v <= CAPS[c][1] for c, v in zip(CATS, m) if c in CAPS)]
        scored = sorted(((play(build(m, a.blanks), s1, a.pilot) - base).mean(), m) for m in moves)
        print(f"round {rnd}: {describe(x, a.blanks)}: {base.mean():.3f}; best screened moves: "
              + "; ".join(f"{m} {d:+.3f}" for d, m in scored[:3]), flush=True)
        base2 = play(build(x, a.blanks), s2, a.pilot)
        best = None
        for d, m in scored[:3]:
            if d >= 0:
                break
            dd = play(build(m, a.blanks), s2, a.pilot) - base2
            ci = 1.96 * dd.std(ddof=1) / np.sqrt(len(dd))
            print(f"  confirm {m}: {pm(dd)}", flush=True)
            if dd.mean() + ci < 0 and (best is None or dd.mean() < best[0]):
                best = (dd.mean(), m)
        if best is None:
            print(f"local optimum: {','.join(map(str, x))}  {describe(x, a.blanks)}")
            return
        x = best[1]


def cmd_eval(a):
    seeds = seeds_for(a.seed, a.games)
    base = None
    for s in a.decks:
        x = parse_x(s)
        t = play(build(x, a.blanks), seeds, a.pilot)
        dist = " ".join(f"T{k}:{100 * (t <= k).mean():.0f}%" for k in (3, 4, 5, 6, 7))
        vs = "" if base is None else f"  vs first {pm(t - base)}"
        base = t if base is None else base
        print(f"{describe(x, a.blanks)}: {t.mean():.3f} ± {1.96 * t.std(ddof=1) / np.sqrt(len(t)):.3f}  "
              f"by turn {dist}{vs}", flush=True)


def cmd_trace(a):
    """One game's log (to check how the pilot plays the generic cards)."""
    x = parse_x(a.deck)
    opts = pilot_opts(a.pilot)
    res = engine.run({"task": "trace", "deck": build(x, a.blanks), "commander": engine.card_json(make_card(COMMANDER, 0)),
                      "opts": engine.opts_json(opts), "seed": a.seed, "jobs": 1, "snaps": False})
    for turn, g, c, sp, text in res["log"]:
        print(f"T{turn} [{g}G {c}C] {text}")
    print(res["game"][:2])


def cmd_v4(a):
    seeds = seeds_for(a.seed, a.games)
    tmp = Path(tempfile.mkdtemp()) / "v4.txt"
    tmp.write_text(Path("decklist_gex.txt").read_text())
    real = np.array([g[0] if g[0] is not None else 13 for g in engine.simulate(tmp, seeds, pilot_opts(a.pilot))], float)
    gen = play(build(V4, V4_BLANKS), seeds, a.pilot)
    print(f"v4 (real cards): {real.mean():.3f}; its generic twin ({describe(V4, V4_BLANKS)}): {gen.mean():.3f}; "
          f"twin - real {pm(gen - real)} ({a.pilot} pilot, {a.games} games)")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, games):
        p.add_argument("--pilot", choices=("rule", "plan", "plan12", "mc"), default="rule")
        p.add_argument("--games", type=int, default=games)
        p.add_argument("--seed", type=int, default=1)
        p.add_argument("--blanks", type=int, default=0)
        p.add_argument("--fill", default="", help="other archetypes for categories, e.g. ramp1=aura1,tutor=tutor3")
        p.add_argument("--core", default="", help="more real cards in every deck, semicolon-separated")
        return p

    p = common(sub.add_parser("prices"), 20000)
    p.add_argument("--centre", default=",".join(map(str, V4)))
    p.add_argument("--only", default="")
    p.add_argument("--real", default="", help="real cards to price as well, semicolon-separated")
    p.add_argument("--out", default="")
    p.set_defaults(fn=cmd_prices, blanks=V4_BLANKS)
    p = common(sub.add_parser("doe"), 20000)
    p.add_argument("--points", type=int, default=400)
    p.add_argument("--out", default="data/generic_doe.json")
    p.add_argument("--bounds", default="", help="sampling box, e.g. forest=26:40,ramp1=10:20")
    p.set_defaults(fn=cmd_doe)
    p = sub.add_parser("fit")
    p.add_argument("file")
    p.add_argument("--bounds", default="")
    p.add_argument("--blanks", type=int, default=0)
    p.add_argument("--fill", default="")
    p.add_argument("--core", default="")
    p.set_defaults(fn=cmd_fit)
    p = common(sub.add_parser("curves"), 10000)
    p.add_argument("--centre", required=True)
    p.add_argument("--steps", default="-4,-2,-1,1,2,4")
    p.add_argument("--out", default="")
    p.set_defaults(fn=cmd_curves)
    p = common(sub.add_parser("climb"), 20000)
    p.add_argument("--centre", required=True)
    p.add_argument("--confirm", type=int, default=60000)
    p.add_argument("--bounds", default="", help="supply caps, e.g. ramp2=0:3,ramp3=0:1")
    p.set_defaults(fn=cmd_climb)
    p = common(sub.add_parser("eval"), 10000)
    p.add_argument("decks", nargs="+")
    p.set_defaults(fn=cmd_eval)
    p = common(sub.add_parser("trace"), 1)
    p.add_argument("deck")
    p.set_defaults(fn=cmd_trace)
    p = common(sub.add_parser("v4"), 10000)
    p.set_defaults(fn=cmd_v4)
    a = ap.parse_args()
    CORE.extend(filter(None, getattr(a, "core", "").split(";")))
    global FOREST_BOUNDS
    for item in filter(None, getattr(a, "bounds", "").split(",")):
        k, v = item.split("=")
        lo, hi = (int(t) for t in v.split(":"))
        if k == "forest":
            FOREST_BOUNDS = (lo, hi)
        else:
            BOUNDS[k] = CAPS[k] = (lo, hi)
    for item in filter(None, a.fill.split(",")):
        k, v = item.split("=")
        assert k in FILL and v in ARCH
        FILL[k] = v
    a.fn(a)


if __name__ == "__main__":
    main()

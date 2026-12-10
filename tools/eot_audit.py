"""End-of-turn audit: how often mana is left floating at the end of a turn while a card in hand could have used it.

    python3 tools/eot_audit.py rule 3000      # pilot: rule | plan | mc; games

Counts, per card, the turns before the win that ended with enough unspent mana (Medallion discount included) to
cast it. Blanks and held combo pieces are expected; anything else is a candidate misplay."""
import sys, json, dataclasses, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shigeki_sim import engine
from shigeki_sim.cards import load_decklist
from shigeki_sim.opts import Opts
from shigeki_sim.mulligan import calibrate_cached
D = str(Path(__file__).resolve().parent.parent / 'decklist_gex.txt')
pilot, n = sys.argv[1], int(sys.argv[2])
deck, cmd = load_decklist(D, quiet=True)
meta = {c.name: engine.card_json(c) for c in deck}
o = {"rule": Opts(plan=False), "plan": Opts(), "mc": Opts(mc=True)}[pilot]
if pilot == "mc":
    o = dataclasses.replace(o, mull_table=calibrate_cached(D, o, log=lambda *x: None))
seeds = [77 * 1_000_003 + i for i in range(n)]
games = engine.traces(D, seeds, o, snaps=True)
cnt = collections.Counter(); ex = collections.defaultdict(list); turns = 0; waste = collections.Counter()
for seed, g in zip(seeds, games):
    win = g["game"][0] or 99
    last = {}
    for st in g["steps"]:
        last[st["turn"]] = st
    for t, st in last.items():
        if t < 1 or t >= win:
            continue
        turns += 1
        p = st["pool"]; tot = p["g"] + p["c"] + p["spawns"]
        if tot < 1:
            continue
        med = sum(a["name"] == "Emerald Medallion" for a in st["artifacts"])
        seen = set()
        for _, name in st["hand"]:
            m = meta.get(name)
            if not m or m["is_land"] or name in seen:
                continue
            seen.add(name)
            gen = max(0, m["gen"] - (med if m["is_green"] else 0))
            if p["g"] >= m["green"] and tot >= gen + m["green"]:
                key = (m["kind"], name)
                cnt[key] += 1
                waste[tot] += 1
                if len(ex[key]) < 4:
                    ex[key].append((seed, t, tot))
print(f"{pilot}: {n} games, {turns} turns before the win")
for (k, name), c in cnt.most_common(30):
    print(f"  {c:5d}  {100*c/turns:5.2f}% of turns  {k:12} {name:32} e.g. {ex[(k,name)][:3]}")

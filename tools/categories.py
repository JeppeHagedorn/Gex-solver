"""Deck-composition search: how many of each category (lands, 1-mana ramp, bigger ramp, regrowths, tutors, haste,
self-mill, untappers) makes the deck fastest, with interaction / protection slots held fixed (worth 0 in a goldfish).

A move takes one card out of category A (its least valuable card, measured once at the start as the loss when that
card becomes a Forest) and puts in the next card of category B's pool (pool ordered by value in place of a Forest).
Local search: every move is screened on one seed block, the best few re-measured on a separate, larger block, and
the best is kept if it saves time beyond its 95% interval. Repeats until no move helps.

    python3 tools/categories.py decklist_gex.txt [--pilot rule|plan] [--screen 20000] [--confirm 60000]
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from shigeki_sim import engine  # noqa: E402
from shigeki_sim.cards import load_decklist, make_card  # noqa: E402
from shigeki_sim.opts import Opts  # noqa: E402

CATS = {
    "lands": (["Forest"], ["Forest"]),
    "ramp1": (["Birds of Paradise", "Boreal Druid", "Delighted Halfling", "Elvish Mystic", "Fyndhorn Elves",
               "Llanowar Elves", "Arbor Elf", "Joraga Treespeaker", "Utopia Sprawl", "Wild Growth", "Sol Ring",
               "Molt Tender"],
              ["Fertile Ground", "Wolfwillow Haven", "Shimmerwilds Growth", "Search for Tomorrow"]),
    "big_ramp": (["Far Wanderings", "Explore", "Rift Sower", "Emerald Medallion"],
                 ["Overgrowth", "Market Festival", "Dawn's Reflection", "Harrow", "Sakura-Tribe Elder",
                  "Untamed Wilds", "Shared Roots", "Glimpse the Core"]),
    "regrowth": (["Bala Ged Recovery // Bala Ged Sanctuary", "Call Damage Control", "Evolution Charm",
                  "Grapple with the Past", "Peerless Recycling", "Regrowth", "Revive", "Road of Return",
                  "Say Its Name", "True Ancestry"],
                 ["Pull Through the Weft", "Verdant Confluence", "Wildwood Rebirth", "Survivors' Bond", "Recollect",
                  "Nature's Spiral", "Revive the Shire", "Unnatural Restoration", "Dryad's Revival"]),
    "tutor": (["Analyze the Pollen", "Archdruid's Charm", "Celestial Reunion", "Chord of Calling", "Summoner's Pact",
               "Traverse the Ulvenwald", "Uncage the Menagerie", "Worldly Tutor"],
              ["Shared Summons", "Time of Need", "Weird Harvest"]),
    "haste": (["Lightning Greaves", "Lavaspur Boots", "Thousand-Year Elixir", "Shang-Chi, Master of Kung Fu"],
              ["Skateboard", "Ring of Valkas", "Surrak and Goreclaw"]),
    "mill": (["Malevolent Rumble", "Midnight Tilling", "Something Worth Saving", "Winding Way", "Shriekhorn",
              "Return of the Mole Man"],
             ["Dredger's Insight", "Roots of Wisdom", "Satyr Wayfinder", "Town Greeter", "Mulch", "Cache Grab",
              "Aftermath Analyst"]),
    "untapper": (["Early Harvest", "Rude Awakening", "Llanowar Druid"], []),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("decklist")
    ap.add_argument("--pilot", choices=("rule", "plan"), default="rule")
    ap.add_argument("--screen", type=int, default=20000)
    ap.add_argument("--confirm", type=int, default=60000)
    ap.add_argument("--steps", type=int, default=30)
    ap.add_argument("--out", default="decklist_gex_optimized.txt")
    a = ap.parse_args()
    opts = Opts(mc=False, plan=a.pilot == "plan")
    deck, cmd = load_decklist(a.decklist, quiet=True)
    max_t = opts.max_turns + 1
    seeds_a = [101 * 1_000_003 + i for i in range(a.screen)]
    seeds_b = [202 * 1_000_003 + i for i in range(a.confirm)]
    cmd_json = engine.card_json(cmd, opts)

    def run(d, seeds):
        out = engine.run({"task": "sim", "deck": [engine.card_json(c, opts) for c in d], "commander": cmd_json,
                          "opts": engine.opts_json(opts), "seeds": seeds, "jobs": 0})
        return [g[0] if g[0] is not None else max_t for g in out["games"]]

    def paired(base, r):
        d = [x - y for x, y in zip(base, r)]
        n = len(d)
        m = sum(d) / n
        sd = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1))
        return m, 1.96 * sd / math.sqrt(n)

    def swap(d, out_name, in_name):
        d = list(d)
        i = next(k for k, c in enumerate(d) if c.name == out_name)
        d[i] = make_card(in_name, d[i].uid)
        return d

    names = [c.name for c in deck]
    base_a = run(deck, seeds_a)
    print(f"{a.decklist}: {a.pilot} pilot, mean {sum(base_a) / len(base_a):.3f} ({a.screen} games)", flush=True)
    # value of each in-deck card (loss when it becomes a Forest) and each pool card (gain in place of a Forest)
    value = {}
    for cat, (inside, pool) in CATS.items():
        if cat == "lands":
            continue
        for n in inside + pool:
            if n in names:
                value[n] = -paired(base_a, run(swap(deck, n, "Forest"), seeds_a))[0]
            else:
                value[n] = paired(base_a, run(swap(deck, "Forest", n), seeds_a))[0]
    print("\nvalue vs a Forest (rule: + = better than the Forest it replaces / is replaced by)")
    for cat, (inside, pool) in CATS.items():
        if cat == "lands":
            continue
        ins = sorted((n for n in inside + pool if n in names), key=lambda n: value[n])
        outs = sorted((n for n in inside + pool if n not in names), key=lambda n: -value[n])
        print(f"  {cat}: in deck " + ", ".join(f"{n} {value[n]:+.3f}" for n in ins))
        if outs:
            print(f"  {' ' * len(cat)}  pool    " + ", ".join(f"{n} {value[n]:+.3f}" for n in outs))
    counts = lambda d: {cat: sum(c.name in (inside + pool if cat != "lands" else ["Forest"]) for c in d)
                        for cat, (inside, pool) in CATS.items()}
    owner = {}
    for cat, (inside, pool) in CATS.items():
        for n in inside + pool:
            owner.setdefault(n, cat)
    cur = list(deck)
    print("\nstart:", counts(cur), flush=True)
    for step in range(a.steps):
        cur_names = [c.name for c in cur]
        base_a = run(cur, seeds_a)
        moves = []
        for ca, (_, _) in CATS.items():
            if ca == "lands":
                out_n = "Forest" if "Forest" in cur_names else None
            else:
                members = [n for n in cur_names if owner.get(n) == ca and n in value]
                out_n = min(members, key=lambda n: value[n]) if members else None
            if out_n is None:
                continue
            for cb, (_, pool) in CATS.items():
                if cb == ca:
                    continue
                if cb == "lands":
                    in_n = "Forest"
                else:
                    cands = [n for n in CATS[cb][0] + pool if n not in cur_names]
                    if not cands:
                        continue
                    in_n = max(cands, key=lambda n: value[n])
                d = swap(cur, out_n, in_n)
                m, ci = paired(base_a, run(d, seeds_a))
                moves.append((m, ci, ca, cb, out_n, in_n, d))
        moves.sort(key=lambda x: -x[0])
        print(f"\nstep {step + 1}: best screened moves")
        for m, ci, ca, cb, o, i, _ in moves[:6]:
            print(f"  -{ca} (+{cb}): {o} -> {i}: {m:+.4f} ± {ci:.4f}")
        base_b = run(cur, seeds_b)
        best = None
        for m, ci, ca, cb, o, i, d in moves[:3]:
            if m <= 0:
                continue
            mb, cib = paired(base_b, run(d, seeds_b))
            print(f"  confirm {o} -> {i}: {mb:+.4f} ± {cib:.4f}", flush=True)
            if mb > cib and (best is None or mb > best[0]):
                best = (mb, o, i, d)
        if best is None:
            print("no move helps: done")
            break
        cur = best[3]
        print(f"  kept {best[1]} -> {best[2]}; counts {counts(cur)}", flush=True)
    print("\nfinal changes vs the start:")
    a_names = sorted(c.name for c in deck)
    b_names = sorted(c.name for c in cur)
    from collections import Counter
    ca, cb = Counter(a_names), Counter(b_names)
    print("  out:", dict(ca - cb))
    print("  in: ", dict(cb - ca))
    print("  counts:", counts(cur))
    Path(a.out).write_text(
        "".join(f"{v} {k}\n" for k, v in sorted(Counter(c.name for c in cur).items())) + f"\n1 {cmd.name}\n")


if __name__ == "__main__":
    main()

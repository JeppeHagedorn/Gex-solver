"""Opponent interaction presets (`--pod`) for engine/src/game/interaction.rs.

Every rate is a chance per opponent per turn cycle (three opponents): on their turn they may remove our best
permanent, wipe the board, exile our graveyard, make us discard, mill us or land a must-answer permanent (Rest in
Peace, Rule of Law, Liesa, Cursed Totem, Null Rod, Thalia); on ours they may hold up a counterspell, a Stifle-like
ability counter or instant removal for the combo. Combat damage is each opponent's share aimed at us (they also attack
each other), averaged over turns: it starts on `damage_from` and grows a quarter a turn; with nothing else, casual
kills us around turn 9 and high power around turn 10.

These defaults are judgement calls about typical play at each level, not measured data: tune them with
`--interact key=value,...` (e.g. `--interact counter=0.3,gy_hate=0.1`). `removal_hold=1`: opponents keep a removal
spell that found no target worth it (up to 2) for the next one. `fear=Card Name:60|Other:40`: how much opponents want
a card gone (built-in: Llanowar Druid 100, Shang-Chi 90, Keeper 85, Dosan 80, haste equipment 70, Elixir 60, Sol
Ring / mox 55, Medallion 50, Joraga 45, dorks 35; removal needs 30, retro counters 50).
"""
from __future__ import annotations

PRESETS = {
    # rates aimed at us (opponents also spend their interaction on each other). Over a game of about six rounds:
    #   casual: ~0.7 removal spells on our permanents, a counter held on a given turn 9% of the time, a must-answer
    #           permanent in ~9% of games;  high: 1.3, 25%, 25%;  cedh: 1.4, 70%, 45% (plus Stifles and graveyard hate)
    # Removal: a fifth exiles, about a tenth bounces (Cyclonic Rift, Into the Roil), some are edicts (we sacrifice our
    # least valuable creature); the rest destroy (incl. -X/-X). Wipes rarely exile (Farewell), sometimes bounce (Rift
    # overloaded). Combat: a combo deck with no blockers worth the name is a favourite target, most of all in casual,
    # where it is the main way the deck loses; an opponent attacks us `attack` of the turns, lumpily.
    "casual": dict(removal=0.04, wipe=0.02, gy_hate=0.01, discard=0.02, mill=0.03, threat=0.005,
                   counter=0.03, stifle=0.0, instant_removal=0.03, damage=1.8, damage_from=4, attack=0.55,
                   removal_exile=0.2, removal_bounce=0.12, removal_edict=0.08, wipe_exile=0.05, wipe_bounce=0.1),
    "high": dict(removal=0.07, wipe=0.03, gy_hate=0.03, discard=0.03, mill=0.03, threat=0.015,
                 counter=0.09, stifle=0.02, instant_removal=0.06, damage=1.5, damage_from=5, attack=0.45,
                 removal_exile=0.2, removal_bounce=0.12, removal_edict=0.12, wipe_exile=0.05, wipe_bounce=0.12),
    "cedh": dict(removal=0.08, wipe=0.015, gy_hate=0.05, discard=0.04, mill=0.02, threat=0.03,
                 counter=0.33, stifle=0.06, instant_removal=0.12, damage=0.5, damage_from=6, attack=0.3,
                 removal_exile=0.2, removal_bounce=0.15, removal_edict=0.15, wipe_exile=0.02, wipe_bounce=0.15),
}


def config(pod: str | None, overrides: str | None = None) -> dict | None:
    """The engine's InterCfg for a pod level plus `key=value,...` overrides (None: goldfish)."""
    if not pod or pod == "none":
        return None
    if pod not in PRESETS:
        raise SystemExit(f"--pod: one of {', '.join(PRESETS)}")
    cfg = dict(PRESETS[pod], opponents=3, life=40, removal_hold=False, fear={})
    for item in filter(None, (overrides or "").split(",")):
        k, v = item.split("=")
        k = k.strip()
        if k not in cfg:
            raise SystemExit(f"--interact: unknown key {k} (keys: {', '.join(sorted(cfg))})")
        if k == "fear":  # fear=Aftermath Analyst:60|Sol Ring:20 (how much opponents want the card gone)
            cfg[k] = {n.strip(): int(x) for n, x in (e.rsplit(":", 1) for e in v.split("|") if e)}
        elif isinstance(cfg[k], bool):
            cfg[k] = v.strip().lower() in ("1", "true", "yes")
        else:
            cfg[k] = type(cfg[k])(float(v)) if isinstance(cfg[k], (int, float)) else v
    return cfg

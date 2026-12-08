"""Opponent interaction presets (`--pod`) for engine/src/game/interaction.rs.

Every rate is a chance per opponent per turn cycle (three opponents): on their turn they may remove our best
permanent, wipe the board, exile our graveyard, make us discard, mill us or land a must-answer permanent (Rest in
Peace, Rule of Law, Liesa, Cursed Totem, Null Rod, Thalia); on ours they may hold up a counterspell, a Stifle-like
ability counter or instant removal for the combo. Combat damage is each opponent's share aimed at us (they also attack
each other); it starts on `damage_from` and grows a quarter a turn. With nothing else, high power kills us around turn 10.

These defaults are judgement calls about typical play at each level, not measured data: tune them with
`--interact key=value,...` (e.g. `--interact counter=0.3,gy_hate=0.1`).
"""
from __future__ import annotations

PRESETS = {
    # rates aimed at us (opponents also spend their interaction on each other). Over a game of about six rounds:
    #   casual: ~0.7 removal spells on our permanents, a counter held on a given turn 9% of the time, a must-answer
    #           permanent in ~9% of games;  high: 1.3, 25%, 25%;  cedh: 1.4, 70%, 45% (plus Stifles and graveyard hate)
    "casual": dict(removal=0.04, wipe=0.02, gy_hate=0.01, discard=0.02, mill=0.03, threat=0.005,
                   counter=0.03, stifle=0.0, instant_removal=0.03, damage=1.0, damage_from=5),
    "high": dict(removal=0.07, wipe=0.03, gy_hate=0.03, discard=0.03, mill=0.03, threat=0.015,
                 counter=0.09, stifle=0.02, instant_removal=0.06, damage=1.5, damage_from=5),
    "cedh": dict(removal=0.08, wipe=0.015, gy_hate=0.05, discard=0.04, mill=0.02, threat=0.03,
                 counter=0.33, stifle=0.06, instant_removal=0.12, damage=0.5, damage_from=6),
}


def config(pod: str | None, overrides: str | None = None) -> dict | None:
    """The engine's InterCfg for a pod level plus `key=value,...` overrides (None: goldfish)."""
    if not pod or pod == "none":
        return None
    if pod not in PRESETS:
        raise SystemExit(f"--pod: one of {', '.join(PRESETS)}")
    cfg = dict(PRESETS[pod], opponents=3, life=40)
    for item in filter(None, (overrides or "").split(",")):
        k, v = item.split("=")
        k = k.strip()
        if k not in cfg:
            raise SystemExit(f"--interact: unknown key {k} (keys: {', '.join(sorted(cfg))})")
        cfg[k] = type(cfg[k])(float(v)) if isinstance(cfg[k], (int, float)) else v
    return cfg

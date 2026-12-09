"""Generates web/public/sample/* : an INVENTED dataset so the UI can be built and demoed
before (and independent of) any real data. Fake teams, fake maps, fake agents, random
numbers with a few planted tendencies. Nothing here comes from GRID or Riot.

    python scripts/make_sample.py
"""
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline" / "src"))

from scout_brief.aggregate import aggregate, write_output  # noqa: E402
from scout_brief.models import (ATTACK, DEFENSE, Bounds, Cast, GameMeta, OperatorRound,  # noqa: E402
                                ParsedData, RoundKey, RoundRecord)

rng = random.Random(7)
BOUNDS = Bounds(0, 10000, 0, 10000)
MAPS = ["Synthetic Map 1", "Synthetic Map 2"]
CATS = {"synthetic-trap": "placeable", "synthetic-alarm": "placeable", "synthetic-recon": "recon",
        "synthetic-smoke": "smoke", "synthetic-flash": "flash", "synthetic-stall": "stall"}
TEAMS = {"t1": "Synthetic Team Alpha", "t2": "Synthetic Team Bravo", "t3": "Synthetic Team Charlie",
         "t4": "Synthetic Team Delta", "t5": "Home Team (synthetic)",
         "t6": "Synthetic Team Echo"}  # Echo has a single match: it exists to show the low-sample gate
# planted tendencies: (team, map, side, ability) -> (cx, cy, spread, probability per round, aim degrees)
HOT = {
    ("t1", MAPS[0], DEFENSE, "synthetic-trap"): (2200, 7600, 450, 0.78, 300),
    ("t1", MAPS[0], DEFENSE, "synthetic-alarm"): (6800, 6900, 500, 0.55, 250),
    ("t1", MAPS[1], ATTACK, "synthetic-smoke"): (7000, 3000, 600, 0.7, 135),
    ("t2", MAPS[0], DEFENSE, "synthetic-trap"): (6000, 2500, 600, 0.6, 90),
    ("t2", MAPS[1], ATTACK, "synthetic-recon"): (3500, 4000, 500, 0.65, 200),
    ("t3", MAPS[1], ATTACK, "synthetic-smoke"): (5000, 5200, 700, 0.8, 20),
    ("t3", MAPS[0], DEFENSE, "synthetic-flash"): (3000, 3300, 500, 0.5, 45),
    # the "home" team has a readable habit on Map 1 defense and is varied elsewhere
    ("t5", MAPS[0], DEFENSE, "synthetic-trap"): (2400, 7400, 500, 0.7, 305),
    ("t5", MAPS[0], DEFENSE, "synthetic-alarm"): (6700, 7000, 500, 0.45, 260),
    # t4 has no planted habit: it should score as hard to read.
}
# Operator habits per team: main player name, favourite spot, share of defense rounds with an Operator,
# probability the main player is the one holding it, chance the first fight is in the first 20 s, spot spread.
OP = {
    "t1": ("SynthOp1", (3000, 8200), 0.45, 0.85, 0.7, 350),
    "t2": ("SynthOp2", (7200, 3000), 0.30, 0.60, 0.5, 600),
    "t3": ("SynthOp3", (4500, 6000), 0.35, 0.55, 0.4, 900),
    "t4": ("SynthOp4", (5200, 4200), 0.20, 0.40, 0.34, 2200),  # deliberately all over the place
    "t5": ("SynthHomeOp", (2800, 7800), 0.40, 0.80, 0.65, 400),
    "t6": ("SynthEchoOp", (5000, 5000), 0.30, 0.70, 0.5, 700),
}
data = ParsedData()
gid = 0
for tid in TEAMS:
    for series in range(1 if tid == "t6" else 6):
        for m in MAPS[:1] if tid == "t6" else MAPS:
            gid += 1
            sid, g = f"s{tid}-{series}", f"g{gid}"
            opp = list(TEAMS.values())[(int(tid[1]) + series) % len(TEAMS)]
            data.series_labels[sid] = f"Synthetic League · Week {series + 1} · {TEAMS[tid]} vs {opp}"
            data.games.append(GameMeta(sid, g, m, BOUNDS))
            for rno in range(1, 25):
                side = ATTACK if rno <= 12 else DEFENSE
                key = RoundKey(sid, g, rno)
                data.rounds.append(RoundRecord(key, m, tid, TEAMS[tid], side))
                # every other team also appears as an opponent row so the league baseline is not just this team
                for ab in CATS:
                    hot = HOT.get((tid, m, side, ab))
                    p = hot[3] if hot else 0.35
                    if rng.random() < p:
                        if hot and rng.random() < 0.85:
                            x, y = rng.gauss(hot[0], hot[2]), rng.gauss(hot[1], hot[2])
                            ang = math.radians(hot[4]) + rng.gauss(0, 0.3)
                        else:
                            x, y = rng.uniform(500, 9500), rng.uniform(500, 9500)
                            ang = rng.uniform(0, 2 * math.pi)
                        data.casts.append(Cast(key, m, tid, side, f"p-{tid}", f"Synth {tid}", "SynthAgent", ab,
                                               rng.uniform(2, 60), x, y, "ok", math.cos(ang), math.sin(ang)))
                name, spot, share, main_p, early_p, spread = OP[tid]
                if side == DEFENSE and rng.random() < share:
                    holder = name if rng.random() < main_p else f"{name}-alt{rng.randint(1, 2)}"
                    engaged = rng.random() < 0.8
                    if rng.random() < early_p:
                        t_s = rng.uniform(2, 20)
                    else:
                        t_s = rng.uniform(20, 60)
                    t_s = t_s if engaged else None
                    x = rng.gauss(spot[0], spread) if engaged else None
                    y = rng.gauss(spot[1], spread) if engaged else None
                    data.operator_rounds.append(OperatorRound(key, m, tid, side, f"p-{holder}", holder, t_s, x, y))

agg = aggregate(data, CATS)
out = ROOT / "web" / "public" / "sample"
write_output(agg, out, synthetic=True, home_names=["Home Team"], generated_at="2026-12-10T00:00:00+00:00",
             source_note="SYNTHETIC SAMPLE DATA - invented numbers, fake teams and maps. Not from GRID or Riot.")
print("wrote", out, "-", sum(len(list((out / 'teams').glob('*.json'))) for _ in [0]), "team files")

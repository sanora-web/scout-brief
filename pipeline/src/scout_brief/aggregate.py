"""Normalised records -> small aggregate dicts (what the web app loads).

Rate definition used everywhere: "rounds with at least one X in this cell" out of
"rounds this team played on this side of this map". That is the "75/100 rounds"
style number the brief asks for, and it keeps one spammy round from dominating.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

from .models import Bounds, ParsedData

GRID_N = 16  # heatmap resolution: GRID_N x GRID_N cells over the playable area
TIME_BUCKETS = [("0-20s", 0, 20), ("20-40s", 20, 40), ("40s+", 40, 10_000)]
EVIDENCE_CAP = 12  # round references stored per insight (the total is stored too)

# gates for the predictability score
MIN_SIDE_ROUNDS = 20
MIN_UTIL_CASTS = 30
MIN_OP_ROUNDS = 8


def load_categories(path: str | Path) -> dict[str, str]:
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    return cfg["abilities"]


def _cell(bounds: Bounds, x: float, y: float, n: int = GRID_N) -> tuple[int, int]:
    nx, ny = bounds.normalise(x, y)
    return int(nx * n), int(ny * n)


def _ref(key) -> list:
    return [key.series_id, key.game_id, key.round_no]


def evidence(keys, cap: int = EVIDENCE_CAP) -> dict:
    """Deterministic, evenly spread sample of round references plus the true total."""
    ordered = sorted(keys, key=lambda k: (k.series_id, k.game_id, k.round_no))
    if len(ordered) > cap:
        step = len(ordered) / cap
        ordered = [ordered[int(i * step)] for i in range(cap)]
    return {"total": len(keys), "rounds": [_ref(k) for k in ordered]}


# --- aim direction ---------------------------------------------------------------
def circular_mean(sum_x: float, sum_y: float, n: int) -> dict | None:
    """Mean aim direction from summed unit vectors. consistency = resultant length 0..1
    (1 = every cast faced the same way, ~0 = all over the place)."""
    if n == 0:
        return None
    r = math.hypot(sum_x, sum_y) / n
    return {"deg": round(math.degrees(math.atan2(sum_y, sum_x)) % 360, 1), "consistency": round(r, 3), "n": n}


# cell record: [casts, set(round keys), sum view x, sum view y, n with a view]
def _new_cell() -> list:
    return [0, set(), 0.0, 0.0, 0]


def _hood(cells: dict, ix: int, iy: int) -> list:
    return [cells[(ix + dx, iy + dy)] for dx in (-1, 0, 1) for dy in (-1, 0, 1) if (ix + dx, iy + dy) in cells]


def _hood_rounds(cells: dict, ix: int, iy: int) -> set:
    out: set = set()
    for c in _hood(cells, ix, iy):
        out |= c[1]
    return out


def _hotspots(cat_cells: dict, league_cells: dict | None, league_rounds: int, top: int = 4) -> list[dict]:
    """Greedy: best 3x3 neighbourhood, take it out, repeat. Rounds are counted as a union, not a sum."""
    left = dict(cat_cells)
    out: list[dict] = []
    for _ in range(top):
        best = None
        for (ix, iy) in sorted(left):
            r = _hood_rounds(left, ix, iy)
            if best is None or len(r) > best[0]:
                best = (len(r), ix, iy, r)
        if best is None or best[0] < 2:
            break
        n, ix, iy, rounds = best
        hood = _hood(left, ix, iy)
        casts = sum(c[0] for c in hood)
        aim = circular_mean(sum(c[2] for c in hood), sum(c[3] for c in hood), sum(c[4] for c in hood))
        lg = len(_hood_rounds(league_cells, ix, iy)) if league_cells is not None else 0
        out.append({"ix": ix, "iy": iy, "rounds": n, "casts": casts, "aim": aim,
                    "league_rounds": lg, "league_total": league_rounds, "evidence": evidence(rounds)})
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                left.pop((ix + dx, iy + dy), None)
    return out


# --- predictability ------------------------------------------------------------
def _focus(counts: list[int]) -> float:
    """1 - normalised Shannon entropy. 1 = every cast in one cell, 0 = spread evenly.
    Normalised by ln(min(n, cells)) so a small sample cannot look 'focused' just because
    it has few casts to spread around."""
    n = sum(counts)
    if n < 2:
        return 0.0
    h = -sum((c / n) * math.log(c / n) for c in counts if c)
    hmax = math.log(min(n, GRID_N * GRID_N))
    return max(0.0, min(1.0, 1 - h / hmax)) if hmax > 0 else 0.0


def predictability(rounds: int, util_cells: dict | None, util_hot: list[dict], op: dict) -> dict:
    """Descriptive 0-100 score for how readable a team's habits are on one map and side.

    Components (each 0..1, higher = easier to read), averaged with equal weight:
      util_spot  share of rounds that hit the team's top utility spot
      util_focus 1 - normalised entropy of where placeable utility is cast from
      op_player  share of Operator rounds carried by one player        (needs >= 8 Operator rounds)
      op_timing  how lopsided the first-fight time bucket is            (needs >= 8 tracked fights)
      op_spot    share of first fights inside the top 3x3 block         (needs >= 8 tracked fights)
    Gated: fewer than 20 rounds or 30 utility casts => no score, with the reason.
    Not validated against outcomes; it only describes repetition in the sample."""
    n_casts = sum(c[0] for c in util_cells.values()) if util_cells else 0
    if rounds < MIN_SIDE_ROUNDS:
        return {"eligible": False, "reason": f"only {rounds} rounds, need {MIN_SIDE_ROUNDS}", "score": None, "components": []}
    if n_casts < MIN_UTIL_CASTS or not util_hot:
        return {"eligible": False, "reason": f"only {n_casts} placeable casts, need {MIN_UTIL_CASTS}", "score": None, "components": []}
    comps = []
    top = util_hot[0]
    comps.append({"key": "util_spot", "label": "Same utility spot", "value": round(top["rounds"] / rounds, 3), "n": rounds,
                  "detail": f"top spot used in {top['rounds']}/{rounds} rounds"})
    comps.append({"key": "util_focus", "label": "Utility concentration", "value": round(_focus([c[0] for c in util_cells.values()]), 3),
                  "n": n_casts, "detail": f"{n_casts} casts across {len(util_cells)} cells"})
    players = op["players"]
    if op["rounds_with_operator"] >= MIN_OP_ROUNDS and players:
        main = players[0]
        comps.append({"key": "op_player", "label": "Same Operator player", "value": round(main["rounds"] / op["rounds_with_operator"], 3),
                      "n": op["rounds_with_operator"], "detail": f"{main['name']} in {main['rounds']}/{op['rounds_with_operator']} Operator rounds"})
        if main["engagements"] >= MIN_OP_ROUNDS:
            tmax = max(main["times"].values())
            tshare = tmax / main["engagements"]
            comps.append({"key": "op_timing", "label": "Same first-fight timing", "value": round(max(0.0, (tshare - 1 / 3) / (2 / 3)), 3),
                          "n": main["engagements"], "detail": f"{tmax}/{main['engagements']} first fights in one time window"})
            cells = {(ix, iy): [n, set(), 0, 0, 0] for ix, iy, n in main["cells"]}
            best = max((sum(c[0] for c in _hood(cells, ix, iy)) for (ix, iy) in cells), default=0)
            comps.append({"key": "op_spot", "label": "Same first-fight spot", "value": round(best / main["engagements"], 3),
                          "n": main["engagements"], "detail": f"{best}/{main['engagements']} first fights in the top block"})
    score = round(100 * sum(c["value"] for c in comps) / len(comps), 1)
    return {"eligible": True, "reason": None, "score": score, "components": comps}


class _Bucket:
    """Everything we know about one (team, map, side)."""

    def __init__(self) -> None:
        self.rounds: set = set()
        self.series: set = set()
        self.games: set = set()
        self.util: dict[str, dict] = {}      # ability -> block
        self.cat_util: dict[str, dict] = {}  # category / "all" -> block (rounds are unions, so exact)
        self.op_rounds: set = set()
        self.op_players: dict[str, dict] = {}


def _blank_ability(agent: str) -> dict:
    return {"agent": agent, "casts": 0, "rounds": set(), "cells": defaultdict(_new_cell)}


def _add_cast(block: dict, c, ix: int, iy: int) -> None:
    block["casts"] += 1
    block["rounds"].add(c.key)
    cell = block["cells"][(ix, iy)]
    cell[0] += 1
    cell[1].add(c.key)
    if c.view_x is not None and c.view_y is not None:
        norm = math.hypot(c.view_x, c.view_y)
        if norm > 1e-6:  # purely vertical aim carries no direction on the map
            cell[2] += c.view_x / norm
            cell[3] += c.view_y / norm
            cell[4] += 1


MIN_SPAWN_SAMPLES = 10


def orientation(spawns) -> dict:
    """Per map: where attackers and defenders start (0..1 of the bounds) and how many quarter turns
    (counter-clockwise) turn the map so attackers start at the bottom and defenders at the top.
    The turn is a presentation choice. It is only offered when the attack->defense vector is clear
    (spawn centroids at least 0.12 apart) and enough samples exist."""
    import math
    acc: dict[tuple[str, str], list[float]] = defaultdict(lambda: [0.0, 0.0, 0])
    for sp in spawns:
        a = acc[(sp.map_name, sp.side)]
        a[0] += sp.nx; a[1] += sp.ny; a[2] += 1
    out: dict[str, dict] = {}
    for m in sorted({k[0] for k in acc}):
        at, de = acc.get((m, "attack")), acc.get((m, "defense"))
        if not at or not de or min(at[2], de[2]) < MIN_SPAWN_SAMPLES:
            continue
        a = (at[0] / at[2], at[1] / at[2]); d = (de[0] / de[2], de[1] / de[2])
        dx, dy = d[0] - a[0], d[1] - a[1]
        dist = math.hypot(dx, dy)
        rot = 0
        if dist >= 0.12:
            theta = math.degrees(math.atan2(dy, dx))
            rot = round((90 - theta) / 90) % 4
        out[m] = {"attack": [round(a[0], 3), round(a[1], 3)], "defense": [round(d[0], 3), round(d[1], 3)],
                  "rot": rot, "samples": min(at[2], de[2]), "separation": round(dist, 3)}
    return out


def aggregate(data: ParsedData, categories: dict[str, str], min_casts: int = 1) -> dict:
    bounds = {(g.series_id, g.game_id): g.bounds for g in data.games if g.bounds}
    maps_seen: set[str] = set()
    buckets: dict[tuple[str, str, str], _Bucket] = defaultdict(_Bucket)
    league: dict[tuple[str, str], _Bucket] = defaultdict(_Bucket)
    team_names: dict[str, str] = {}

    def touch(tid: str, m: str, side: str) -> list[_Bucket]:
        return [buckets[(tid, m, side)], league[(m, side)]]

    for r in data.rounds:
        maps_seen.add(r.map_name)
        team_names[r.team_id] = r.team_name
        for b in touch(r.team_id, r.map_name, r.side):
            b.rounds.add(r.key)
            b.series.add(r.key.series_id)
            b.games.add(r.key.game_id)

    for c in data.casts:
        bd = bounds.get((c.key.series_id, c.key.game_id))
        if bd is None:
            continue
        ix, iy = _cell(bd, c.x, c.y)
        for b in touch(c.team_id, c.map_name, c.side):
            _add_cast(b.util.setdefault(c.ability, _blank_ability(c.agent)), c, ix, iy)
            for cat in ("all", categories.get(c.ability, "other")):
                _add_cast(b.cat_util.setdefault(cat, _blank_ability("")), c, ix, iy)

    for o in data.operator_rounds:
        for b in touch(o.team_id, o.map_name, o.side):
            b.op_rounds.add(o.key)
            p = b.op_players.setdefault(o.player_id, {
                "name": o.player_name, "rounds": set(), "engagements": 0,
                "times": defaultdict(int), "time_rounds": defaultdict(set), "cells": defaultdict(int)})
            p["rounds"].add(o.key)
            if o.engage_t_s is not None:
                p["engagements"] += 1
                for label, lo, hi in TIME_BUCKETS:
                    if lo <= o.engage_t_s < hi:
                        p["times"][label] += 1
                        p["time_rounds"][label].add(o.key)
                bd = bounds.get((o.key.series_id, o.key.game_id))
                if bd and o.engage_x is not None and o.engage_y is not None:
                    p["cells"][_cell(bd, o.engage_x, o.engage_y)] += 1

    def dump(b: _Bucket, lg: _Bucket | None = None) -> dict:
        def pack(a: dict) -> dict:
            cells = [[ix, iy, v[0], len(v[1])] for (ix, iy), v in sorted(a["cells"].items()) if v[0] >= min_casts]
            return {"agent": a["agent"], "casts": a["casts"], "rounds": len(a["rounds"]), "cells": cells}

        util = {ab: {"category": categories.get(ab, "other"), **pack(a)} for ab, a in b.util.items()}
        by_category = {}
        for cat, a in b.cat_util.items():
            by_category[cat] = pack(a)
            lcells = lg.cat_util[cat]["cells"] if lg is not None and cat in lg.cat_util else None
            by_category[cat]["hotspots"] = _hotspots(a["cells"], lcells, len(lg.rounds) if lg else 0)
        players = []
        for pid, p in sorted(b.op_players.items(), key=lambda kv: (-len(kv[1]["rounds"]), kv[0])):
            players.append({
                "player_id": pid, "name": p["name"], "rounds": len(p["rounds"]),
                "engagements": p["engagements"],
                "times": {label: p["times"].get(label, 0) for label, _, _ in TIME_BUCKETS},
                "cells": [[ix, iy, n] for (ix, iy), n in sorted(p["cells"].items())],
                "evidence": {"rounds": evidence(p["rounds"]),
                             "by_time": {label: evidence(p["time_rounds"].get(label, set())) for label, _, _ in TIME_BUCKETS}}})
        out = {"rounds": len(b.rounds), "matches": len(b.series), "games": len(b.games),
               "utility": util, "by_category": by_category,
               "operator": {"rounds_with_operator": len(b.op_rounds), "players": players}}
        if lg is not None:  # team buckets only
            pc = b.cat_util.get("placeable") or b.cat_util.get("all")
            key = "placeable" if "placeable" in b.cat_util else "all"
            out["predictability"] = predictability(
                len(b.rounds), pc["cells"] if pc else None,
                by_category.get(key, {}).get("hotspots", []), out["operator"])
        return out

    teams_out: dict[str, dict] = {}
    for (tid, m, side), b in buckets.items():
        teams_out.setdefault(tid, {"name": team_names.get(tid, tid), "maps": {}})
        teams_out[tid]["maps"].setdefault(m, {})[side] = dump(b, league[(m, side)])
    league_out: dict[str, dict] = {}
    for (m, side), b in league.items():
        league_out.setdefault(m, {})[side] = dump(b)

    # league average + rank of the predictability score, among teams that passed the gates
    for m in maps_seen:
        for side in ("attack", "defense"):
            scored = [(tid, t["maps"][m][side]["predictability"]["score"]) for tid, t in teams_out.items()
                      if m in t["maps"] and side in t["maps"][m]
                      and t["maps"][m][side]["predictability"]["eligible"]]
            if not scored:
                continue
            avg = round(sum(s for _, s in scored) / len(scored), 1)
            order = sorted(scored, key=lambda x: (-x[1], x[0]))
            for rank, (tid, _) in enumerate(order, 1):
                pr = teams_out[tid]["maps"][m][side]["predictability"]
                pr["league_avg"], pr["rank"], pr["of"] = avg, rank, len(scored)

    return {"orientation": orientation(data.spawns), "grid_n": GRID_N, "maps": sorted(maps_seen), "teams": teams_out, "league": league_out,
            "time_buckets": [lbl for lbl, _, _ in TIME_BUCKETS], "series_labels": data.series_labels}


def _sids_in(obj, acc: set) -> None:
    if isinstance(obj, dict):
        ev = obj.get("evidence")
        if isinstance(ev, dict) and "rounds" in ev and isinstance(ev["rounds"], list):
            acc.update(r[0] for r in ev["rounds"] if isinstance(r, list) and r)
        for v in obj.values():
            _sids_in(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            _sids_in(v, acc)


def write_output(agg: dict, out_dir: str | Path, *, synthetic: bool, home_names: list[str],
                 generated_at: str, source_note: str) -> None:
    """index.json (small) + teams/<id>.json (one per team) + league.json."""
    out = Path(out_dir)
    (out / "teams").mkdir(parents=True, exist_ok=True)
    labels = agg.get("series_labels", {})
    index_teams = []
    for tid, t in sorted(agg["teams"].items(), key=lambda kv: (kv[1]["name"].lower(), kv[0])):
        rounds = sum(side["rounds"] for mp in t["maps"].values() for side in mp.values())
        matches = max((side["matches"] for mp in t["maps"].values() for side in mp.values()), default=0)
        index_teams.append({"id": tid, "name": t["name"], "rounds": rounds, "matches": matches,
                            "is_home": any(h.lower() in t["name"].lower() for h in home_names)})
        used: set = set()
        _sids_in(t, used)
        t = {**t, "series": {sid: labels.get(sid, f"series {sid}") for sid in sorted(used)}}
        (out / "teams" / f"{tid}.json").write_text(json.dumps(t, separators=(",", ":")), encoding="utf-8")
    (out / "league.json").write_text(json.dumps(agg["league"], separators=(",", ":")), encoding="utf-8")
    index = {"synthetic": synthetic, "generated_at": generated_at, "source_note": source_note,
             "grid_n": agg["grid_n"], "maps": agg["maps"], "orientation": agg.get("orientation", {}), "time_buckets": agg["time_buckets"],
             "teams": index_teams,
             "gates": {"min_side_rounds": MIN_SIDE_ROUNDS, "min_util_casts": MIN_UTIL_CASTS, "min_op_rounds": MIN_OP_ROUNDS}}
    (out / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")

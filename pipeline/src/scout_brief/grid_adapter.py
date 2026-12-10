"""GRID feed + ability supplement -> normalised records.

This module contains no guesses about JSON paths: those all live in grid_schema.py
(assumptions A1..A9). If real data disagrees with an assumption, fix grid_schema.py.
"""
from __future__ import annotations

import math
from collections.abc import Iterable

from . import grid_schema as gs
from .meta import GameInfo
from .models import (Bounds, Cast, GameMeta, OperatorRound, ParsedData, RoundKey, RoundRecord, SpawnSample)

# kept for backwards compatibility with earlier imports
side_for_round = gs.side_for_round


def _number(value: object) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _best_position(cast: dict) -> tuple[float, float, float | None, float | None] | None:
    """(x, y, view_x, view_y). Prefer the interpolated state; on gap_exceeded use the closest frame.

    Documented in the supplement README: quality ok / missing_after / missing_before carry a usable
    `interpolated`; gap_exceeded must not use it; missing_both has none.
    """
    q = cast.get("quality")
    src = None
    if q in ("ok", "missing_after", "missing_before") and cast.get("interpolated"):
        src = cast["interpolated"]
    elif q == "gap_exceeded":
        frames = [f for f in (cast.get("frame_before"), cast.get("frame_after"))
                  if isinstance(f, dict) and _number(f.get("offset_ms"))]
        if frames:
            src = min(frames, key=lambda fr: abs(fr["offset_ms"]))
    if not isinstance(src, dict):
        return None
    p = src.get("position")
    if not isinstance(p, dict) or not _number(p.get("x")) or not _number(p.get("y")):
        return None
    v = src.get("view") or {}
    if not isinstance(v, dict):
        v = {}
    vx, vy = v.get("x"), v.get("y")
    return p["x"], p["y"], vx if _number(vx) else None, vy if _number(vy) else None


class _RoundClock:
    def __init__(self, round_no: int, side_by_team: dict[str, str]):
        self.round_no = round_no
        self.side_by_team = side_by_team
        self.live_at: float | None = None
        self.ended_at: float | None = None
        self.spawn: dict[str, tuple[float, float]] = {}
        self.won = False  # team-won-round seen (a round with no winner was voided, e.g. 2819676 round 13)
        self.operator_holders: set[str] = set()
        self.first_op_kill: dict[str, tuple[float, float | None, float | None]] = {}


def parse_series(series_id: str, envelopes: Iterable[dict], supplement: Iterable[dict],
                 games: list[GameInfo], probe: dict | None = None) -> ParsedData:
    """Parse one series. `games` comes from meta.load_games(). `probe`, if given, is filled with
    counters that `scout-brief inspect` uses to test the assumptions in grid_schema."""
    game_by_id = {g.game_id: g for g in games}
    out = ParsedData()
    rounds_by_game: dict[str, list[_RoundClock]] = {}
    bounds_by_game: dict[str, Bounds] = {}
    current: _RoundClock | None = None
    current_game: str | None = None
    rolled_back: set[str] = set()
    pr = probe if probe is not None else {}
    pr.setdefault("game_ids", set()); pr.setdefault("bounds", {}); pr.setdefault("round_start_sides", 0)
    pr.setdefault("players_seen", 0); pr.setdefault("operator_rounds", 0); pr.setdefault("op_kills_with_pos", 0)
    fallback_checks: list[bool] = []
    previous_env = None

    for env in envelopes:
        if not isinstance(env, dict) or env == previous_env:
            continue
        previous_env = env
        try:
            t = gs.parse_ts(env.get("occurredAt"))
        except (AttributeError, TypeError, ValueError, OverflowError):
            continue
        seen_events: list[dict] = []
        for ev in env.get("events") or []:
            if not isinstance(ev, dict) or not ev.get("type"):
                continue
            if ev.get("id") and ev in seen_events:
                continue
            seen_events.append(ev)
            typ = ev["type"]
            gstates = gs.game_states(ev)

            if typ == "series-!started-game" and gstates:
                rolled_back.add(gs.current_game_id(ev))  # README: abandoned maps are rolled back
                continue

            gid = gs.current_game_id(ev)
            if gid is not None:
                pr["game_ids"].add(gid)
                if gid != current_game:
                    current = None
                    current_game = gid
                if gid in game_by_id:
                    b = gs.game_bounds(gs.current_game(ev))
                    if b:
                        bounds_by_game[gid] = b
                        pr["bounds"][gid] = b

            if typ == "game-!started-round" and current_game in game_by_id:
                clocks = rounds_by_game.get(current_game, [])
                rno = gs.round_number(ev)
                for i in range(len(clocks) - 1, -1, -1):  # drop the latest attempt of that round
                    if rno is None or clocks[i].round_no == rno:
                        clocks.pop(i)
                        break
                current = clocks[-1] if clocks else None

            elif typ == "game-started-round" and current_game in game_by_id:
                gi = game_by_id[current_game]
                rounds_by_game.setdefault(current_game, [])
                if current is not None and current.ended_at is None:
                    current.ended_at = math.nextafter(t, -math.inf)
                round_no = gs.round_number(ev) or len(rounds_by_game[current_game]) + 1
                sides = gs.sides_at_round_start(ev)
                if sides:
                    pr["round_start_sides"] += 1
                    for tid, s0 in gi.team_start_side.items():  # A4 probe: does the swap rule match the feed?
                        start = gs.normalise_side(s0)
                        if start and tid in sides:
                            fallback_checks.append(gs.side_for_round(start, round_no) == sides[tid])
                else:
                    for tid, s0 in gi.team_start_side.items():
                        start = gs.normalise_side(s0)
                        if start:
                            sides[tid] = gs.side_for_round(start, round_no)
                current = _RoundClock(round_no, sides)
                rounds_by_game[current_game].append(current)

            elif typ == "round-ended-freezetime" and current is not None:
                current.live_at = t
                pr["players_seen"] += len(gs.players_in_state(ev))
                holders = gs.operator_holders(ev)
                if holders:
                    pr["operator_rounds"] += 1
                current.operator_holders |= holders
                bd = bounds_by_game.get(current_game)
                if bd is not None and bd.max_x > bd.min_x and bd.max_y > bd.min_y:
                    for tid, pts in gs.team_positions(ev).items():
                        sd = current.side_by_team.get(tid)
                        if sd:
                            current.spawn[tid] = ((sum(p[0] for p in pts) / len(pts) - bd.min_x) / (bd.max_x - bd.min_x),
                                                  (sum(p[1] for p in pts) / len(pts) - bd.min_y) / (bd.max_y - bd.min_y))

            elif typ == "player-killed-player" and current is not None and current.live_at is not None and t >= current.live_at:
                hit = gs.kill_by_operator(ev, current.operator_holders)
                if hit:
                    current.operator_holders.add(hit[0])  # picked up mid-round
                previous = current.first_op_kill.get(hit[0]) if hit else None
                if hit and (previous is None or t - current.live_at < previous[0]):
                    pid, x, y = hit
                    if previous is not None and previous[1] is not None and previous[2] is not None:
                        pr["op_kills_with_pos"] -= 1
                    current.first_op_kill[pid] = (t - current.live_at, x, y)
                    if x is not None and y is not None:
                        pr["op_kills_with_pos"] += 1

            elif typ == "team-won-round" and current is not None:
                current.won = True

            elif typ == "team-!won-round" and current is not None:
                current.won = False

            elif typ == "game-ended-round" and current is not None:
                current.ended_at = t

    pr["fallback_agrees"] = (all(fallback_checks) if fallback_checks else None)

    # A round that started and ended without a winner was voided (found in real data: series 2819676
    # round 13, 2819687 round 12). The score sum does not count it, so neither do we.
    for gid in rounds_by_game:
        rounds_by_game[gid] = [rc for rc in rounds_by_game[gid] if rc.won]

    # --- rounds + operator rounds ------------------------------------------------
    for gid, clocks in rounds_by_game.items():
        if gid in rolled_back or gid not in game_by_id:
            continue
        gi = game_by_id[gid]
        out.games.append(GameMeta(series_id, gid, gi.map_name, bounds_by_game.get(gid)))
        team_names = {p.team_id: p.team_name for p in gi.players.values()}
        for rc in clocks:
            key = RoundKey(series_id, gid, rc.round_no)
            for tid, side in rc.side_by_team.items():
                out.rounds.append(RoundRecord(key, gi.map_name, tid, team_names.get(tid, tid), side))
            for tid, (nx, ny) in rc.spawn.items():
                out.spawns.append(SpawnSample(gi.map_name, rc.side_by_team[tid], nx, ny))
            for pid in rc.operator_holders:
                p = gi.players.get(pid)
                if not p or p.team_id not in rc.side_by_team:
                    continue
                t_s, x, y = rc.first_op_kill.get(pid, (None, None, None))
                out.operator_rounds.append(OperatorRound(
                    key, gi.map_name, p.team_id, rc.side_by_team[p.team_id], pid, p.name, t_s, x, y))

    # --- casts from the supplement -------------------------------------------------
    matched = dropped = 0
    windows = {gid: [(rc.round_no, rc.live_at, rc.ended_at) for rc in clocks if rc.live_at is not None]
               for gid, clocks in rounds_by_game.items()}
    by_no = {gid: {rc.round_no: rc for rc in clocks} for gid, clocks in rounds_by_game.items()}
    seen_casts: set[str] = set()
    for c in supplement:
        if not isinstance(c, dict):
            continue
        gid = c.get("game_id")
        if gid in rolled_back or gid not in game_by_id or not c.get("ability"):
            continue
        cast_id = c.get("grid_event_id")
        if isinstance(cast_id, str) and cast_id and cast_id in seen_casts:
            continue
        gi = game_by_id[gid]
        p = gi.players.get(c.get("player_id"))
        pos = _best_position(c)
        if p is None or pos is None:
            continue
        try:
            tc = gs.parse_ts(c.get("occurred_at"))
        except (AttributeError, TypeError, ValueError, OverflowError):
            continue
        rno = gs.cast_round(windows.get(gid, []), tc)
        rc = by_no.get(gid, {}).get(rno) if rno else None
        if rc is None or p.team_id not in rc.side_by_team:
            dropped += 1  # buy-phase signature abilities etc.
            continue
        matched += 1
        if isinstance(cast_id, str) and cast_id:
            seen_casts.add(cast_id)
        out.casts.append(Cast(RoundKey(series_id, gid, rc.round_no), gi.map_name, p.team_id,
                              rc.side_by_team[p.team_id], p.player_id, p.name, p.agent,
                              c["ability"], tc - rc.live_at, pos[0], pos[1], c.get("quality", "ok"),
                              pos[2], pos[3]))
    pr["casts_matched"] = matched
    pr["casts_dropped_frac"] = dropped / (matched + dropped) if (matched + dropped) else 1.0
    pr["meta_side_values"] = sorted({s for g in games for s in g.team_start_side.values()})
    pr["meta_sides_ok"] = bool(pr["meta_side_values"]) and all(gs.normalise_side(s) for s in pr["meta_side_values"])
    return out


def inspect_series(series_id, envelopes, supplement, games) -> list[tuple[str, bool, str, str]]:
    """Run parse_series with a probe and evaluate each assumption. -> [(id, ok, detail, fix_in)]"""
    probe: dict = {}
    parse_series(series_id, envelopes, supplement, games, probe)
    return [(a.id, *a.check(probe), a.fix_in) for a in gs.ASSUMPTIONS]

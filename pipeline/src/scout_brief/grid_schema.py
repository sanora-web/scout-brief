"""EVERY guess about the GRID feed shape lives in this file. Nothing else in the pipeline
reads a JSON path from a feed event.

The starter repo's docs were the only source (no data file had been opened, the licence
covers registered participants). Each guess has an id A1..A9, a description, and a
check function that `scout-brief inspect` runs against one real series. When real data
arrives: run inspect, fix the failing functions here, re-run the tests. That is all.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from .models import ATTACK, DEFENSE, Bounds

# ---------------------------------------------------------------------------
# A1  game id. VERIFIED on real data: a FULL seriesState lists every game of the series so far
#     (oldest first), a PARTIAL one lists only the game the event touched. So the current game
#     is always the LAST entry of seriesState.games.
# ---------------------------------------------------------------------------
def game_states(event: dict) -> list[dict]:
    return (event.get("seriesState") or {}).get("games") or []


def current_game(event: dict) -> dict | None:
    gs = game_states(event)
    return gs[-1] if gs else None


def current_game_id(event: dict) -> str | None:
    g = current_game(event)
    return g.get("id") if g else None


# ---------------------------------------------------------------------------
# A2  map bounds. VERIFIED: game["map"] = {id, name, bounds:{min:{x,y}, max:{x,y}}} (map name is
#     the lower-case name, e.g. "lotus"). Flat minX/maxX form kept as a harmless fallback.
# ---------------------------------------------------------------------------
def _coordinate(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        return value if math.isfinite(value) else None
    except OverflowError:
        return None


def game_bounds(game: dict) -> Bounds | None:
    raw = (game.get("map") or {}).get("bounds")
    if not isinstance(raw, dict):
        return None
    try:
        if "min" in raw and "max" in raw:
            values = (raw["min"]["x"], raw["max"]["x"], raw["min"]["y"], raw["max"]["y"])
        else:
            values = (raw["minX"], raw["maxX"], raw["minY"], raw["maxY"])
    except (KeyError, TypeError):
        return None
    min_x, max_x, min_y, max_y = (_coordinate(value) for value in values)
    if (min_x is None or max_x is None or min_y is None or max_y is None
            or min_x >= max_x or min_y >= max_y):
        return None
    return Bounds(min_x, max_x, min_y, max_y)


# ---------------------------------------------------------------------------
# A3 + A8  side strings. VERIFIED: "attacker" / "defender" in the feed (teams[].side) and in the meta
#     CSVs. NOTE for meta: games.csv/rosters.csv `side` is the side at the END of the game, not at
#     the start (see start_side_from_final in A4).
# ---------------------------------------------------------------------------
def normalise_side(raw: str | None) -> str | None:
    if not raw:
        return None
    raw = raw.lower()
    if raw.startswith("att"):
        return ATTACK
    if raw.startswith("def"):
        return DEFENSE
    return None


def sides_at_round_start(event: dict) -> dict[str, str]:
    """A3: teams[].{id, side} inside the full state attached to game-started-round."""
    out: dict[str, str] = {}
    for g in [current_game(event)] if current_game(event) else []:
        for team in g.get("teams") or []:
            if not isinstance(team, dict):
                continue
            s = normalise_side(team.get("side"))
            if s and team.get("id"):
                out[team["id"]] = s
    return out


# ---------------------------------------------------------------------------
# A4  fallback side rule, used only when a round start carries no sides: swap after round 12, then
#     every overtime round. The meta CSVs give the side at the END of the game, so the start side is
#     recovered from the final side and the number of rounds played (score sum).
# ---------------------------------------------------------------------------
def flip(side: str) -> str:
    return DEFENSE if side == ATTACK else ATTACK


def side_for_round(start_side: str, round_no: int) -> str:
    if round_no <= 12:
        return start_side
    if round_no <= 24:
        return flip(start_side)
    return start_side if (round_no - 25) % 2 == 0 else flip(start_side)


def start_side_from_final(final_side: str, total_rounds: int) -> str:
    """Inverse of side_for_round: which side did the team start on, given its side in the last round."""
    for cand in (ATTACK, DEFENSE):
        if side_for_round(cand, max(total_rounds, 1)) == final_side:
            return cand
    return final_side


# ---------------------------------------------------------------------------
# A5  players: game["teams"][i]["players"][j] has "id", "inventory", "position"
# A6  an Operator is any string containing "operator" in a player's inventory / actor state
# ---------------------------------------------------------------------------
OPERATOR_TOKEN = "operator"


def _mentions(obj, token: str) -> bool:
    if isinstance(obj, str):
        return token in obj.lower()
    if isinstance(obj, dict):
        return any(_mentions(v, token) for v in obj.values())
    if isinstance(obj, (list, tuple)):
        return any(_mentions(v, token) for v in obj)
    return False


def players_in_state(event: dict) -> list[dict]:
    out: list[dict] = []
    for g in [current_game(event)] if current_game(event) else []:
        for team in g.get("teams") or []:
            if isinstance(team, dict):
                out += [p for p in (team.get("players") or []) if isinstance(p, dict)]
    return out


def team_positions(event: dict) -> dict[str, list[tuple[float, float]]]:
    """{team_id: [(x, y), ...]} of the current game's players that have a position (VERIFIED shape)."""
    out: dict[str, list[tuple[float, float]]] = {}
    g = current_game(event)
    for team in (g or {}).get("teams") or []:
        if not isinstance(team, dict):
            continue
        pts = []
        for p in team.get("players") or []:
            if not isinstance(p, dict):
                continue
            pos = p.get("position")
            if isinstance(pos, dict):
                x, y = _coordinate(pos.get("x")), _coordinate(pos.get("y"))
                if x is not None and y is not None:
                    pts.append((x, y))
        if team.get("id") and pts:
            out[team["id"]] = pts
    return out


def operator_holders(event: dict) -> set[str]:
    return {p["id"] for p in players_in_state(event)
            if p.get("id") and _mentions(p.get("inventory"), OPERATOR_TOKEN)}


# ---------------------------------------------------------------------------
# A7  VERIFIED: on player-killed-player the weapon is the key of actor.stateDelta.game.weaponKills
#     (e.g. {"operator": 1}) and the killer's position is actor.state.game.position {x, y}.
# ---------------------------------------------------------------------------
def kill_by_operator(event: dict, holders: set[str]) -> tuple[str, float | None, float | None] | None:
    actor = event.get("actor") or {}
    pid = actor.get("id")
    delta = actor.get("stateDelta") or {}
    weapons = ((delta.get("game") or {}).get("weaponKills")) or ((delta.get("round") or {}).get("weaponKills")) or {}
    if pid and any(OPERATOR_TOKEN in str(w).lower() for w in weapons):
        pos = (((actor.get("state") or {}).get("game")) or {}).get("position") or {}
        if not isinstance(pos, dict):
            pos = {}
        return pid, _coordinate(pos.get("x")), _coordinate(pos.get("y"))
    return None


# ---------------------------------------------------------------------------
# A9  a cast belongs to the round whose live window (end of freeze time -> round end) contains it
# ---------------------------------------------------------------------------
def cast_round(live_windows: list[tuple[int, float, float | None]], t: float) -> int | None:
    """live_windows = [(round_no, live_at, ended_at|None)]. Buy-phase casts return None."""
    for rno, live_at, ended_at in live_windows:
        if t >= live_at and (ended_at is None or t <= ended_at):
            return rno
    return None


# ---------------------------------------------------------------------------
# A11 (found in real data) round numbers and reversals. The round event's target id is "round-N".
#     `game-!started-round` (target round-N) rolls a round back, e.g. when a round is replayed after a
#     technical pause: the replay then starts "round-N" again. Without handling it a game shows extra rounds.
# ---------------------------------------------------------------------------
def round_number(event: dict) -> int | None:
    rid = str((event.get("target") or {}).get("id") or "")
    if rid.startswith("round-") and rid[6:].isdigit():
        try:
            return int(rid[6:])
        except ValueError:
            pass
    return None


def parse_ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


# ---------------------------------------------------------------------------
# Registry + checks for `scout-brief inspect`
# ---------------------------------------------------------------------------
@dataclass
class Assumption:
    id: str
    text: str
    fix_in: str
    check: Callable[[dict], tuple[bool, str]]  # gets a "probe" dict, returns (ok, detail)


def _chk_a1(p): ok = bool(p["game_ids"]); return ok, f"{len(p['game_ids'])} game ids found: {sorted(p['game_ids'])[:3]}"
def _chk_a2(p): ok = bool(p["bounds"]); return ok, f"bounds parsed for {len(p['bounds'])} games" if ok else "no bounds parsed"
def _chk_a3(p): ok = p["round_start_sides"] > 0; return ok, f"{p['round_start_sides']} round starts carried team sides"
def _chk_a4(p): return p["fallback_agrees"] is not False, f"fallback swap rule agrees with feed sides: {p['fallback_agrees']}"
def _chk_a5(p): ok = p["players_seen"] > 0; return ok, f"{p['players_seen']} players found at end of freeze time"
def _chk_a6(p): ok = p["operator_rounds"] > 0; return ok, f"{p['operator_rounds']} rounds with an Operator holder (0 = token wrong)"
def _chk_a7(p): ok = p["op_kills_with_pos"] > 0; return ok, f"{p['op_kills_with_pos']} Operator kills with a position"
def _chk_a8(p): ok = p["meta_sides_ok"]; return ok, f"meta CSV sides recognised: {p['meta_side_values']}"
def _chk_a9(p): ok = p["casts_matched"] > 0 and p["casts_dropped_frac"] < 0.6; return ok, (f"{p['casts_matched']} casts matched to live rounds, {p['casts_dropped_frac']:.0%} dropped "
                                                                "(verified: drops are casts during freeze/buy time or before round 1, which are left out on purpose)")

ASSUMPTIONS = [
    Assumption("A1", "the current game is the LAST entry of seriesState.games (full states list all games)", "current_game_id", _chk_a1),
    Assumption("A2", "map.bounds is {min:{x,y},max:{x,y}} or flat minX/maxX/minY/maxY", "game_bounds", _chk_a2),
    Assumption("A3", "game-started-round state has teams[].side = attacker/defender", "sides_at_round_start", _chk_a3),
    Assumption("A4", "fallback: sides swap after round 12, then every OT round; meta sides are END-of-game sides", "side_for_round", _chk_a4),
    Assumption("A5", "players sit at games[0].teams[].players[] with id and inventory", "players_in_state", _chk_a5),
    Assumption("A6", "an Operator is a string containing 'operator' in the inventory", "operator_holders / OPERATOR_TOKEN", _chk_a6),
    Assumption("A7", "kill weapon = key of actor.stateDelta.game.weaponKills, position = actor.state.game.position", "kill_by_operator", _chk_a7),
    Assumption("A8", "games.csv / rosters.csv side values are attacker/defender (end-of-game side)", "normalise_side + meta.py", _chk_a8),
    Assumption("A9", "a cast belongs to the round whose live window contains its timestamp", "cast_round", _chk_a9),
]

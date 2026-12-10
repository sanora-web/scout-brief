"""Reads the small lookup tables in the GRID starter repo's meta/ folder.

Column names come from the starter README ("Metadata: teams, players, tournaments"):
  NOTE (verified on real data): the `side` columns hold each team's side at the END of the game,
  so the start side is derived from the final side and the number of rounds (score sum).
  games.csv   series_id, game_id, game_number, map, patch, started_at, finished,
              winner_team_id, team1_id/name/side/score, team2_..., session, session_valid
  rosters.csv series_id, game_id, game_number, team_id, team_name, side, player_id,
              player_name, character_id, character_name, participation_status, session
These are metadata tables, not match data, but they are still licensed: read them
from the local clone, never copy them into this repo.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .grid_schema import normalise_side, start_side_from_final


@dataclass
class PlayerInfo:
    player_id: str
    name: str
    team_id: str
    team_name: str
    agent: str
    side: str  # starting side as recorded in rosters.csv (see ASSUMPTION in grid_adapter)


@dataclass
class GameInfo:
    series_id: str
    game_id: str
    map_name: str
    patch: str = ""
    players: dict[str, PlayerInfo] = field(default_factory=dict)  # by player_id
    team_start_side: dict[str, str] = field(default_factory=dict)  # by team_id, START side (derived)
    total_rounds: int = 0


def load_games(meta_dir: str | Path, title: str = "val") -> dict[str, list[GameInfo]]:
    """Returns {series_id: [GameInfo, ...]} for the first (valid) feed session only."""
    meta_dir = Path(meta_dir)
    by_series: dict[str, list[GameInfo]] = defaultdict(list)
    index: dict[tuple[str, str], GameInfo] = {}

    with open(meta_dir / "games.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f, strict=True):
            if None in r:
                raise ValueError("game row has extra fields")
            if r.get("title", title) != title:
                continue
            if r.get("session", "1") != "1" or (r.get("session_valid") or "True").lower() in ("false", "0"):
                continue
            if not all(r.get(key) for key in ("series_id", "game_id", "map")):
                raise ValueError("game row is missing a required series_id, game_id or map")
            g = GameInfo(r["series_id"], r["game_id"], r["map"], r.get("patch") or "")
            try:
                scores = (int(r["team1_score"]), int(r["team2_score"]))
                if all(score >= 0 for score in scores):
                    g.total_rounds = sum(scores)
            except (KeyError, TypeError, ValueError):
                pass
            for n in ("team1", "team2"):
                if r.get(f"{n}_id") and g.total_rounds:
                    final = normalise_side(r.get(f"{n}_side"))
                    g.team_start_side[r[f"{n}_id"]] = (
                        start_side_from_final(final, g.total_rounds) if final else "")
            by_series[g.series_id].append(g)
            index[(g.series_id, g.game_id)] = g

    with open(meta_dir / "rosters.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f, strict=True):
            if None in r:
                raise ValueError("roster row has extra fields")
            if r.get("title", title) != title or r.get("session", "1") != "1":
                continue
            if not all(r.get(key) for key in ("series_id", "game_id")):
                raise ValueError("roster row is missing a required series_id or game_id")
            g = index.get((r["series_id"], r["game_id"]))
            if g is None:
                continue
            if not all(r.get(key) for key in ("player_id", "team_id")):
                raise ValueError("roster row is missing a required player_id or team_id")
            g.players[r["player_id"]] = PlayerInfo(
                r["player_id"], r.get("player_name") or "", r["team_id"], r.get("team_name") or "",
                r.get("character_name") or "", (r.get("side") or "").lower(),
            )
    return by_series

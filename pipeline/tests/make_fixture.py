"""Builds pipeline/tests/fixtures/synthetic_series.json.

EVERYTHING IN THAT FILE IS INVENTED. It follows the documented GRID envelope shape
(README: envelope -> events -> type/actor/target/seriesState) just closely enough to
exercise the adapter. Names, ids, coordinates and timings are made up and match no
real match. Re-run: python pipeline/tests/make_fixture.py
"""
import json
from pathlib import Path

T0 = 1_700_000_000.0


def iso(sec: float) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(T0 + sec, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


BOUNDS = {"min": {"x": 0, "y": 0}, "max": {"x": 10000, "y": 10000}}


def game_state(round_sides, players=None):
    teams = [{"id": "t-red", "side": round_sides[0]}, {"id": "t-blue", "side": round_sides[1]}]
    if players is not None:
        teams[0]["players"] = players.get("t-red", [])
        teams[1]["players"] = players.get("t-blue", [])
    return {"games": [{"id": "g1", "map": {"name": "Synthetic Map", "bounds": BOUNDS}, "teams": teams}]}


def ev(typ, state=None, actor=None):
    e = {"id": f"evt-{typ}", "type": typ, "includesFullState": state is not None and "players" in json.dumps(state)}
    if state is not None:
        e["seriesState"] = state
    if actor:
        e["actor"] = actor
    return e


envelopes, supplement = [], []
seq = 0


def add(sec, event):
    global seq
    seq += 1
    envelopes.append({"id": f"env-{seq}", "occurredAt": iso(sec), "seriesId": "s-fake", "sequenceNumber": seq, "events": [event]})


# two rounds; round 1 red attacks, round 2 same (fixture does not model the half swap)
for rno, base in ((1, 0.0), (2, 100.0)):
    sides = ("attacker", "defender")
    add(base, ev("game-started-round", game_state(sides)))
    holders = {"t-blue": [{"id": "p-blue-1", "inventory": ["Synthetic Sniper (operator)"]}], "t-red": [{"id": "p-red-1", "inventory": ["pistol"]}]}
    add(base + 30, ev("round-ended-freezetime", game_state(sides, holders)))
    # a trap cast by the red player 5 s into the round
    supplement.append({"series_id": "s-fake", "game_id": "g1", "grid_event_id": f"cast-{rno}-a", "in_grid": True,
                       "occurred_at": iso(base + 35), "player_id": "p-red-1", "ability": "synthetic-trap", "slot": "ABILITY_1",
                       "quality": "ok", "interpolated": {"position": {"x": 2000 + rno * 100, "y": 3000, "z": 0}, "view": {"x": 0.0, "y": 1.0, "z": 0.0}}})
    # a buy-phase cast that must be ignored (before freeze time ends)
    supplement.append({"series_id": "s-fake", "game_id": "g1", "grid_event_id": f"cast-{rno}-b", "in_grid": False,
                       "occurred_at": iso(base + 10), "player_id": "p-red-1", "ability": "synthetic-trap", "slot": "ABILITY_1",
                       "quality": "ok", "interpolated": {"position": {"x": 1, "y": 1, "z": 0}}})
    if rno == 1:  # blue sniper gets the first kill 12 s in
        add(base + 42, ev("player-killed-player", None, {"type": "player", "id": "p-blue-1",
            "stateDelta": {"game": {"weaponKills": {"operator": 1}}},
            "state": {"name": "FakeBlue1", "game": {"position": {"x": 7000, "y": 8000}}}}))
    if rno != 3:  # round 3 is a voided round (no winner) used by the test
        add(base + 79, ev("team-won-round", game_state(sides)))
    add(base + 80, ev("game-ended-round", game_state(sides)))

fixture = {
    "_note": "SYNTHETIC TEST DATA. Invented. Not derived from any GRID or Riot data.",
    "games": [{"series_id": "s-fake", "game_id": "g1", "map_name": "Synthetic Map",
               "players": [
                   {"player_id": "p-red-1", "name": "FakeRed1", "team_id": "t-red", "team_name": "Fake Red", "agent": "FakeAgentA"},
                   {"player_id": "p-blue-1", "name": "FakeBlue1", "team_id": "t-blue", "team_name": "Fake Blue", "agent": "FakeAgentB"}],
               "team_start_side": {"t-red": "attack", "t-blue": "defense"}}],
    "envelopes": envelopes,
    "supplement": supplement,
}
out = Path(__file__).parent / "fixtures" / "synthetic_series.json"
out.write_text(json.dumps(fixture, indent=1), encoding="utf-8")
print("wrote", out)

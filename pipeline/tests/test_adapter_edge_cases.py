"""Adapter edge cases using invented events and positions."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scout_brief.grid_adapter import _best_position, parse_series  # noqa: E402
from scout_brief.meta import GameInfo, PlayerInfo  # noqa: E402


def game():
    info = GameInfo("s", "g", "Map", team_start_side={"t": "attack"})
    info.players["p"] = PlayerInfo("p", "Player", "t", "Team", "Agent", "")
    return info


def env(seq, timestamp, typ, game_id="g", **fields):
    event = {"type": typ, "seriesState": {"games": [{"id": game_id}]}, **fields}
    return {"id": f"envelope-{seq}", "sequenceNumber": seq, "occurredAt": timestamp, "events": [event]}


def cast(event_id="c", **fields):
    return {"grid_event_id": event_id, "game_id": "g", "player_id": "p", "ability": "trap",
            "occurred_at": "1970-01-01T00:00:01Z", "quality": "ok",
            "interpolated": {"position": {"x": 1, "y": 2}}, **fields}


def round_events():
    return [env(1, "1969-12-31T23:59:59Z", "game-started-round"),
            env(2, "1970-01-01T00:00:00Z", "round-ended-freezetime"),
            env(3, "1970-01-01T00:00:03Z", "team-won-round"),
            env(4, "1970-01-01T00:00:04Z", "game-ended-round")]


class AdapterEdgeCases(unittest.TestCase):
    def test_epoch_zero_live_time_is_valid(self):
        result = parse_series("s", round_events(), [cast()], [game()])
        self.assertEqual(len(result.casts), 1)
        self.assertEqual(result.casts[0].t_s, 1)

    def test_duplicate_envelope_does_not_create_an_extra_round(self):
        events = round_events()
        events.insert(1, copy.deepcopy(events[0]))
        result = parse_series("s", events, [], [game()])
        self.assertEqual([r.key.round_no for r in result.rounds], [1])

    def test_duplicate_event_in_envelope_does_not_create_an_extra_round(self):
        events = round_events()
        events[0]["events"][0]["id"] = "event-1"
        events[0]["events"].append(copy.deepcopy(events[0]["events"][0]))
        result = parse_series("s", events, [], [game()])
        self.assertEqual([r.key.round_no for r in result.rounds], [1])

    def test_duplicate_supplement_does_not_duplicate_casts(self):
        events = round_events()
        events[1]["occurredAt"] = "1970-01-01T00:00:00.500Z"
        one = cast()
        result = parse_series("s", events, [one, copy.deepcopy(one)], [game()])
        self.assertEqual(len(result.casts), 1)

    def test_unknown_game_events_do_not_finish_previous_game_round(self):
        events = round_events()[:2]
        events.append(env(3, "1970-01-01T00:00:03Z", "team-won-round", "unknown"))
        result = parse_series("s", events, [], [game()])
        self.assertEqual(result.rounds, [])

    def test_missing_envelope_and_supplement_fields_are_skipped(self):
        events = round_events()
        events[1]["occurredAt"] = "1970-01-01T00:00:00.500Z"
        result = parse_series("s", [{"events": None}, {"occurredAt": None, "events": []}] + events,
                              [cast("valid")], [game()])
        self.assertEqual(len(result.casts), 1)

    def test_missing_supplement_fields_are_skipped(self):
        events = round_events()
        events[1]["occurredAt"] = "1970-01-01T00:00:00.500Z"
        broken = [cast(player_id=None), cast(occurred_at=None), {"game_id": "g", "ability": "trap"}]
        result = parse_series("s", events, broken + [cast("valid")], [game()])
        self.assertEqual(len(result.casts), 1)

    def test_missing_event_type_is_skipped(self):
        events = round_events()
        events.insert(1, {"occurredAt": "1970-01-01T00:00:00Z", "events": [{}, None]})
        self.assertEqual(len(parse_series("s", events, [], [game()]).rounds), 1)

    def test_empty_series(self):
        result = parse_series("s", [], [], [])
        self.assertEqual((result.games, result.rounds, result.casts, result.operator_rounds), ([], [], [], []))

    def test_missing_round_end_does_not_steal_later_round_casts(self):
        events = round_events()[:3] + [
            env(4, "1970-01-01T00:00:10Z", "game-started-round"),
            env(5, "1970-01-01T00:00:11Z", "round-ended-freezetime"),
            env(6, "1970-01-01T00:00:13Z", "team-won-round"),
            env(7, "1970-01-01T00:00:14Z", "game-ended-round"),
        ]
        casts = [cast("start", occurred_at="1970-01-01T00:00:10Z"),
                 cast("buy", occurred_at="1970-01-01T00:00:10.500Z"),
                 cast("live", occurred_at="1970-01-01T00:00:12Z")]
        result = parse_series("s", events, casts, [game()])
        self.assertEqual([c.key.round_no for c in result.casts], [2])

    def test_void_round_and_reversed_win_are_excluded(self):
        events = round_events()[:2] + [env(3, "1970-01-01T00:00:02Z", "team-won-round"),
                                       env(4, "1970-01-01T00:00:03Z", "team-!won-round"),
                                       env(5, "1970-01-01T00:00:04Z", "game-ended-round")]
        result = parse_series("s", events, [cast()], [game()])
        self.assertEqual((result.rounds, result.casts), ([], []))

    def test_incomplete_or_non_numeric_position_is_ignored(self):
        for position in (None, {}, {"x": "bad", "y": 2}, {"x": float("nan"), "y": 2},
                         {"x": 10**400, "y": 2}):
            with self.subTest(position=position):
                self.assertIsNone(_best_position(cast(interpolated={"position": position})))

    def test_bad_view_does_not_discard_usable_position(self):
        result = _best_position(cast(interpolated={"position": {"x": 1, "y": 2},
                                                  "view": {"x": "bad", "y": 1}}))
        self.assertEqual(result, (1, 2, None, 1))

    def test_incomplete_frame_offsets_do_not_crash(self):
        self.assertIsNone(_best_position(cast(quality="gap_exceeded",
                                               frame_before={"position": {"x": 1, "y": 2}})))

    def test_earliest_operator_kill_is_used_when_kills_arrive_out_of_order(self):
        events = round_events()
        events[1]["occurredAt"] = "1970-01-01T00:00:00.500Z"
        actor = {"id": "p", "stateDelta": {"game": {"weaponKills": {"operator": 1}}},
                 "state": {"game": {"position": {"x": 1, "y": 2}}}}
        events[2:2] = [env(5, "1970-01-01T00:00:02Z", "player-killed-player", actor=actor),
                       env(6, "1970-01-01T00:00:01Z", "player-killed-player", actor=actor)]
        result = parse_series("s", events, [], [game()])
        self.assertEqual(result.operator_rounds[0].engage_t_s, 0.5)


if __name__ == "__main__":
    unittest.main()
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scout_brief import grid_schema as gs  # noqa: E402
from scout_brief.models import Bounds  # noqa: E402


class SchemaEdgeCasesTest(unittest.TestCase):
    def test_null_teams_and_players_are_skipped(self):
        event = {"seriesState": {"games": [{"teams": [None, {"id": "t", "side": "attack",
                                                              "players": [None, {"id": "p"}]}]}]}}
        self.assertEqual(gs.sides_at_round_start(event), {"t": "attack"})
        self.assertEqual(gs.players_in_state(event), [{"id": "p"}])
        self.assertEqual(gs.team_positions(event), {})
        self.assertEqual(gs.operator_holders(event), set())

    def test_bounds_reject_invalid_coordinates_in_both_shapes(self):
        invalid = (None, "10", True, math.nan, math.inf, -math.inf, 10**400)
        for value in invalid:
            for key, corner, axis in (("minX", "min", "x"), ("maxX", "max", "x"),
                                      ("minY", "min", "y"), ("maxY", "max", "y")):
                nested = {"min": {"x": 0, "y": 0}, "max": {"x": 10, "y": 20}}
                nested[corner][axis] = value
                flat = {"minX": 0, "minY": 0, "maxX": 10, "maxY": 20}
                flat[key] = value
                for bounds in (nested, flat):
                    with self.subTest(value=value, bounds=bounds):
                        self.assertIsNone(gs.game_bounds({"map": {"bounds": bounds}}))

    def test_bounds_require_positive_extent(self):
        for bounds in (
            {"minX": 0, "maxX": 0, "minY": 0, "maxY": 10},
            {"minX": 10, "maxX": 0, "minY": 0, "maxY": 10},
            {"minX": 0, "maxX": 10, "minY": 0, "maxY": 0},
            {"minX": 0, "maxX": 10, "minY": 10, "maxY": 0},
        ):
            with self.subTest(bounds=bounds):
                self.assertIsNone(gs.game_bounds({"map": {"bounds": bounds}}))

    def test_bounds_missing_and_valid(self):
        for game in ({}, {"map": None}, {"map": {"bounds": None}},
                     {"map": {"bounds": {"min": None, "max": {}}}}):
            with self.subTest(game=game):
                self.assertIsNone(gs.game_bounds(game))
        self.assertEqual(gs.game_bounds({"map": {"bounds": {
            "min": {"x": -1, "y": 0}, "max": {"x": 10.5, "y": 20}}}}),
            Bounds(-1, 10.5, 0, 20))
        self.assertEqual(gs.game_bounds({"map": {"bounds": {
            "minX": -1, "minY": 0, "maxX": 10.5, "maxY": 20}}}),
            Bounds(-1, 10.5, 0, 20))

    def test_team_positions_skip_invalid_coordinates(self):
        players = [{"position": {"x": x, "y": 1}} for x in
                   (None, "3", True, math.nan, math.inf, -math.inf, 10**400)]
        players += [{"position": {"x": 1, "y": "bad"}}, {"position": {"x": 1, "y": None}}]
        players += [{"position": {"x": 0, "y": -2.5}}, {"position": None},
                    {"position": {"x": 3}}, {}]
        event = {"seriesState": {"games": [{"teams": [{"id": "t", "players": players}]}]}}
        self.assertEqual(gs.team_positions(event), {"t": [(0, -2.5)]})
        self.assertEqual(gs.team_positions({"seriesState": None}), {})

    def test_operator_kill_invalid_positions_keep_the_kill(self):
        actor = {"id": "p", "stateDelta": {"game": {"weaponKills": {"operator": 1}}}}
        event = {"actor": actor}
        for position in (None, [], [1], {"x": None, "y": 2}, {"x": "3", "y": 2},
                         {"x": True, "y": 2}, {"x": math.nan, "y": 2},
                         {"x": math.inf, "y": 2}, {"x": 10**400, "y": 2}):
            with self.subTest(position=position):
                actor["state"] = {"game": {"position": position}}
                result = gs.kill_by_operator(event, set())
                self.assertEqual(result[0], "p")
                self.assertIsNone(result[1])
        actor["state"] = {"game": {"position": {"x": 1, "y": "bad"}}}
        self.assertEqual(gs.kill_by_operator(event, set()), ("p", 1, None))
        actor["state"] = {"game": {"position": {"x": 0, "y": -2.5}}}
        self.assertEqual(gs.kill_by_operator(event, set()), ("p", 0, -2.5))
        self.assertIsNone(gs.kill_by_operator({}, set()))

    def test_round_number_rejects_non_decimal_digit(self):
        self.assertIsNone(gs.round_number({"target": {"id": "round-²"}}))
        self.assertEqual(gs.round_number({"target": {"id": "round-12"}}), 12)
        self.assertEqual(gs.round_number({"target": {"id": "round-١٢"}}), 12)
        self.assertIsNone(gs.round_number({"target": None}))

    def test_round_number_rejects_excessively_long_number(self):
        limit = sys.get_int_max_str_digits()
        digits = "1" * (limit + 1 if limit else 5000)
        expected = None if limit else int(digits)
        self.assertEqual(gs.round_number({"target": {"id": "round-" + digits}}), expected)


if __name__ == "__main__":
    unittest.main()
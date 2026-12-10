"""Run: python -m unittest discover -s pipeline/tests -v   (from the repo root)
Uses only the invented fixture in tests/fixtures/ - no GRID data is touched."""
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import mock_open, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scout_brief import grid_schema as gs  # noqa: E402
from scout_brief.aggregate import (_focus, _hotspots, aggregate, circular_mean, evidence,  # noqa: E402
                                   predictability, write_output)
from scout_brief.cli import cmd_list_abilities  # noqa: E402
from scout_brief.grid_adapter import inspect_series, parse_series  # noqa: E402
from scout_brief.meta import GameInfo, PlayerInfo  # noqa: E402
from scout_brief.models import Bounds, Cast, GameMeta, OperatorRound, ParsedData, RoundKey, RoundRecord  # noqa: E402

FX = json.loads((Path(__file__).parent / "fixtures" / "synthetic_series.json").read_text(encoding="utf-8"))


def games():
    out = []
    for g in FX["games"]:
        gi = GameInfo(g["series_id"], g["game_id"], g["map_name"], team_start_side=g["team_start_side"])
        for p in g["players"]:
            gi.players[p["player_id"]] = PlayerInfo(p["player_id"], p["name"], p["team_id"], p["team_name"], p["agent"], "")
        out.append(gi)
    return out


def cell(casts, rounds, vx=0.0, vy=0.0, nv=0):
    return [casts, set(rounds), vx, vy, nv]


class AdapterTest(unittest.TestCase):
    def setUp(self):
        self.parsed = parse_series("s-fake", FX["envelopes"], FX["supplement"], games())

    def test_rounds_and_sides(self):
        self.assertEqual(len(self.parsed.rounds), 4)
        sides = {(r.key.round_no, r.team_id): r.side for r in self.parsed.rounds}
        self.assertEqual(sides[(1, "t-red")], "attack")
        self.assertEqual(sides[(1, "t-blue")], "defense")

    def test_buy_phase_cast_is_dropped(self):
        self.assertEqual(len(self.parsed.casts), 2)
        self.assertAlmostEqual(self.parsed.casts[0].t_s, 5.0, places=1)

    def test_cast_keeps_view_direction(self):
        self.assertEqual((self.parsed.casts[0].view_x, self.parsed.casts[0].view_y), (0.0, 1.0))

    def test_operator_round_and_engagement(self):
        ops = {o.key.round_no: o for o in self.parsed.operator_rounds}
        self.assertEqual(set(ops), {1, 2})
        self.assertAlmostEqual(ops[1].engage_t_s, 12.0, places=1)
        self.assertIsNone(ops[2].engage_t_s)

    def test_bounds_found(self):
        self.assertIsNotNone(self.parsed.games[0].bounds)


class InspectTest(unittest.TestCase):
    def test_every_assumption_is_reported_and_passes_on_the_fixture(self):
        res = inspect_series("s-fake", FX["envelopes"], FX["supplement"], games())
        self.assertEqual([r[0] for r in res], [f"A{i}" for i in range(1, 10)])
        # A8 reads games' start sides, which the fixture provides as attack/defense
        failed = [r for r in res if not r[1]]
        self.assertEqual(failed, [], failed)

    def test_a_broken_assumption_is_flagged(self):
        broken = json.loads(json.dumps(FX["envelopes"]))
        for env in broken:  # pretend operators are not in the inventory under any name
            for ev in env["events"]:
                for g in (ev.get("seriesState") or {}).get("games", []):
                    for t in g["teams"]:
                        for p in t.get("players", []):
                            p["inventory"] = ["nothing"]
        res = {r[0]: r for r in inspect_series("s-fake", broken, FX["supplement"], games())}
        self.assertFalse(res["A6"][1])
        self.assertIn("operator_holders", res["A6"][3])


class SchemaTest(unittest.TestCase):
    def test_side_words(self):
        self.assertEqual(gs.normalise_side("Attacker"), "attack")
        self.assertEqual(gs.normalise_side("DEFENDING"), "defense")
        self.assertIsNone(gs.normalise_side("blue"))

    def test_swap_rule(self):
        self.assertEqual(gs.side_for_round("attack", 1), "attack")
        self.assertEqual(gs.side_for_round("attack", 13), "defense")
        self.assertEqual(gs.side_for_round("attack", 25), "attack")
        self.assertEqual(gs.side_for_round("attack", 26), "defense")

    def test_cast_window(self):
        w = [(1, 100.0, 180.0), (2, 200.0, None)]
        self.assertEqual(gs.cast_round(w, 150.0), 1)
        self.assertIsNone(gs.cast_round(w, 190.0))
        self.assertEqual(gs.cast_round(w, 999.0), 2)


class HotspotTest(unittest.TestCase):
    def test_neighbourhood_unions_rounds_instead_of_summing(self):
        r1, r2, r3 = RoundKey("s", "g", 1), RoundKey("s", "g", 2), RoundKey("s", "g", 3)
        cells = {(5, 5): cell(2, {r1, r2}), (6, 5): cell(1, {r2}), (6, 6): cell(1, {r3}), (14, 14): cell(1, {r1})}
        spots = _hotspots(cells, None, 0)
        self.assertEqual(spots[0]["rounds"], 3)
        self.assertEqual(spots[0]["casts"], 4)
        self.assertEqual(len(spots), 1)

    def test_hotspot_carries_aim_and_evidence(self):
        ks = [RoundKey("s", "g", i) for i in range(1, 6)]
        cells = {(3, 3): cell(5, set(ks), 5.0, 0.0, 5)}  # five casts all facing +x
        spot = _hotspots(cells, None, 0)[0]
        self.assertAlmostEqual(spot["aim"]["deg"], 0.0)
        self.assertAlmostEqual(spot["aim"]["consistency"], 1.0)
        self.assertEqual(spot["evidence"]["total"], 5)
        self.assertEqual(len(spot["evidence"]["rounds"]), 5)

    def test_equal_hotspots_use_cell_coordinates_as_tiebreak(self):
        keys = {RoundKey("s", "g", i) for i in (1, 2)}
        cells = {(12, 12): cell(2, keys), (2, 2): cell(2, keys)}
        spots = _hotspots(cells, None, 0)
        self.assertEqual([(s["ix"], s["iy"], s["rounds"]) for s in spots],
                         [(2, 2, 2), (12, 12, 2)])
        self.assertEqual(spots, _hotspots(dict(reversed(list(cells.items()))), None, 0))

    def test_hotspot_round_count_takes_priority_over_coordinates(self):
        keys = [RoundKey("s", "g", i) for i in (1, 2, 3)]
        cells = {(2, 2): cell(2, keys[:2]), (12, 12): cell(3, keys)}
        self.assertEqual([(s["ix"], s["rounds"]) for s in _hotspots(cells, None, 0)],
                         [(12, 3), (2, 2)])


class AimTest(unittest.TestCase):
    def test_opposite_directions_cancel(self):
        m = circular_mean(0.0, 0.0, 2)
        self.assertAlmostEqual(m["consistency"], 0.0)

    def test_north_is_90_degrees(self):
        self.assertAlmostEqual(circular_mean(0, 3, 3)["deg"], 90.0)

    def test_empty(self):
        self.assertIsNone(circular_mean(0, 0, 0))


class EvidenceTest(unittest.TestCase):
    def test_cap_and_total(self):
        keys = {RoundKey("s", "g", i) for i in range(1, 101)}
        ev = evidence(keys, cap=12)
        self.assertEqual(ev["total"], 100)
        self.assertEqual(len(ev["rounds"]), 12)
        self.assertEqual(ev["rounds"], evidence(keys, cap=12)["rounds"])  # deterministic

    def test_small_sets_are_complete(self):
        ev = evidence({RoundKey("s", "g", 2), RoundKey("s", "g", 1)})
        self.assertEqual(ev["rounds"], [["s", "g", 1], ["s", "g", 2]])


class PredictabilityTest(unittest.TestCase):
    OP = {"rounds_with_operator": 0, "players": []}

    def test_focus_bounds(self):
        self.assertAlmostEqual(_focus([40]), 1.0)  # everything in one cell
        self.assertGreater(_focus([38, 1, 1]), _focus([14, 13, 13]))
        self.assertLess(_focus([1] * 30), 0.01)

    def test_small_samples_do_not_look_focused(self):
        # 3 casts in 3 different cells: entropy equals the maximum possible for n=3
        self.assertAlmostEqual(_focus([1, 1, 1]), 0.0, places=6)

    def test_gate_on_rounds(self):
        r = predictability(12, {(1, 1): cell(40, {("s", "g", 1)})}, [{"rounds": 9}], self.OP)
        self.assertFalse(r["eligible"])
        self.assertIn("12 rounds", r["reason"])

    def test_gate_on_casts(self):
        r = predictability(40, {(1, 1): cell(10, set())}, [{"rounds": 9}], self.OP)
        self.assertFalse(r["eligible"])
        self.assertIn("10 placeable casts", r["reason"])

    def test_score_without_operator_uses_two_components(self):
        cells = {(1, 1): cell(50, set()), (9, 9): cell(10, set())}
        r = predictability(60, cells, [{"rounds": 30}], self.OP)
        self.assertTrue(r["eligible"])
        self.assertEqual([c["key"] for c in r["components"]], ["util_spot", "util_focus"])
        self.assertAlmostEqual(r["components"][0]["value"], 0.5)
        self.assertTrue(0 < r["score"] < 100)

    def test_operator_components_need_enough_fights(self):
        op = {"rounds_with_operator": 12, "players": [{"name": "X", "rounds": 12, "engagements": 10,
              "times": {"0-20s": 8, "20-40s": 1, "40s+": 1}, "cells": [[4, 4, 6], [5, 4, 2], [12, 12, 2]]}]}
        r = predictability(60, {(1, 1): cell(50, set())}, [{"rounds": 30}], op)
        keys = [c["key"] for c in r["components"]]
        self.assertEqual(keys, ["util_spot", "util_focus", "op_player", "op_timing", "op_spot"])
        timing = [c for c in r["components"] if c["key"] == "op_timing"][0]
        self.assertAlmostEqual(timing["value"], (0.8 - 1 / 3) / (2 / 3), places=3)
        spot = [c for c in r["components"] if c["key"] == "op_spot"][0]
        self.assertAlmostEqual(spot["value"], 0.8)


class AggregateTest(unittest.TestCase):
    def test_rate_numbers(self):
        parsed = parse_series("s-fake", FX["envelopes"], FX["supplement"], games())
        agg = aggregate(parsed, {"synthetic-trap": "placeable"})
        red = agg["teams"]["t-red"]["maps"]["Synthetic Map"]["attack"]
        self.assertEqual(red["rounds"], 2)
        trap = red["utility"]["synthetic-trap"]
        self.assertEqual(trap["category"], "placeable")
        self.assertEqual(trap["rounds"], 2)
        self.assertEqual(sum(c[2] for c in trap["cells"]), 2)
        self.assertFalse(red["predictability"]["eligible"])  # 2 rounds: gated
        blue = agg["teams"]["t-blue"]["maps"]["Synthetic Map"]["defense"]
        self.assertEqual(blue["operator"]["rounds_with_operator"], 2)
        self.assertEqual(blue["operator"]["players"][0]["times"]["0-20s"], 1)
        self.assertIn("Synthetic Map", agg["league"])
        hs = red["by_category"]["placeable"]["hotspots"][0]
        self.assertAlmostEqual(hs["aim"]["deg"], 90.0)  # fixture casts face +y
        self.assertEqual(hs["evidence"]["total"], 2)

    def test_hash_seed_does_not_change_written_json(self):
        script = """
import copy
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd() / 'pipeline' / 'tests'))
from test_pipeline import FX, games
from scout_brief.aggregate import aggregate, write_output
from scout_brief.grid_adapter import parse_series
from scout_brief.meta import PlayerInfo

fixture = copy.deepcopy(FX)
for env in fixture['envelopes']:
    for event in env['events']:
        if event['type'] == 'round-ended-freezetime':
            event['seriesState']['games'][0]['teams'][1]['players'].append(
                {'id': 'p-blue-2', 'inventory': ['operator']})
game_list = games()
game_list[0].players['p-blue-2'] = PlayerInfo('p-blue-2', 'FakeBlue2', 't-blue', 'Fake Blue', 'FakeAgentB', '')
parsed = parse_series('s-fake', fixture['envelopes'], fixture['supplement'], game_list)
write_output(aggregate(parsed, {'synthetic-trap': 'placeable'}), sys.argv[1],
             synthetic=True, home_names=[], generated_at='fixed', source_note='synthetic')
"""
        root = Path(__file__).resolve().parents[2]
        outputs = []
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            for seed in range(1, 17):
                out = Path(tmp) / str(seed)
                subprocess.run([sys.executable, "-c", script, str(out)], cwd=root,
                               env={**os.environ, "PYTHONHASHSEED": str(seed)}, check=True)
                outputs.append({str(path.relative_to(out)): path.read_bytes()
                                for path in out.rglob("*.json")})
        self.assertTrue(outputs[0])
        for output in outputs[1:]:
            self.assertEqual(outputs[0], output)
        blue = json.loads(outputs[0]["teams/t-blue.json"])
        players = blue["maps"]["Synthetic Map"]["defense"]["operator"]["players"]
        self.assertEqual([(p["player_id"], p["rounds"]) for p in players],
                         [("p-blue-1", 2), ("p-blue-2", 2)])

    def test_equal_scores_and_team_names_use_team_id_as_tiebreak(self):
        data = ParsedData(games=[GameMeta("s", "g", "m", Bounds(0, 100, 0, 100))])
        for tid, name in (("z", "SAME"), ("a", "Same"), ("0", "Alpha")):
            for i in range(1, 21):
                key = RoundKey("s", "g", i)
                data.rounds.append(RoundRecord(key, "m", tid, name, "attack"))
                for x in (10, 90 if tid == "0" else 10):
                    data.casts.append(Cast(key, "m", tid, "attack", "p", "P", "A", "ability", 1, x, 10))
        agg = aggregate(data, {"ability": "placeable"})
        for tid, rank in (("a", 1), ("z", 2)):
            pr = agg["teams"][tid]["maps"]["m"]["attack"]["predictability"]
            self.assertEqual((pr["score"], pr["rank"], pr["of"]), (100.0, rank, 3))
        pr = agg["teams"]["0"]["maps"]["m"]["attack"]["predictability"]
        self.assertLess(pr["score"], 100.0)
        self.assertEqual(pr["rank"], 3)
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[2]) as tmp:
            write_output(agg, tmp, synthetic=True, home_names=[], generated_at="fixed", source_note="synthetic")
            index = json.loads((Path(tmp) / "index.json").read_text(encoding="utf-8"))
        self.assertEqual([team["id"] for team in index["teams"]], ["0", "a", "z"])

    def test_operator_round_count_takes_priority_over_player_id(self):
        data = ParsedData()
        for pid, round_numbers in (("a", (1,)), ("z", (1, 2)), ("b", (1,))):
            for number in round_numbers:
                key = RoundKey("s", "g", number)
                data.operator_rounds.append(OperatorRound(key, "m", "t", "attack", pid, pid))
        players = aggregate(data, {})["teams"]["t"]["maps"]["m"]["attack"]["operator"]["players"]
        self.assertEqual([(p["player_id"], p["rounds"]) for p in players],
                         [("z", 2), ("a", 1), ("b", 1)])


class CliOrderingTest(unittest.TestCase):
    def test_equal_ability_counts_use_ability_id_as_tiebreak(self):
        from argparse import Namespace
        output = io.StringIO()
        with patch("scout_brief.cli._refuse_if_inside_repo"), \
             patch("builtins.open", mock_open(read_data="ability_supplement\ninvented\n")), \
             patch("scout_brief.cli.read_jsonl_zst", return_value=[{"ability": "z"}, {"ability": "a"},
                                                                  {"ability": "zz"}, {"ability": "zz"}]), \
             redirect_stdout(output):
            cmd_list_abilities(Namespace(data_dir="unused", limit=0))
        self.assertEqual(output.getvalue().splitlines(), ["       2  zz", "       1  a", "       1  z"])


class RealDataShapeTests(unittest.TestCase):
    """Behaviour confirmed against real GRID files (shapes only; no real data is stored here)."""

    def test_current_game_is_last_in_full_state(self):
        from scout_brief import grid_schema as gs
        ev = {"seriesState": {"games": [{"id": "g1"}, {"id": "g2"}]}}
        self.assertEqual(gs.current_game_id(ev), "g2")
        self.assertEqual(gs.current_game_id({"seriesState": {"games": [{"id": "g2"}]}}), "g2")
        self.assertIsNone(gs.current_game_id({}))

    def test_round_number_and_rollback_event(self):
        from scout_brief import grid_schema as gs
        self.assertEqual(gs.round_number({"target": {"id": "round-12"}}), 12)
        self.assertIsNone(gs.round_number({"target": {"id": "freezetime-1"}}))
        self.assertIsNone(gs.round_number({}))

    def test_rolled_back_round_is_dropped(self):
        import copy
        env = copy.deepcopy(FX["envelopes"])
        # find the second game-started-round and replay it after a rollback of that round
        starts = [(i, j) for i, e in enumerate(env) for j, ev in enumerate(e["events"]) if ev["type"] == "game-started-round"]
        i, j = starts[1]
        ev = env[i]["events"][j]
        rolled = copy.deepcopy(ev); rolled["type"] = "game-!started-round"; rolled["action"] = "!started"
        env.insert(i + 1, {**copy.deepcopy(env[i]), "events": [rolled]})
        env.insert(i + 2, copy.deepcopy(env[i]))  # the replayed start of the same round
        parsed = parse_series("s-fake", env, FX["supplement"], games())
        nos = sorted({r.key.round_no for r in parsed.rounds})
        base = parse_series("s-fake", FX["envelopes"], FX["supplement"], games())
        self.assertEqual(nos, sorted({r.key.round_no for r in base.rounds}))

    def test_round_without_a_winner_is_voided(self):
        import copy
        env = copy.deepcopy(FX["envelopes"])
        wins = [(i, j) for i, e in enumerate(env) for j, ev in enumerate(e["events"]) if ev["type"] == "team-won-round"]
        self.assertGreaterEqual(len(wins), 2)
        base = parse_series("s-fake", FX["envelopes"], FX["supplement"], games())
        i, j = wins[-1]
        del env[i]["events"][j]  # last round now ends without a winner
        parsed = parse_series("s-fake", env, FX["supplement"], games())
        before = {r.key.round_no for r in base.rounds}
        after = {r.key.round_no for r in parsed.rounds}
        self.assertEqual(before - after, {max(before)})

    def test_orientation_turns_attackers_to_the_bottom(self):
        from scout_brief.aggregate import orientation
        from scout_brief.models import SpawnSample
        def mk(a, d, n=12):
            return [SpawnSample("m", "attack", *a) for _ in range(n)] + [SpawnSample("m", "defense", *d) for _ in range(n)]
        self.assertEqual(orientation(mk((0.5, 0.2), (0.5, 0.7)))["m"]["rot"], 0)   # already attackers low
        self.assertEqual(orientation(mk((0.2, 0.5), (0.7, 0.5)))["m"]["rot"], 1)   # attackers left -> quarter turn
        self.assertEqual(orientation(mk((0.5, 0.7), (0.5, 0.2)))["m"]["rot"], 2)   # attackers high -> half turn
        self.assertEqual(orientation(mk((0.7, 0.5), (0.2, 0.5)))["m"]["rot"], 3)
        self.assertEqual(orientation(mk((0.5, 0.5), (0.52, 0.5)))["m"]["rot"], 0)  # unclear -> no turn
        self.assertNotIn("m", orientation(mk((0.2, 0.5), (0.7, 0.5), n=3)))        # too few samples

    def test_bounds_come_from_the_current_game_not_the_first(self):
        from scout_brief import grid_schema as gs
        ev = {"seriesState": {"games": [{"id": "g1", "map": {"bounds": {"min": {"x": 0, "y": 0}, "max": {"x": 10, "y": 10}}}},
                                        {"id": "g2", "map": {"bounds": {"min": {"x": 5, "y": 5}, "max": {"x": 50, "y": 60}}}}]}}
        b = gs.game_bounds(gs.current_game(ev))
        self.assertEqual((b.min_x, b.max_x, b.min_y, b.max_y), (5, 50, 5, 60))

    def test_start_side_from_final_side(self):
        from scout_brief import grid_schema as gs
        # 21 rounds: second half, so the final side is the opposite of the start side
        self.assertEqual(gs.start_side_from_final("defense", 21), "attack")
        self.assertEqual(gs.start_side_from_final("attack", 21), "defense")
        # 11 rounds: first half only
        self.assertEqual(gs.start_side_from_final("attack", 11), "attack")
        # overtime rounds alternate
        for start in ("attack", "defense"):
            for n in (25, 26, 27, 30):
                self.assertEqual(gs.start_side_from_final(gs.side_for_round(start, n), n), start)

    def test_operator_kill_reads_weapon_from_state_delta(self):
        from scout_brief import grid_schema as gs
        ev = {"actor": {"id": "p1", "stateDelta": {"game": {"weaponKills": {"operator": 1}}},
                        "state": {"game": {"position": {"x": 5, "y": 6}}}}}
        self.assertEqual(gs.kill_by_operator(ev, set()), ("p1", 5, 6))
        ev["actor"]["stateDelta"]["game"]["weaponKills"] = {"vandal": 1}
        self.assertIsNone(gs.kill_by_operator(ev, set()))



if __name__ == "__main__":
    unittest.main()
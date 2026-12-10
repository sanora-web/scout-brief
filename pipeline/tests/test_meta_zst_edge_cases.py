"""Exercise metadata and stream edge cases using invented in-memory inputs."""
import csv
import io
import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scout_brief.meta import load_games  # noqa: E402
from scout_brief.zst import _open_text, read_jsonl_zst  # noqa: E402


def load_memory(games: str, rosters: str):
    streams = {"games.csv": games, "rosters.csv": rosters}

    def fake_open(path, **kwargs):
        return io.StringIO(streams[Path(path).name])

    with patch("builtins.open", side_effect=fake_open):
        return load_games("unused")


class MetadataEdgeTest(unittest.TestCase):
    def test_truncated_session_valid_defaults_like_missing_column(self):
        games = "series_id,game_id,map,session_valid\ns,g,lotus\n"
        self.assertEqual(load_memory(games, "")["s"][0].game_id, "g")

    def test_missing_patch_cell_is_an_empty_string(self):
        games = "series_id,game_id,map,patch\ns,g,lotus\n"
        self.assertEqual(load_memory(games, "")["s"][0].patch, "")

    def test_missing_optional_roster_text_is_empty(self):
        games = "series_id,game_id,map\ns,g,lotus\n"
        rosters = "series_id,game_id,player_id,team_id,player_name,team_name,character_name,side\ns,g,p,t\n"
        game = load_memory(games, rosters)["s"][0]
        player = game.players["p"]
        self.assertEqual((player.name, player.team_name, player.agent, player.side), ("", "", "", ""))

    def test_missing_required_game_fields_are_rejected(self):
        for row in ("s,,lotus", ",g,lotus", "s,g,", "s,g"):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, "game"):
                load_memory("series_id,game_id,map\n" + row + "\n", "")

    def test_missing_required_roster_fields_are_rejected(self):
        games = "series_id,game_id,map\ns,g,lotus\n"
        for row in ("s,g,,t", "s,g,p,", "s,g,p", ",g,p,t", "s,,p,t"):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, "roster"):
                load_memory(games, "series_id,game_id,player_id,team_id\n" + row + "\n")

    def test_unterminated_quoted_fields_raise(self):
        games = "series_id,game_id,map\ns,g,lotus\n"
        for game_text, roster_text in (
            ('series_id,game_id,map\ns,g,"lotus\n', ""),
            (games, 'series_id,game_id,player_id,team_id\ns,g,p,"t\n'),
        ):
            with self.subTest(game_text=game_text), self.assertRaises(csv.Error):
                load_memory(game_text, roster_text)

    def test_extra_columns_are_rejected(self):
        games = "series_id,game_id,map\ns,g,lotus\n"
        for game_text, roster_text in (
            ("series_id,game_id,map\ns,g,lotus,extra\n", ""),
            (games, "series_id,game_id,player_id,team_id\ns,g,p,t,extra\n"),
        ):
            with self.subTest(game_text=game_text), self.assertRaisesRegex(ValueError, "extra"):
                load_memory(game_text, roster_text)

    def test_unknown_or_invalid_scores_never_guess_start_side(self):
        header = "series_id,game_id,map,team1_id,team1_side,team1_score,team2_score\n"
        for scores in ("13,", "13", "bad,1", "-1,13", "0,0"):
            with self.subTest(scores=scores):
                game = load_memory(header + "s,g,lotus,t,defender," + scores + "\n", "")["s"][0]
                self.assertEqual(game.total_rounds, 0)
                self.assertEqual(game.team_start_side, {})

    def test_valid_scores_derive_start_side_and_filter_sessions(self):
        games = ("series_id,game_id,map,team1_id,team1_side,team1_score,team2_score,session,session_valid\n"
                 "s,g,lotus,t,defender,13,1,1,True\n"
                 "s,g2,lotus,t,attacker,13,1,2,True\n"
                 "s,g3,lotus,t,attacker,13,1,1,False\n")
        game, = load_memory(games, "")["s"]
        self.assertEqual(game.total_rounds, 14)
        self.assertEqual(game.team_start_side, {"t": "attack"})

    def test_valid_quoted_fields_and_roster(self):
        games = 'series_id,game_id,map,team1_id,team1_side,team1_score,team2_score\ns,g,lotus,t,defender,0,13\n'
        rosters = ('series_id,game_id,player_id,team_id,player_name,team_name,character_name,side\n'
                   's,g,p,t,"Name, Player",Team,Agent,DEFENDER\n')
        game = load_memory(games, rosters)["s"][0]
        self.assertEqual(game.team_start_side, {"t": "attack"})
        player = game.players["p"]
        self.assertEqual((player.name, player.team_name, player.agent, player.side),
                         ("Name, Player", "Team", "Agent", "defender"))

    def test_title_and_roster_session_filtering_and_unmatched_games(self):
        games = ("title,session,series_id,game_id,map\n"
                 "val,1,s,g,lotus\nother,1,s,other,lotus\nval,2,s,later,lotus\n")
        rosters = ("title,session,series_id,game_id,player_id,team_id\n"
                   "val,1,s,g,p,t\nother,1,s,g,wrong_title,t\n"
                   "val,2,s,g,wrong_session,t\nval,1,s,missing,orphan,t\n")
        game, = load_memory(games, rosters)["s"]
        self.assertEqual(game.game_id, "g")
        self.assertEqual(set(game.players), {"p"})
        self.assertEqual(game.players["p"].agent, "")


class StreamEdgeTest(unittest.TestCase):
    def test_empty_and_valid_streams_close(self):
        for text, expected in (("", []), (" \n\t\n", []), (' {"x": 1}\n\n{"x": 2}', [{"x": 1}, {"x": 2}])):
            with self.subTest(text=text):
                stream = io.StringIO(text)
                with patch("scout_brief.zst._open_text", return_value=stream):
                    self.assertEqual(list(read_jsonl_zst("unused")), expected)
                self.assertTrue(stream.closed)

    def test_truncated_json_propagates_error_and_closes(self):
        stream = io.StringIO('{"x": 1}\n{"x":')
        with patch("scout_brief.zst._open_text", return_value=stream):
            with self.assertRaises(json.JSONDecodeError):
                list(read_jsonl_zst("unused"))
        self.assertTrue(stream.closed)

    def test_stream_read_error_propagates_and_closes(self):
        class BrokenStream(io.StringIO):
            def __next__(self):
                raise OSError("truncated stream")

        stream = BrokenStream()
        with patch("scout_brief.zst._open_text", return_value=stream):
            with self.assertRaisesRegex(OSError, "truncated stream"):
                list(read_jsonl_zst("unused"))
        self.assertTrue(stream.closed)

    def test_closing_generator_closes_partially_read_stream(self):
        stream = io.StringIO('{}\n{}\n')
        with patch("scout_brief.zst._open_text", return_value=stream):
            records = read_jsonl_zst("unused")
            self.assertEqual(next(records), {})
            records.close()
        self.assertTrue(stream.closed)

    def test_non_object_record_is_rejected_with_line_number(self):
        for value in ("null", "[]", "1", '"text"', "true"):
            with self.subTest(value=value):
                stream = io.StringIO("\n{}\n" + value + "\n")
                with patch("scout_brief.zst._open_text", return_value=stream):
                    with self.assertRaisesRegex(ValueError, r"line 3.*object"):
                        list(read_jsonl_zst("unused"))
                self.assertTrue(stream.closed)

    def test_backend_open_import_error_is_not_treated_as_missing_backend(self):
        compression = types.ModuleType("compression")
        compression.zstd = types.SimpleNamespace(open=Mock(side_effect=ImportError("backend failure")))
        fallback = types.ModuleType("zstandard")
        fallback.open = Mock()
        with patch.dict(sys.modules, {"compression": compression, "zstandard": fallback}):
            with self.assertRaisesRegex(ImportError, "backend failure"):
                _open_text(Path("unused"))
        fallback.open.assert_not_called()

    def test_backend_selection(self):
        compression = types.ModuleType("compression")
        compression.zstd = types.SimpleNamespace(open=Mock(return_value="standard"))
        fallback = types.ModuleType("zstandard")
        fallback.open = Mock(return_value="fallback")
        path = Path("unused")
        with patch.dict(sys.modules, {"compression": compression, "zstandard": fallback}):
            self.assertEqual(_open_text(path), "standard")
        compression.zstd.open.assert_called_once_with(path, "rt", encoding="utf-8")
        fallback.open.assert_not_called()
        with patch.dict(sys.modules, {"compression": None, "zstandard": fallback}):
            self.assertEqual(_open_text(path), "fallback")
        fallback.open.assert_called_once_with(path, "rt", encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
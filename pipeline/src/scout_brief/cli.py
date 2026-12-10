"""scout-brief build --data-dir ../stl-hackathon-2026-grid-starter --out ../web/public/data

Reads from a LOCAL clone of the GRID starter repo (never from inside this repo) and
writes aggregate JSON only. Nothing here uploads or copies raw data anywhere.
"""
from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

from .aggregate import aggregate, load_categories, write_output
from .grid_adapter import inspect_series, parse_series
from .meta import load_games
from .models import ParsedData
from .zst import read_jsonl_zst

ROOT = Path(__file__).resolve().parents[3]  # scout-brief/


def _refuse_if_inside_repo(data_dir: Path) -> None:
    try:
        data_dir.resolve().relative_to(ROOT)
    except ValueError:
        return
    sys.exit("Refusing: the GRID data must live OUTSIDE this repository (licence: no redistribution). "
             "Clone it next to the project and pass --data-dir.")


def cmd_build(a: argparse.Namespace) -> None:
    data_dir = Path(a.data_dir)
    _refuse_if_inside_repo(data_dir)
    games = load_games(data_dir / "meta")
    wanted = set(a.team or [])
    data = ParsedData()
    round_mismatch: list[tuple] = []
    n = 0
    with open(data_dir / "val" / "series.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        sid = r["series_id"]
        if sid not in games or not r.get("ability_supplement"):
            continue
        if wanted and not any(w.lower() in r["teams"].lower() for w in wanted):
            continue
        if a.event and not any(w.lower() in r["event"].lower() for w in a.event):
            continue
        if a.limit and n >= a.limit:
            break
        feed = read_jsonl_zst(data_dir / r["file"])
        supp = read_jsonl_zst(data_dir / r["ability_supplement"])
        parsed = parse_series(sid, feed, supp, games[sid])
        for gm in parsed.games:  # sanity: rounds seen in the feed vs rounds implied by the final score
            gi = next(g for g in games[sid] if g.game_id == gm.game_id)
            seen = len({r.key.round_no for r in parsed.rounds if r.key.game_id == gm.game_id})
            if gi.total_rounds and seen != gi.total_rounds:
                round_mismatch.append((sid, gm.game_id[:8], seen, gi.total_rounds))
        parsed.series_labels[sid] = " · ".join(x for x in (r.get("event"), r.get("stage"), r.get("teams"),
                                                           (r.get("scheduled_start") or "")[:10]) if x)
        data.extend(parsed)
        n += 1
        print(f"[{n}] series {sid}: {r['teams']}", file=sys.stderr)
    if round_mismatch:
        print(f"WARNING: {len(round_mismatch)} games where feed rounds != score sum (series, game, feed, score): "
              f"{round_mismatch[:8]}", file=sys.stderr)
    cats = load_categories(ROOT / "config" / "ability_categories.json")
    agg = aggregate(data, cats, min_casts=a.min_casts)
    write_output(agg, a.out, synthetic=False, home_names=["Cloud9"],
                 generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 source_note=f"Aggregates from {n} series of the GRID hackathon starter data. "
                             "Match data provided by GRID; VALORANT is a trademark of Riot Games.")
    print(f"wrote aggregates for {n} series to {a.out}", file=sys.stderr)


def cmd_inspect(a: argparse.Namespace) -> None:
    """Check the parser's guesses (A1..A9, see grid_schema.py) against ONE real series."""
    data_dir = Path(a.data_dir)
    _refuse_if_inside_repo(data_dir)
    games = load_games(data_dir / "meta")
    with open(data_dir / "val" / "series.csv", newline="", encoding="utf-8") as f:
        row = next((r for r in csv.DictReader(f) if r["series_id"] == a.series), None)
    if row is None or a.series not in games or not row.get("ability_supplement"):
        sys.exit(f"series {a.series} not found, not valid, or has no ability supplement")
    results = inspect_series(a.series, read_jsonl_zst(data_dir / row["file"]),
                             read_jsonl_zst(data_dir / row["ability_supplement"]), games[a.series])
    bad = 0
    for aid, ok, detail, fix_in in results:
        print(f"{'PASS' if ok else 'FAIL'}  {aid}  {detail}" + ("" if ok else f"   -> fix in grid_schema.{fix_in}"))
        bad += 0 if ok else 1
    sys.exit(1 if bad else 0)


def cmd_list_abilities(a: argparse.Namespace) -> None:
    """Print ability ids seen in a few supplement files so config/ability_categories.json can be filled in."""
    data_dir = Path(a.data_dir)
    _refuse_if_inside_repo(data_dir)
    seen: dict[str, int] = {}
    with open(data_dir / "val" / "series.csv", newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r.get("ability_supplement")]
    rows = rows[: a.limit] if a.limit else rows
    for r in rows:
        for c in read_jsonl_zst(data_dir / r["ability_supplement"]):
            if c.get("ability"):
                seen[c["ability"]] = seen.get(c["ability"], 0) + 1
    for k, v in sorted(seen.items(), key=lambda kv: (-kv[1], kv[0])):
        print(f"{v:8d}  {k}")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="scout-brief")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="parse series and write aggregate JSON")
    b.add_argument("--data-dir", required=True)
    b.add_argument("--out", default=str(ROOT / "web" / "public" / "data"))
    b.add_argument("--team", action="append", help="only series whose title contains this text (repeatable)")
    b.add_argument("--event", action="append", help="only series whose event name contains this text (repeatable)")
    b.add_argument("--limit", type=int, default=0, help="stop after N series (0 = all)")
    b.add_argument("--min-casts", type=int, default=1)
    b.set_defaults(fn=cmd_build)
    i = sub.add_parser("inspect", help="test the parser's assumptions against one real series")
    i.add_argument("--data-dir", required=True)
    i.add_argument("--series", required=True)
    i.set_defaults(fn=cmd_inspect)
    l = sub.add_parser("list-abilities", help="list ability ids found in the supplements")
    l.add_argument("--data-dir", required=True)
    l.add_argument("--limit", type=int, default=0, help="0 = every supplement file")
    l.set_defaults(fn=cmd_list_abilities)
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()

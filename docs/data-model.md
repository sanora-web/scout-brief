# Data model and notes on the GRID feed

First written from the GRID starter repo's README, `val-ability-supplements/README.md` and `LICENSE.md` only, before any data file had been opened (the licence covers registered participants). **Historically checked against real series on 2026-12-10** (5 Hz: 2972877, 2972931; 1 Hz: 2748746; then all 106 VCT Americas 2025 series through `build`). Those historical observations were not rechecked for this code audit.

## Where the feed-shape knowledge lives

Feed-state paths are concentrated in `pipeline/src/scout_brief/grid_schema.py`; `grid_adapter.py` also reads envelope/event fields and supplement fields directly. `inspect` runs the registered checks A1–A9 against one series; A10 and A11 describe additional behavior, not registered inspect checks:

```bash
scout-brief inspect --data-dir ../stl-hackathon-2026-grid-starter --series 2972877
# PASS  A1  2 game ids found: [...]
# ...
```

`inspect` prints FAIL plus a suggested function when a check fails; these probes do not prove every path is correct (A4 can pass without a comparison). `build` also warns when the rounds it finds in a game differ from the final score.

| # | Verified behaviour (real data) | Function in `grid_schema.py` | Symptom if it breaks |
|---|---|---|---|
| A1 | A full `seriesState` lists every game of the series so far, oldest first; a partial one lists only the game the event touched. The current game is the **last** entry of `seriesState.games`. | `current_game`, `current_game_id` | rounds of game 2 land in game 1 |
| A2 | `game.map` is `{id, name, bounds:{min:{x,y}, max:{x,y}}}`; `name` is lower case (`lotus`). Units are cm. Bounds must be read from the **current** game, not `games[0]` (an early bug put game 2+ casts on game 1's bounds). | `game_bounds` | casts have no cell or land in the wrong cell |
| A3 | The full state attached to `game-started-round` has `teams[].side` = `attacker` / `defender`. The adapter uses A4 only if no sides are found, not to fill partial results. | `sides_at_round_start` | missing or incorrect sides |
| A4 | Fallback only: sides swap after round 12, then every overtime round. The start side is derived from the `games.csv` end side and score sum; roster sides are not used for this fallback. | `side_for_round`, `start_side_from_final` | wrong side when A3 has no sides |
| A5 | Players are at `games[-1].teams[].players[]` with `id`, `inventory.items[].id`, `position {x,y}`. | `players_in_state`, `team_positions` | no Operator rounds, no spawns |
| A6 | A holder is identified by a case-insensitive `operator` substring anywhere in the player's inventory values. | `operator_holders`, `OPERATOR_TOKEN` | no Operator rounds |
| A7 | On `player-killed-player`, the weapon is a key of `actor.stateDelta.game.weaponKills` (`{"operator": 1}`), falling back to `round.weaponKills`; the killer's position is `actor.state.game.position`. | `kill_by_operator` | Operator rounds but no tracked kill spot/time |
| A8 | `games.csv`/`rosters.csv` side values are `attacker` / `defender`. | `normalise_side`, `meta.py` | no start side |
| A9 | A cast belongs to the round whose live window (end of freeze time to round end, inclusive) contains its timestamp. A missing end is bounded just before the next round starts, if one is seen, otherwise it remains open. Casts during freeze time or before round 1 are left out on purpose. | `cast_round` | most live casts dropped |
| A11 | Round numbers come from the event target id `round-N`, with a sequential fallback. `game-!started-round` removes the latest matching attempt; rounds without a retained `team-won-round` are not counted (historical examples: series 2819676 round 13, 2819687 round 12). | `round_number`, adapter | extra rounds in a game |

### A10: map orientation (resolved by measurement, still a presentation choice)

World x/y do not point the same way on every map: attacker and defender spawn centroids sit on different axes on different maps. The pipeline averages team positions at freeze-time end per side and map (`orientation` in `index.json`: normalized `attack` and `defense` points, `rot`, `samples`, and `separation`). An entry needs at least 10 samples on each side; `samples` is the smaller side's count. Separation below 0.12 leaves `rot` at 0 and hides the spawn markers. Otherwise the web app applies the quarter-turn and draws `ATK` / `DEF` markers, putting attackers toward the bottom. The in-game minimap may be rotated differently.

Aim frame check: for placeable-utility spots with a consistent aim (consistency >= 0.6), 487 of 549 (89%) point toward the opposing side's spawn, which supports `view` sharing the x/y frame of `position`. This is a plausibility check, not a proof.

## What the docs promise

- A series feed is JSON Lines, one envelope per line: `{id, occurredAt, seriesId, sequenceNumber, events: [...]}`.
- `event.type` is `{actor}-{action}-{target}`. Round events: `game-started-round`, `round-started-freezetime`, `round-ended-freezetime`, `team-won-round`, `game-ended-round`. Ability use: `player-used-ability` (the ability id is `target.id`). Kills: `player-killed-player`.
- `seriesState` is complete only when `includesFullState` is true. A `!` in an action reverses an earlier event (74 `player-!used-ability` in one checked series; we do not undo casts, because the supplement is what we read for positions).
- The ability supplement is one line per cast: `grid_event_id`, `game_id`, `player_id`, `ability`, `slot`, `occurred_at`, `quality`, `interpolated.{position, view, velocity}`. Positions are in cm; view is an aim vector. For `ok`, `missing_after` and `missing_before` the adapter uses `interpolated`; for `gap_exceeded` it uses the closest valid-offset frame; unusable positions are dropped. Landing spots are not provided.
- `meta/games.csv` and `meta/rosters.csv`: map, teams, players, agents per game, with `session` / `session_valid`.

## Output (what the web app reads)

```
index.json          {synthetic, generated_at, source_note, grid_n, maps, orientation, time_buckets,
                     gates, teams: [{id, name, rounds, matches, is_home}]}
league.json         {map: {side: SideBlock}}   all teams together
teams/<id>.json     {name, series: {id: label}, maps: {map: {side: SideBlock}}}
```

`orientation` can be absent in older synthetic samples. `SideBlock` = `{rounds, matches, games, utility, by_category, operator, predictability?}`. Side keys are `attack` and `defense`; `predictability` is present only for team blocks. `utility` is keyed by ability id and holds `{agent, category, casts, rounds, cells}`. `by_category` is keyed by category and holds `{agent, casts, rounds, cells, hotspots}`; category `agent` is an empty string. Cells are `[ix, iy, casts, rounds_with_cast]` on a `grid_n` × `grid_n` grid (currently 16 × 16). Cell output is filtered by `--min-casts` (default 1), but totals and hotspots use all eligible casts. Types in `web/src/types.ts`.

The manually assigned categories in `config/ability_categories.json` are `placeable`, `recon`, `smoke`, `stall`, `flash`, and `other`; unlisted ability ids become `other`. `by_category.all` combines all abilities using unions of round keys. The explorer offers `all` and the first five categories; headline utility cards use the first five, not `all` or `other`.

`operator` contains `rounds_with_operator` and `players`. Each player has `player_id`, `name`, `rounds`, `engagements`, `times`, `cells` (`[ix, iy, count]`), and `evidence` (`rounds` and `by_time`). A tracked "first fight" is actually the player's earliest recorded Operator **kill** after freeze time, not the first shot, damage, death, or necessarily the first engagement. Holders are found at freeze-time end or by a later Operator kill. The timing buckets are `0-20s` [0, 20), `20-40s` [20, 40), and `40s+` [40, 10000), seconds after freeze time; an engagement outside these ranges is still counted in `engagements`. Missing kill positions also count in `engagements` but not cells.

For a map/side block, `rounds`, `matches`, and `games` count distinct round keys, series ids, and game ids. Index team `rounds` sums map/side rounds, but index `matches` is the maximum map/side match count, a lower bound displayed as `matches+`, not a distinct total across maps and sides. League blocks pool all teams, including the selected team, and count distinct round keys.

### Definitions

- **Utility rate:** distinct rounds with at least one cast in the cell (or block), divided by the rounds the team played on that side of that map. Not casts per round, so one spammy round cannot dominate. Operator possession rates instead use Operator rounds / side rounds, and timing rates use bucketed kills / tracked kills.
- **Hotspot:** greedily pick the occupied cell whose 3×3 neighborhood has the most distinct rounds (union, not sum), then remove those team cells before picking the next. Ties use ascending `(ix, iy)`; at most 4 are emitted, each with at least 2 rounds. `league_rounds` and `league_total` give the league numerator and denominator for the same full neighborhood, plus the spot carries `casts`, `aim`, and `evidence`. Later team neighborhoods can overlap earlier ones geometrically: their counts use remaining cells, while the league comparison still uses all league cells in the neighborhood.
- **Evidence:** up to 12 round references `[series_id, game_id, round_no]`, an even spread over the sorted list, plus the true total. Team files contain labels only for series in stored evidence; labels (event · stage · teams · date) come from `val/series.csv`, with a `series <id>` fallback. The Operator possession card uses the main player's evidence, which may cover fewer rounds than its team-wide claim; the timing card's badge calls tracked kills "rounds".
- **Aim direction:** circular mean of usable nonzero x/y cast `view` vectors in the block, plus resultant length 0–1 as `consistency` and the number of usable views as `n`; `aim` is null without any. The UI only shows an arrow and the word "facing" when consistency ≥ 0.6.
- **Unusualness (card ranking):** for team rate `p`, league rate `q`, and team sample `n`, `z = (p − q') / sqrt(q'(1−q')/n)`, where `q'` is q clamped to [0.01, 0.99]. Utility, Operator possession, and main-player timing cards require the un-clamped team rate to exceed the league rate. They also require the side-round gate and the selected minimum count (default 5), plus a nonzero league denominator; there is no larger league-sample gate. Labels: z ≥ 5 "Strong signal", ≥ 3 "Clear signal", else "Weak signal". These thresholds are a presentation choice, not a statistical test (rounds in one match are not independent). League counts are stored, but card and spot league percentages currently do not show their league denominators.
- **Predictability score (0–100):** mean of up to five 0–1 signals, equal weight:

  | signal | meaning | needs |
  |---|---|---|
  | util_spot | share of side rounds that hit the top utility spot | ≥ 20 rounds, ≥ 30 casts and a hotspot |
  | util_focus | 1 − normalised Shannon entropy of cast cells (normalised by ln(min(casts, grid cells))) | same |
  | op_player | main player's Operator rounds / team Operator rounds | ≥ 8 team Operator rounds |
  | op_timing | main player's largest time-bucket share, rescaled so a three-way even split = 0 | ≥ 8 team Operator rounds and ≥ 8 main-player tracked kills |
  | op_spot | main player's kills in the top occupied-centred 3×3 block / tracked kills | same |

  Utility means `placeable` when that category exists, otherwise `all`; the UI and ineligible reason still call the casts placeable. The same cast-count reason is shown when there are enough casts but no hotspot. The two utility components are mandatory; the three Operator components are added only when their gates pass. Player lists sort by descending Operator rounds then ascending player id; the first is the main player, even on a tie. For timing-card ties, the first bucket in the generated `times` order wins. Component values are rounded to 3 decimals before averaging; the score is rounded to 1 decimal. League average and ordinal rank are among eligible teams on the same map and side; tied scores are ordered by ascending team id and receive different ranks. The UI shows the number of signals because scores with different components are not directly comparable. The score is descriptive, not validated against results.

### Test coverage

`pipeline/tests/test_pipeline.py` covers synthetic aggregation, hotspot union and coordinate ties, evidence caps, score gates, Operator components, score/player tie ordering, and orientation. Adapter and schema edge tests cover rollback/voiding, duplicate records, and invalid positions. `web/src/insights.test.ts` covers utility-card ranking, gates and aim, while `orient.test.ts` covers rotations. These tests do not establish validation against outcomes, and do not directly cover every timing boundary, category fallback, or UI league-denominator omission.

## Landing spots: not estimated

See [landing-spot.md](landing-spot.md).

## Licence constraints that shape the design

- Raw data and extracts never enter this repo (`.gitignore`, `scripts/check_no_data.sh`, and the CLI refuses a data dir inside the repo).
- Only aggregates are published, and `web/public/data/` is git-ignored so real aggregates go to the host directly.
- No commercial use, no use after the hackathon, nothing fed into models that outlive it.

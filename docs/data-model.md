# Data model and notes on the GRID feed

First written from the GRID starter repo's README, `val-ability-supplements/README.md` and `LICENSE.md` only, before any data file had been opened (the licence covers registered participants). **Checked against real series on 2026-12-10** (5 Hz: 2972877, 2972931; 1 Hz: 2748746; then all 106 VCT Americas 2025 series through `build`).

## Where the feed-shape knowledge lives

Every path into a feed event is in **one file: `pipeline/src/scout_brief/grid_schema.py`**. `grid_adapter.py` has no JSON paths. Each item has an id (A1–A11) and a check that runs against one real series:

```bash
scout-brief inspect --data-dir ../stl-hackathon-2026-grid-starter --series 2972877
# PASS  A1  2 game ids found: [...]
# ...
```

`inspect` prints FAIL plus the function to fix when a path stops matching (for example if the feed format changes). `build` also warns when the rounds it finds in a game differ from the final score.

| # | Verified behaviour (real data) | Function in `grid_schema.py` | Symptom if it breaks |
|---|---|---|---|
| A1 | A full `seriesState` lists every game of the series so far, oldest first; a partial one lists only the game the event touched. The current game is the **last** entry of `seriesState.games`. | `current_game`, `current_game_id` | rounds of game 2 land in game 1 |
| A2 | `game.map` is `{id, name, bounds:{min:{x,y}, max:{x,y}}}`; `name` is lower case (`lotus`). Units are cm. Bounds must be read from the **current** game, not `games[0]` (an early bug put game 2+ casts on game 1's bounds). | `game_bounds` | casts have no cell or land in the wrong cell |
| A3 | The full state attached to `game-started-round` has `teams[].side` = `attacker` / `defender`. | `sides_at_round_start` | falls back to A4 |
| A4 | Fallback only: sides swap after round 12, then every overtime round. `games.csv`/`rosters.csv` `side` is the side at the **end** of the game, so the start side is derived from it and the score sum. | `side_for_round`, `start_side_from_final` | wrong side only if A3 also fails |
| A5 | Players are at `games[-1].teams[].players[]` with `id`, `inventory.items[].id`, `position {x,y}`. | `players_in_state`, `team_positions` | no Operator rounds, no spawns |
| A6 | An Operator is an inventory item whose id is `operator`. | `operator_holders`, `OPERATOR_TOKEN` | no Operator rounds |
| A7 | On `player-killed-player` the weapon is the key of `actor.stateDelta.game.weaponKills` (`{"operator": 1}`); the killer's position is `actor.state.game.position`. | `kill_by_operator` | Operator rounds but no first-fight spot/time |
| A8 | `games.csv`/`rosters.csv` side values are `attacker` / `defender`. | `normalise_side`, `meta.py` | no start side |
| A9 | A cast belongs to the round whose live window (end of freeze time to round end) contains its timestamp. Casts during freeze time or before round 1 (22–39% of casts in the series checked, mostly spawn-area setup) are left out on purpose. | `cast_round` | most live casts dropped |
| A11 | Round numbers come from the event target id `round-N`. `game-!started-round` rolls a round back (it is then replayed); a round that ends with no `team-won-round` is voided and not counted (series 2819676 round 13, 2819687 round 12; the score sum does not count them either). | `round_number`, adapter | extra rounds in a game |

### A10: map orientation (resolved by measurement, still a presentation choice)

World x/y do not point the same way on every map: attacker and defender spawn centroids sit on different axes on different maps. So the pipeline records, per map, the average position of each side's players when freeze time ends (`orientation` in `index.json`: spawn points as 0..1 of the bounds, a quarter-turn count, number of samples). The web app turns each map in quarter turns so attackers start at the bottom, and draws `ATK` / `DEF` markers. The turn is only used when the two spawns are at least 0.12 of the map apart and at least 10 rounds were sampled. The in-game minimap may be rotated differently.

Aim frame check: for placeable-utility spots with a consistent aim (consistency >= 0.6), 487 of 549 (89%) point toward the opposing side's spawn, which supports `view` sharing the x/y frame of `position`. This is a plausibility check, not a proof.

## What the docs promise

- A series feed is JSON Lines, one envelope per line: `{id, occurredAt, seriesId, sequenceNumber, events: [...]}`.
- `event.type` is `{actor}-{action}-{target}`. Round events: `game-started-round`, `round-started-freezetime`, `round-ended-freezetime`, `team-won-round`, `game-ended-round`. Ability use: `player-used-ability` (the ability id is `target.id`). Kills: `player-killed-player`.
- `seriesState` is complete only when `includesFullState` is true. A `!` in an action reverses an earlier event (74 `player-!used-ability` in one checked series; we do not undo casts, because the supplement is what we read for positions).
- The ability supplement is one line per cast: `grid_event_id`, `game_id`, `player_id`, `ability`, `slot`, `occurred_at`, `quality`, `interpolated.{position, view, velocity}` (cm). Landing spots are not provided.
- `meta/games.csv` and `meta/rosters.csv`: map, teams, players, agents per game, with `session` / `session_valid`.

## Output (what the web app reads)

```
index.json          synthetic flag, maps, grid size, orientation, gates, teams[{id,name,rounds,matches,is_home}]
league.json         {map: {side: SideBlock}}   all teams together
teams/<id>.json     {name, series{id→label}, maps: {map: {side: SideBlock}}}
```

`SideBlock` = `{rounds, matches, games, utility, by_category{cat→{casts, rounds, cells, hotspots[…]}}, operator, predictability}`. Types in `web/src/types.ts`.

### Definitions

- **Rate:** distinct rounds with at least one cast in the cell (or block), divided by the rounds the team played on that side of that map. Not casts per round, so one spammy round cannot dominate.
- **Hotspot:** best 3×3 block of cells, rounds counted as a union (not a sum), then removed before picking the next. Up to 4 per category. Carries the league's rate for the same block, a mean aim direction, and an evidence list.
- **Evidence:** up to 12 round references `[series_id, game_id, round_no]`, an even spread over the sorted list, plus the true total. Series labels (event · stage · teams · date) come from `val/series.csv`.
- **Aim direction:** circular mean of the cast `view` unit vectors (x/y only) inside the block, plus the resultant length 0–1 as "consistency". The UI only shows an arrow and the word "facing" when consistency ≥ 0.6.
- **Unusualness (card ranking):** how many standard errors the team's rate is above the league rate for the same block, `z = (p − q) / sqrt(q(1−q)/n)`, with q clamped to [0.01, 0.99]. Cards are only made for spots the team uses *more* than the league, with enough rounds. Labels: z ≥ 5 "Strong signal", ≥ 3 "Clear signal", else "Weak signal". These thresholds are a presentation choice, not a statistical test (rounds in one match are not independent).
- **Predictability score (0–100):** mean of up to five 0–1 signals, equal weight:

  | signal | meaning | needs |
  |---|---|---|
  | util_spot | share of rounds that hit the top placeable-utility spot | ≥ 20 rounds, ≥ 30 placeable casts |
  | util_focus | 1 − normalised Shannon entropy of placeable cast cells (normalised by ln(min(n, cells)) so tiny samples do not look focused) | same |
  | op_player | share of Operator rounds carried by the main player | ≥ 8 Operator rounds |
  | op_timing | how lopsided the first-fight time window is, rescaled so an even split = 0 | ≥ 8 tracked first fights |
  | op_spot | share of first fights in the top 3×3 block | ≥ 8 tracked first fights |

  The UI shows how many of the 5 signals a score is based on, because a score built from 2 signals is not directly comparable with one built from 5. League average and rank are among teams that passed the gates on the same map and side. The score is descriptive. It has not been checked against results and the page says so.

## Landing spots: not estimated

See [landing-spot.md](landing-spot.md).

## Licence constraints that shape the design

- Raw data and extracts never enter this repo (`.gitignore`, `scripts/check_no_data.sh`, and the CLI refuses a data dir inside the repo).
- Only aggregates are published, and `web/public/data/` is git-ignored so real aggregates go to the host directly.
- No commercial use, no use after the hackathon, nothing fed into models that outlive it.

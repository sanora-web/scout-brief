# Scout Brief

A pre-match scouting page for VALORANT coaches. Pick the next opponent and it shows where that team likes to put its utility and how its Operator player behaves. A second tab turns the same lens on your own team, because a habit that is easy for you to repeat is just as easy for an opponent to read.

Built for the [Cloud9 x JetBrains: Sky's The Limit Hackathon 2026](https://cloud9.devpost.com/), Category 1 (VALORANT / Game Changers).

> **Live demo (real aggregates):** https://scout-brief.pages.dev/
>
> This repository itself contains no match data, only code and a small *synthetic* sample (fake teams, fake maps, invented numbers) for running the interface and the tests.

## Screenshots

Taken from the live demo with the real aggregates.

| Opponent brief, with "How to read this" open | Map explorer (G2 Esports, best-sampled map and side) | Self-scouting: readability of Cloud9 |
|---|---|---|
| ![Opponent brief](docs/shots/live-top-help.png) | ![Map explorer](docs/shots/live-map-opponent.png) | ![Self-scouting](docs/shots/live-self-top.png) |

## What it does

- **Brief.** Pick an opponent and the page opens with plain-English cards ranked by standard errors above the league rate. The minimum-rounds control filters spots and Operator findings; sides also need a minimum sample.
- **Evidence under every card.** Each card expands to round references (series, game, round number), capped at an evenly spread sample of 12. An Operator rate card lists rounds for the main Operator player, not necessarily every round counted in the team rate; league percentages do not show their sample sizes.
- **Heatmap against the league.** Where utility is thrown from, coloured by more or less than the league does on the same map and side. Numbered rings mark the strongest spots; arrows show the usual facing direction when it is consistent.
- **Operator profile.** How often the team has an Operator, who holds it, and when and where the main player's first recorded Operator kill happens (0–20s, 20–40s, 40s+). The page labels this a first fight.
- **Self-scouting.** The same cards for your own team, plus a 0–100 readability score per map and side built from utility-spot repetition and Operator habits. It states which of the five signals it is based on, how it compares with the league, and shows no score below 20 rounds / 30 casts. It uses placeable casts when available, otherwise all utility. It describes repetition in the sample; it is not validated against results.
- **Print / save as PDF** opens the browser's print dialog.

## How it is put together

```
GRID starter data (local clone, never in this repo)
        │  pipeline/  (Python; zstandard needed before Python 3.14)
        ▼
aggregate JSON  (a few hundred KB: per-team heatmap cells, hotspots, Operator stats)
        │  web/  (TypeScript + Vite, canvas heatmaps, no framework)
        ▼
static site → Cloudflare Pages / GitHub Pages
```

The site is fully static. It only ever loads the aggregate JSON, never match files, so it can be hosted anywhere for free.

## Run it

You need Python 3.11+ and Node 22.18+ on the 22.x line, or Node 23.6+. The web tests use Node's built-in TypeScript support.

```bash
# Run these commands from the repository root.
# 1. the web app, on the synthetic sample (unless web/public/data/index.json loads)
(cd web && npm install && npm run dev)  # http://localhost:5173; stop it before continuing

# 2. tests (no data needed, they use invented fixtures)
python -m unittest discover -s pipeline/tests -v
(cd web && npm test)

# 3. regenerate the synthetic sample
python scripts/make_sample.py
```

With real data (after registering for the hackathon and cloning the starter repo **next to** this project; the clone is about 2.7 GB):

```
hackathon/
├── stl-hackathon-2026-grid-starter/   <- licensed data, never commit
└── scout-brief/                       <- this repo
```

```bash
python -m venv .venv && . .venv/bin/activate        # .venv/ is git-ignored
python -m pip install -e pipeline zstandard         # zstandard is needed on Python < 3.14
D=../stl-hackathon-2026-grid-starter

# 1. check the parser against one series (should print PASS for every line)
scout-brief inspect --data-dir $D --series 2972877
# 2. (optional) list ability ids; ids not in config/ability_categories.json default to other
scout-brief list-abilities --data-dir $D
# 3. build aggregates. VCT Americas 2025 (106 series) takes about 3 minutes.
scout-brief build --data-dir $D --event "VCT Americas" --out web/public/data
cd web && npm install && npm run dev                # data/ is preferred over sample/ when it exists
```

`scout-brief build` refuses to read from a folder inside this repository and prints a warning if the rounds it found differ from the final scores. `web/public/data/` is git-ignored; before building a deployable site, make sure only aggregates are in it.

## Data & licensing

Match data comes from the hackathon's GRID starter repository. Its licence allows use for the hackathon only and forbids redistributing it, so:

- no raw or decompressed GRID files are in this repo, and `.gitignore` plus `scripts/check_no_data.sh` are there to keep it that way (run the script before every push);
- the deployed demo contains aggregates only (per-team heatmap cells, hotspots, Operator stats, spawn points), which the organizers confirmed is fine for judges in their Q&A. The aggregates are uploaded to the host directly and are git-ignored here, so they are not in the repository;
- the heatmaps are drawn on a plain schematic square instead of the game's map art, and the demo uses no Riot artwork or logos.

VALORANT is a trademark of Riot Games. This project is not endorsed by Riot Games, Cloud9 or JetBrains. Match data provided by GRID.

GRID gives the position of the caster when an ability is used, not where it lands. The heatmaps therefore show where utility was *thrown from*. Estimating the landing spot is not done on purpose; the reasoning is in [docs/landing-spot.md](docs/landing-spot.md). The arrows show the facing direction only.

## Built with JetBrains tools

Junie CLI (the JetBrains coding agent) was used for four review-and-fix sessions on this code: parser edge cases, deterministic output order, page legibility and accessibility, and checking the docs against the code. Each session is one commit (`69923ed`, `8f85784`, `51ae86f`, `58b6308`). What was asked, what Junie changed and how I checked it is written down in [AI_SHOWCASE.md](AI_SHOWCASE.md). PyCharm and WebStorm are not listed here yet; they will be added only after real use, with screenshots.

## Layout

| Path | What |
|---|---|
| `pipeline/` | feed + supplement parser, aggregation, CLI, tests |
| `web/` | the dashboard |
| `config/ability_categories.json` | ability id → category (placeable, recon, smoke, stall, flash, other) |
| `docs/data-model.md` | what the pipeline expects from the feed, definitions, what is still a guess |
| `docs/landing-spot.md` | why landing spots are not estimated |
| `docs/devpost-description.md`, `docs/devpost-description-final.md`, `docs/video-script.md`, `AI_SHOWCASE.md` | submission drafts; the `-final` file is the text for the Devpost form (video link and personal motivation still open) |
| `scripts/` | synthetic sample generator, pre-push data check |

## Known gaps

- The feed parser was written from the starter repo's documentation and then checked against real series; the verified behaviour is listed in `docs/data-model.md`. Only VCT Americas 2025 has been built so far.
- Ability categories were assigned by hand from public ability descriptions (a few are marked uncertain in `config/ability_categories.json`).
- Where spawn samples permit it, map orientation is a presentation choice (attackers at the bottom, ATK/DEF markers); the in-game minimap may be rotated differently. Aim arrows assume `view` shares the x/y frame of `position`.
- The real-data build used here is VCT Americas 2025 only, which is recorded at 1 Hz, so spots are approximate.
- No landing-spot estimate (see above).
- The readability score has not been checked against anything outside the sample.

## Licence

MIT, see [LICENSE](LICENSE). The licence covers this project's code only; the GRID data has its own terms.

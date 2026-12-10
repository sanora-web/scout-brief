# Devpost description: outline and draft

Voice: first person, plain. No claims that have not been measured. `TODO(data)` = needs a number from the real GRID run. `TODO(owner)` = needs a decision or something only the owner can supply.

Category: 1 (VAL/GC). Bonus: Best AI-Powered Workflow Story (link to `AI_SHOWCASE.md`).

---

> **Real-data examples** (generated 2026-12-10 KST from the GRID starter data: VCT Americas 2025 Kickoff, Stage 1 and Stage 2; 106 series, 12 teams, 11 maps; positions at 1 Hz, so spots are approximate). North on the map is toward the defenders' spawn.
> - Cloud9, Haven defense: "Throws flashes around B9 in 35% of defense rounds (28/80), usually facing south-east. League average: 11%."
> - Cloud9, Corrode attack: flashes around L6 in 74% of attack rounds (26/35), league 26%.
> - Evil Geniuses, Pearl defense: placeable utility around M9 in 81% of defense rounds (42/52), league 21%.
> - Sentinels, Lotus defense: placeable utility around A10 in 18% of defense rounds (22/121), league 4%.
> - Operator, Cloud9: an Operator in 102 of 942 team-rounds (10.8%) against 13.6% for the league (1,504 of 11,034). Almost all of it is one player, OXY, on defense: Haven defense 30/80 rounds (league 179/844), Pearl defense 27/72 (league 200/616), Ascent defense 14/34 (league 190/516). On attack Cloud9 had an Operator in 6 of 463 rounds. First-fight timing and spot are based on at most 12 tracked fights per map, so they are not quoted.
> - Readability (self-scouting) for Cloud9: e.g. Haven defense 48.0 (league average 42.4, rank 4 of 11, 3 signals, 80 rounds); Lotus defense 25.2 (league 35.2, rank 7 of 7, 2 signals, 127 rounds). Descriptive only.
> - Screenshots of the deployed demo (https://scout-brief.pages.dev/): `docs/shots/live-top-help.png` (opponent brief with the how-to-read panel open), `docs/shots/live-map-opponent.png` (map explorer), `docs/shots/live-self-top.png` (self-scouting readability).
> - Sanity check on the aim direction: for placeable-utility spots with a consistent aim (consistency >= 0.6), 487 of 549 (89%) point toward the opposing side's spawn.
> Not yet checked against VODs. These are outputs of the tool, not findings, until `docs/vod-check-plan.md` has been worked through.


## Tagline (one line)

A one-page pre-match brief for VALORANT coaches: what the next opponent does more than the league, with the rounds behind every claim.

## Inspiration

Coaches scrub through VODs to find where a team likes to put its traps, which way it faces, when its Operator player takes the first fight. The brief for this category describes that exact chore. I wanted something a coach can read in a minute: a few sentences, ranked by how unusual they are, each one backed by a list of rounds they can go and check.

The second half came from a simple thought: whatever I can read about an opponent, an opponent can read about us. So the same view runs on our own team, with a score for how repetitive our habits are.

TODO(owner): one or two sentences of personal motivation, in the owner's own words, if there is any. Leave out if not true.

## What it does

- **Opponent brief.** Pick a team. You get headline cards such as "Puts placeable utility around D13 in 64% of defense rounds on <Map> (n=72), usually facing south-east. League average: 23%." Cards are ranked by how far the team sits above the league average, with small-sample cards hidden.
- **Evidence behind every card.** Each card expands to the specific rounds (series, round number) it is counting, so a coach can jump to the VOD.
- **Heatmap with the league as the baseline.** Where utility is thrown from, coloured by "more or less than the league does". Numbered rings mark the strongest spots; arrows show the usual facing direction.
- **Operator profile.** How often the team has an Operator, who holds it, when the first fight happens (0–20 s, 20–40 s, later) and where.
- **Self-scouting.** The same cards for our team, plus a 0–100 readability score per map and side. It shows the signals it is built from, and refuses to give a number when there are fewer than 20 rounds or 30 placeable casts.
- **Print to PDF.** The page is meant to be a one-page brief you can hand over.

TODO(data): one real example per bullet, with real numbers, once the pipeline has run on GRID data. Do not ship the synthetic examples as results.

## How we built it

- **Data pipeline (Python, standard library only).** Streams the GRID series feeds and the VALORANT ability supplement, reconstructs rounds and sides, and writes small aggregate JSON files. No match data is stored in the repo or on the website.
- **Web app (TypeScript, Vite, canvas).** A static site that reads only the aggregates. Heatmaps are drawn on a plain schematic grid instead of the game's map art.
- **Choices worth mentioning:**
  - Rates are "rounds with at least one cast in this area / rounds played", so one noisy round cannot dominate.
  - Spots are the best 3×3 block of cells with rounds counted as a union.
  - Unusualness is a z-score against the league rate. It ranks cards; it is not presented as a significance test.
  - All guesses about the feed's JSON shape sit in a single file with a command that checks them against a real series.
- **JetBrains tools.** After the hackathon AI licence was activated, I ran Junie CLI (26.12.1) on this project for four sessions, each with a written task. Junie ran the tests itself in each session.
  1. *Parser edge cases* (`69923ed`). Junie wrote failing tests with invented data, then fixed how the parser handles missing or null fields, duplicate events, malformed metadata rows and non-object JSON lines. Python tests went from 32 to 73.
  2. *Deterministic output order* (`8f85784`). I had noticed that two builds on the same input could list tied entries in a different order. Junie found the tie-breaks that were missing and added tests that compare the written JSON across 16 hash seeds.
  3. *Legibility and accessibility* (`51ae86f`). Larger text and tap targets, keyboard focus styles, labels, and short text summaries of the heatmaps.
  4. *Docs against code* (`58b6308`). Junie compared the README and design notes with the code and corrected statements that were wrong or out of date.

  I read every diff. For the two pipeline sessions I also rebuilt the real VCT Americas aggregates with the old and new code and compared them before committing, and I kept all of Junie's changes. The first scaffold, before these sessions, was drafted with another AI coding agent outside JetBrains tools. PyCharm and WebStorm are not part of this write-up yet; I will add them only with screenshots of real use. Details: `AI_SHOWCASE.md`.
- **Data licence handling.** The GRID data stays outside the repo; `.gitignore` and a pre-push script block it; the deployed site contains aggregates only.

## Challenges

- Writing the parser before having the data. I only had the docs, so I put every guess about the JSON layout in one file and wrote a command that tests each guess against a real series. TODO(data): what failed, and how long fixing it took.
- Not over-claiming. A ranked list of "unusual" things is easy to make look more scientific than it is. The cards show the sample size, the league number and the rounds; the readability score says it describes repetition and does not predict results.
- Landing spots. GRID gives where an ability was cast, not where it landed. I looked at projecting the aim direction and decided against it: the distance depends on each ability and I do not have that. The page shows origin and facing direction only. See `docs/landing-spot.md`.
- TODO(data): the real data's own surprises (missing maps, 1 Hz positions in VCT Americas 2025, abandoned maps).

## Accomplishments

TODO(data). Only things that are true after the run, for example how many series and rounds the aggregates cover, and one finding that looks right when checked against a VOD. If nothing like that exists by the deadline, leave this section short.

## What we learned

TODO(owner/data).

## What's next

- Landing-spot estimates for abilities where a throw model can be validated (see `docs/landing-spot.md`).
- Per-player views, and a "what changed since last patch" comparison.
- Check the readability score against something outside the sample, e.g. does it hold up between two halves of a season.
- A map overlay using properly licensed art, if Cloud9 or Riot would want that.

## Built with

Python (standard library), TypeScript, Vite, HTML canvas, Cloudflare Pages, GitHub, GRID esports data, Junie CLI (JetBrains). Junie CLI was used for four review-and-fix sessions (parser edge cases, deterministic output, accessibility, docs). PyCharm and WebStorm are not listed here until there are screenshots of real use.

## Links (fill at submission)

- Repo: https://github.com/sanora-web/scout-brief
- Live demo: https://scout-brief.pages.dev/
- Video: TODO
- Bonus write-up: `AI_SHOWCASE.md` in the repo (TODO: URL)

## Notes for the form

- Tooling explanation field: copy from "How we built it → JetBrains tools" once it is true.
- Methodology write-up field: the "choices worth mentioning" list plus the definitions in `docs/data-model.md`.
- Data disclosure: the demo uses the hackathon GRID starter data only (no other sources). Say so.
- Trademarks line: "VALORANT is a trademark of Riot Games. Not endorsed by Riot Games, Cloud9 or JetBrains. Match data provided by GRID."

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
> Not checked against VODs. On 2026-12-11 I recounted three cards (G2) from the raw GRID files instead; see Accomplishments. The other examples above are outputs of the tool, not findings.


## Tagline (one line)

A one-page pre-match brief for VALORANT coaches: what the next opponent does more than the league, with the rounds behind every claim.

## Inspiration

Coaches scrub through VODs to find where a team likes to put its traps, which way it faces, when its Operator player takes the first fight. The brief for this category describes that exact chore. I wanted something a coach can read in a minute: a few sentences, ranked by how unusual they are, each one backed by a list of rounds they can go and check.

The second half came from a simple thought: whatever I can read about an opponent, an opponent can read about us. So the same view runs on our own team, with a score for how repetitive our habits are.

TODO(owner): one or two sentences of personal motivation, in the owner's own words, if there is any. Leave out if not true.

## What it does

- **Opponent brief.** Pick a team. You get headline cards such as "Throws flashes around I5 in 63% of attack rounds on haven, usually facing north (n=93). League average: 18%." (G2 Esports, 59 of 93 rounds, 3.6 times the league rate). Cards are ranked by how far the team sits above the league average, with small-sample cards hidden.
- **Evidence behind every card.** Each card expands to the specific rounds (series, round number) it is counting, so a coach can jump to the VOD. The G2 flash card above lists 12 of its 59 rounds; the list is capped at 12.
- **Heatmap with the league as the baseline.** Where utility is thrown from, coloured by "more or less than the league does". Numbered rings mark the strongest spots; arrows show the usual facing direction. Example: G2 on Icebox attack, stall utility around E5 in 20 of 24 rounds, against 57 of 505 for the league.
- **Operator profile.** How often the team has an Operator, who holds it, when the first fight happens (0–20 s, 20–40 s, later) and where. Example: Cloud9 had an Operator in 102 of 942 team-rounds (10.8%), the league in 1,504 of 11,034 (13.6%). On Haven defense it was 30 of 80 rounds (league 179 of 844), almost all of them one player.
- **Self-scouting.** The same cards for our team, plus a 0–100 readability score per map and side. It shows the signals it is built from, and refuses to give a number when there are fewer than 20 rounds or 30 placeable casts. Example: Cloud9 on Ascent defense scores 39 (league average 35.7, rank 2 of 4 teams, 5 of 5 signals, 34 rounds).
- **Print to PDF.** The page is meant to be a one-page brief you can hand over.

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

  I read every diff. For the two pipeline sessions I also rebuilt the real VCT Americas aggregates with the old and new code and compared them before committing, and I kept all of Junie's changes. The first scaffold, before these sessions, was drafted with another AI coding agent outside JetBrains tools. Junie CLI is the only JetBrains tool I used; no JetBrains IDE use is claimed. Details: `AI_SHOWCASE.md`.
- **Data licence handling.** The GRID data stays outside the repo; `.gitignore` and a pre-push script block it; the deployed site contains aggregates only.

## Challenges

- Writing the parser before having the data. I only had the docs, so I put every guess about the JSON layout in one file and wrote a command that tests each guess against a real series. The real series then showed me where the guesses were wrong, and those fixes are listed in `docs/data-model.md`.
- Not over-claiming. A ranked list of "unusual" things is easy to make look more scientific than it is. The cards show the sample size, the league number and the rounds; the readability score says it describes repetition and does not predict results.
- Landing spots. GRID gives where an ability was cast, not where it landed. I looked at projecting the aim direction and decided against it: the distance depends on each ability and I do not have that. The page shows origin and facing direction only. See `docs/landing-spot.md`.
- The real data's own surprises. Some rounds start and end with no winner (series 2819676 round 13, 2819687 round 12); the score does not count them, so I drop them. Abandoned maps are rolled back. The VCT Americas 2025 positions are one sample per second, so a spot is an area, not a point. World x/y does not point the same way on every map, so I measure where each side's players stand when freeze time ends and turn the map so attackers start at the bottom (`docs/data-model.md`, A10).
- Counting the same thing twice. When I recounted three cards from the raw GRID files, my first script also counted restarted rounds. After excluding restarted rounds and cancelled games the counts matched the page.

## Accomplishments

- One page covers 106 series, 12 teams and 11 maps of VCT Americas 2025 (Kickoff, Stage 1, Stage 2), built with the Python standard library only.
- I recounted three G2 cards from the raw GRID files (not from VODs) and the page matches: Haven attack, flashes around I5, 59 of 93 rounds (league 149 of 844); Icebox attack, stall around E5, 20 of 24 (league 57 of 505); Bind attack, placeable around D10, 10 of 20 (league 20 of 391). The evidence rounds listed on the cards matched too. I have not watched the VODs yet.
- For placeable-utility spots with a consistent aim, 487 of 549 (89%) of the arrows point toward the opposing side's spawn, which supports reading the aim vector in the same frame as the position. It is a plausibility check, not proof.
- Two real-data builds under different hash seeds now write identical JSON.
- The Python suite grew from 32 to 73 tests in the first Junie session and stands at 79; the web side has 17 tests. A script checks that no GRID data is tracked before every push.
- The live demo is deployed and the repo is public under the MIT licence.

## What we learned

- Junie found real parser bugs in a scaffold that was written from the documentation before I had any data. Each session was worth running, and I should have started earlier, before the scaffold grew.
- Comparing real-data builds before and after each change was what let me keep Junie's diffs without worry.
- Ranking by "unusual" needs the sample size and the league rate printed next to every claim, otherwise it reads as more certain than it is.
- GRID gives where an ability was cast, not where it landed, so the page only shows origin and facing.

## What's next

- Landing-spot estimates for abilities where a throw model can be validated (see `docs/landing-spot.md`).
- Per-player views, and a "what changed since last patch" comparison.
- Check the readability score against something outside the sample, e.g. does it hold up between two halves of a season.
- A map overlay using properly licensed art, if Cloud9 or Riot would want that.

## Built with

Python (standard library), TypeScript, Vite, HTML canvas, Cloudflare Pages, GitHub, GRID esports data, Junie CLI (JetBrains). Junie CLI was used for four review-and-fix sessions (parser edge cases, deterministic output, accessibility, docs). PyCharm and WebStorm are not listed because I did not use them.

## Links (fill at submission)

- Repo: https://github.com/sanora-web/scout-brief
- Live demo: https://scout-brief.pages.dev/
- Video: TODO(owner): YouTube link after the public upload (v4, 2:45)
- Bonus write-up: `AI_SHOWCASE.md` in the repo (https://github.com/sanora-web/scout-brief/blob/main/AI_SHOWCASE.md)

## Notes for the form

- Tooling explanation field: copy from "How we built it → JetBrains tools" once it is true.
- Methodology write-up field: the "choices worth mentioning" list plus the definitions in `docs/data-model.md`.
- Data disclosure: the demo uses the hackathon GRID starter data only (no other sources). Say so.
- Trademarks line: "VALORANT is a trademark of Riot Games. Not endorsed by Riot Games, Cloud9 or JetBrains. Match data provided by GRID."

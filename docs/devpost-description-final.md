# Scout Brief

A one-page pre-match brief for VALORANT coaches: what the next opponent does more than the league, with the rounds behind every claim.

## Inspiration

Coaches scrub through VODs to find where a team likes to put its traps, which way it faces, and when its Operator player takes the first fight. The Category 1 brief describes exactly that chore. I wanted something a coach can read in a minute: a few sentences, ranked by how unusual they are, each backed by a list of rounds they can go and check.

The second half came from a simple thought: whatever I can read about an opponent, an opponent can read about us. So the same view runs on our own team, with a score for how repetitive our habits are.

[TODO(owner): one or two sentences of personal motivation, in my own words. Delete this line if there is none.]

## What it does

- **Opponent brief.** Pick a team. You get headline cards such as "Throws flashes around I5 in 63% of attack rounds on haven, usually facing north (n=93). League average: 18%." (G2 Esports, 59 of 93 rounds, 3.6 times the league rate). Cards are ranked by how far the team sits above the league average, and cards with small samples are hidden.
- **Evidence behind every card.** Each card expands to the specific rounds (series, round number) it counts, so a coach can jump to the VOD. The G2 flash card lists 12 of its 59 rounds; the list is capped at 12.
- **Heatmap with the league as the baseline.** It shows where utility is thrown from, coloured by "more or less than the league does". Numbered rings mark the strongest spots and arrows show the usual facing direction. Example: G2 on Icebox attack used stall utility around E5 in 20 of 24 rounds, against 57 of 505 for the league.
- **Operator profile.** How often the team has an Operator, who holds it, when the first fight happens (0-20 s, 20-40 s, later) and where. Example: Cloud9 had an Operator in 102 of 942 team-rounds (10.8%), the league in 1,504 of 11,034 (13.6%). On Haven defense it was 30 of 80 rounds (league 179 of 844), almost all of them one player.
- **Self-scouting.** The same cards for our own team, plus a 0-100 readability score per map and side. It lists the signals it is built from and gives no number when there are fewer than 20 rounds or 30 placeable casts. Example: Cloud9 on Ascent defense scores 39 (league average 35.7, rank 2 of 4 teams, 5 of 5 signals, 34 rounds).
- **Print to PDF.** The page is meant to be a one-page brief you can hand over.

## How I built it

- **Data pipeline (Python, standard library only).** It streams the GRID series feeds and the VALORANT ability supplement, rebuilds rounds and sides, and writes small aggregate JSON files. No match data is stored in the repo or on the website.
- **Web app (TypeScript, Vite, canvas).** A static site that reads only the aggregates. Heatmaps are drawn on a plain schematic grid instead of the game's map art.
- **Choices worth mentioning.**
  - A rate is "rounds with at least one cast in this area / rounds played", so one noisy round cannot dominate.
  - A spot is the best 3x3 block of cells, with rounds counted as a union.
  - Unusualness is a z-score against the league rate. It ranks cards; it is not presented as a significance test.
  - Every guess about the feed's JSON layout sits in one file, with a command that checks the guesses against a real series.
- **JetBrains tools.** After the hackathon AI licence was activated, I ran Junie CLI (26.12.1) on this project for four sessions, each with a written task. Junie ran the tests itself in every session.
  1. Parser edge cases (commit 69923ed). Junie wrote failing tests with invented data, then fixed how the parser handles missing or null fields, duplicate events, malformed metadata rows and non-object JSON lines. Python tests went from 32 to 73.
  2. Deterministic output order (8f85784). I had noticed that two builds on the same input could list tied entries in a different order. Junie found the missing tie-breaks and added tests that compare the written JSON across 16 hash seeds.
  3. Legibility and accessibility (51ae86f). Larger text and tap targets, keyboard focus styles, labels, and short text summaries of the heatmaps.
  4. Docs against code (58b6308). Junie compared the README and design notes with the code and corrected statements that were wrong or out of date.

  I read every diff. For the two pipeline sessions I also rebuilt the real VCT Americas aggregates with the old and new code and compared them before committing. I kept all of Junie's changes. The first scaffold, before these sessions, was drafted with another AI coding agent outside JetBrains tools. Junie CLI is the only JetBrains tool I used. The full record is in AI_SHOWCASE.md in the repo.
- **Data licence.** The GRID data stays outside the repo. A .gitignore rule and a check script block it, and the deployed site contains aggregates only.

## Challenges

- Writing the parser before I had the data. I only had the docs, so I put every guess about the JSON layout in one file and wrote a command that tests each guess against a real series. The real series then showed where the guesses were wrong, and the fixes are listed in docs/data-model.md.
- The real data's own surprises. Some rounds start and end with no winner (series 2819676 round 13, 2819687 round 12); the score does not count them, so I drop them. Abandoned maps are rolled back. The VCT Americas 2025 positions are one sample per second, so a spot is an area, not a point. World x/y does not point the same way on every map, so I measure where each side's players stand when freeze time ends and turn the map so attackers start at the bottom.
- Counting the same thing twice. When I recounted three cards from the raw GRID files, my first script also counted restarted rounds. After excluding restarted rounds and cancelled games, the counts matched the page.
- Not over-claiming. A ranked list of "unusual" things is easy to make look more scientific than it is. The cards show the sample size, the league number and the rounds, and the readability score says it describes repetition and does not predict results.
- Landing spots. GRID gives where an ability was cast, not where it landed. I considered projecting the aim direction and decided against it, because the distance depends on each ability and I do not have that. The page shows origin and facing direction only. The reasoning is in docs/landing-spot.md.

## Accomplishments

- One page covers 106 series, 12 teams and 11 maps of VCT Americas 2025 (Kickoff, Stage 1, Stage 2), built with the Python standard library only.
- I recounted three G2 cards from the raw GRID files (not from VODs) and the page matches: Haven attack, flashes around I5, 59 of 93 rounds (league 149 of 844); Icebox attack, stall around E5, 20 of 24 (league 57 of 505); Bind attack, placeable around D10, 10 of 20 (league 20 of 391). The rounds listed as evidence matched too. I have not checked any card against a VOD.
- For placeable-utility spots with a consistent aim, 487 of 549 (89%) of the arrows point toward the opposing side's spawn. That supports reading the aim vector in the same frame as the position. It is a plausibility check, not proof.
- Two real-data builds under different hash seeds now write identical JSON.
- The Python suite has 79 tests and the web app has 17. A script checks that no GRID data is tracked before every push.
- The live demo is deployed and the repo is public under the MIT licence.

## What I learned

- Junie found real parser bugs in a scaffold that was written from the documentation before I had any data. Each session was worth running, and I should have started earlier, before the scaffold grew.
- Comparing real-data builds before and after each change is what let me keep Junie's diffs without worry.
- A ranking by "unusual" needs the sample size and the league rate printed next to every claim, otherwise it reads as more certain than it is.
- GRID gives where an ability was cast, not where it landed, so the page only shows origin and facing.

## What's next

- Landing-spot estimates for abilities where a throw model can be validated (docs/landing-spot.md).
- Per-player views, and a "what changed since the last patch" comparison.
- Check the readability score against something outside the sample, for example whether it holds between two halves of a season.
- A map overlay using properly licensed art, if Cloud9 or Riot would want that.

## Built with

Python (standard library), TypeScript, Vite, HTML canvas, Cloudflare Pages, GitHub, GRID esports data, Junie CLI (JetBrains).

## Links

- Repo (MIT): https://github.com/sanora-web/scout-brief
- Live demo: https://scout-brief.pages.dev/
- Video: [TODO: YouTube link after the public upload]
- AI workflow write-up: https://github.com/sanora-web/scout-brief/blob/main/AI_SHOWCASE.md

Match data provided by GRID. VALORANT is a trademark of Riot Games. Not endorsed by Riot Games, Cloud9 or JetBrains.

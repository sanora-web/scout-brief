# Demo video: 2:45 script and shot list

Limit is 3:00 on YouTube, public, English or English subtitles. Target 2:45 so there is slack. Everything marked `TODO(data)` can only be recorded after the real data is in; do not record the final cut on the synthetic sample.

**Narration:** the owner records it in their own voice (owner-only step), or the video runs with on-screen captions and no voice. Either works for the rules; decide before recording. The lines below are short on purpose, to be read at an ordinary pace (~140 words/min → about 380 words total).

**Screen capture:** 1920×1080, browser zoom 110–125% so card text is readable on a phone. Hide bookmarks and tabs.

| Time | On screen | Narration |
|---|---|---|
| 0:00–0:12 | Title card, then the opponent page already loaded | "Before a match, a VALORANT coach wants to know what the other team does more often than everyone else. This is Scout Brief. It builds that as one page." |
| 0:12–0:35 | Slow scroll over the headline cards. Zoom on one card. TODO(data): real card | "These cards are written from the data. This one says the team puts utility around this spot in so many percent of their defense rounds, against a league average of so many. They're sorted by how unusual that is, and cards with too few rounds don't show up." |
| 0:35–1:00 | Click "Evidence" on that card; the round list opens (series, round). Cut to a VOD at that round if available (TODO(owner): only footage we're allowed to show; otherwise skip the cut) | "Every card lists the rounds it's counting. A coach doesn't have to trust the sentence. They can open those rounds and look." |
| 1:00–1:30 | Scroll to the map explorer. Switch attack/defense, utility type; toggle "compare with league". Zoom on a numbered ring and its arrow | "Here's where the utility is thrown from. Red is more than the league does, blue is less. The rings are the strongest spots and the arrow is the way they usually face. It shows where a throw started, not where it landed. The data doesn't say that." |
| 1:30–1:50 | Operator panel: who holds it, timing bars, where the first fight is | "For the Operator: how often they have one, who carries it, and when and where the first fight happens." |
| 1:50–2:25 | Switch to Self-scouting. Show a readability score with its signals. Hover the "Based on N of 5 signals" line | "The same view runs on our own team, because whatever I can read about an opponent, they can read about us. This score says how repetitive our habits are compared with the league. It describes repetition in this sample. It doesn't predict results, and it refuses to give a number if there aren't enough rounds." |
| 2:25–2:45 | Junie CLI segment (v2 cut, 2:14–2:31): rendered frames of the recorded Junie terminal output from session 1 (new edge-case tests fail, then the fix), the `zst.py` diff from commit `69923ed`, and a summary of the four sessions with commit hashes. Then a slot for a PyCharm screenshot (2:31–2:40), still to be added. Then the end card | "Junie CLI, the JetBrains coding agent, did four review-and-fix sessions on this code. I reviewed each diff and compared builds on the real data before committing." (captions only; the video is silent) |

Before 2:45 hard stop: end card with repo URL, live URL, "Match data: GRID. Not endorsed by Riot Games, Cloud9 or JetBrains."


> **Real-data examples** (generated 2026-12-10 KST from the GRID starter data: VCT Americas 2025 Kickoff, Stage 1 and Stage 2; 106 series, 12 teams, 11 maps; positions at 1 Hz, so spots are approximate). North on the map is toward the defenders' spawn.
> - Cloud9, Haven defense: "Throws flashes around B9 in 35% of defense rounds (28/80), usually facing south-east. League average: 11%."
> - Cloud9, Corrode attack: flashes around L6 in 74% of attack rounds (26/35), league 26%.
> - Evil Geniuses, Pearl defense: placeable utility around M9 in 81% of defense rounds (42/52), league 21%.
> - Sentinels, Lotus defense: placeable utility around A10 in 18% of defense rounds (22/121), league 4%.
> - Operator, Cloud9: an Operator in 102 of 942 team-rounds (10.8%) against 13.6% for the league (1,504 of 11,034). Almost all of it is one player, OXY, on defense: Haven defense 30/80 rounds (league 179/844), Pearl defense 27/72 (league 200/616), Ascent defense 14/34 (league 190/516). On attack Cloud9 had an Operator in 6 of 463 rounds. First-fight timing and spot are based on at most 12 tracked fights per map, so they are not quoted.
> - Readability (self-scouting) for Cloud9: e.g. Haven defense 48.0 (league average 42.4, rank 4 of 11, 3 signals, 80 rounds); Lotus defense 25.2 (league 35.2, rank 7 of 7, 2 signals, 127 rounds). Descriptive only.
> - Screenshots: `docs/shots/real-opponent.png`, `real-self.png`, `real-map-lotus.png`, `real-map-haven.png`, `real-map-icebox.png`.
> - Sanity check on the aim direction: for placeable-utility spots with a consistent aim (consistency >= 0.6), 487 of 549 (89%) point toward the opposing side's spawn.
> Not yet checked against VODs. These are outputs of the tool, not findings, until `docs/vod-check-plan.md` has been worked through.

## Shot list (what to capture, in order)

1. Opponent page, full width, loaded, cursor still. (10 s)
2. Cards scroll, then one card zoomed. (20 s)
3. Evidence expanded on that card. (10 s)
4. Map explorer: side toggle, utility toggle, league compare on/off, hover/zoom on ring 1. (30 s)
5. Operator panel. (15 s)
6. Self tab, one score card, the "signals" bars. (25 s)
7. JetBrains IDE screens (TODO(owner): real captures: test run, a Junie/Air diff, `.idea` in the repo tree). (15 s)
8. Repo page + live site + end card. (10 s)

## Rules for the cut

- Use only screens from real data in the final version. The synthetic banner stays visible on any synthetic screen used as a placeholder, and none of those make it into the final.
- No claim in the narration that is not on screen or in the README.
- Captions in English (hard-coded or a `.srt`), even if narrated, so the video also works muted.
- Check on a phone: card text and map labels have to be legible.

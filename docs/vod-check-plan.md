# VOD check plan (nothing here has been checked yet)

Goal: before any card is called a finding in the Devpost text or the video, check it against a public VOD. The utility cards below are previously recorded aggregate examples, not verified findings; their current values and evidence need to be checked on the page. Cards are ranked within the selected team by a z-score based on the team rate, league rate and team sample size, not simply by sample size or rate difference. The exact broadcast links still have to be found by match date and teams.

How to check a round: open the card's "Evidence" for its series, game and round number, then find that series and map in a public VOD. Use the scoreboard to locate the round, allowing for voided or replayed rounds rather than assuming round N is always the Nth attempt. Look for a cast in the stated category and origin area during that round; compare facing where visible, but do not infer the landing or device placement from the origin. One round can corroborate an example, not validate the overall rate or usual facing.

| # | Previously recorded card | n | Where to look (confirm game and evidence list on the page) |
|---|---|---|---|
| 1 | Cloud9, Haven defense: flashes around B9, 35% of rounds (28/80), "usually facing south-east" | 80 | Series 2775970 (Cloud9 vs MIBR, Stage 1, 2025-04-07) round 10; series 2819676 (Cloud9 vs FURIA, Stage 2, 2025-07-18) round 19; series 2819686 (Cloud9 vs Evil Geniuses, Stage 2, 2025-07-27) rounds 2 and 7. Map: Haven. Check: does a Cloud9 defender cast a flash from that area, and which way are they facing? |
| 2 | Evil Geniuses, Pearl defense: placeable utility around M9, 81% of rounds (42/52) | 52 | Series 2748743 (Evil Geniuses vs LOUD, Kickoff, 2025-01-16) rounds 1, 4, 9; series 2775975 (KRÜ Visa vs Evil Geniuses, Stage 1, 2025-04-13) round 15. Map: Pearl. Check: does an Evil Geniuses defender cast placeable utility from that area? |
| 3 | Sentinels, Lotus defense: placeable utility around A10, 18% of rounds (22/121) | 121 | Series 2748757 (Sentinels vs LOUD, Kickoff, 2025-01-31) round 1; series 2748765 (MIBR vs Sentinels, Kickoff, 2025-02-07) round 2; series 2775960 (Sentinels vs KRÜ Visa, Stage 1, 2025-03-29) rounds 9 and 12. Map: Lotus. Check: does a Sentinels defender cast placeable utility from that area? |

Notes on reading the cards:
- Cell names (letter + number) use the page's frame; use "Show on map" to see the hotspot. Where spawn samples support orientation, the page applies a quarter turn to put defense generally upward; otherwise the frame is unturned. It is a schematic, not necessarily the in-game minimap orientation.
- A hotspot is centred on the named cell and covers its 3×3 neighbourhood, excluding cells already removed for earlier hotspots. Counts are distinct rounds with a cast there, not device placements. The pipeline uses the supplement's `interpolated` position for usable quality flags or the closest available frame when the gap is exceeded, so judge by area, not an exact point.
- These utility cards list up to 12 evenly sampled round references; the evidence total counts all qualifying rounds. The recorded examples omit league sample sizes, so check the aggregate before quoting a league comparison.
- Record the result of every check (match / does not match / cannot tell) here, including the ones that fail.

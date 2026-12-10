// Run with: npm test   (Node's built-in test runner, no extra dependencies)
import assert from "node:assert/strict";
import { test } from "node:test";
import { buildInsights, cellName, compass, heatmapSummary, pct, zScore } from "./insights.ts";
import type { LeagueData, SideBlock, TeamData } from "./types.ts";

const ev = (n: number) => ({ total: n, rounds: [] as [string, string, number][] });

function side(rounds: number, hot: { rounds: number; lgRounds: number; lgTotal: number; aimDeg?: number; aimC?: number }, opRounds = 0): SideBlock {
  return {
    rounds, matches: 4, games: 4, utility: {},
    by_category: {
      smoke: {
        agent: "", casts: hot.rounds, rounds: hot.rounds, cells: [],
        hotspots: [{ ix: 3, iy: 11, rounds: hot.rounds, casts: hot.rounds, league_rounds: hot.lgRounds, league_total: hot.lgTotal,
          aim: hot.aimDeg === undefined ? null : { deg: hot.aimDeg, consistency: hot.aimC ?? 1, n: hot.rounds }, evidence: ev(hot.rounds) }],
      },
    },
    operator: { rounds_with_operator: opRounds, players: [] },
  };
}

const lgSide = (rounds: number): SideBlock => ({ rounds, matches: 10, games: 10, utility: {}, by_category: {}, operator: { rounds_with_operator: 0, players: [] } });

test("cell names read like a spreadsheet", () => {
  assert.equal(cellName(0, 0), "A1");
  assert.equal(cellName(3, 11), "D12");
});

test("heatmap summaries rank displayed cells and include the sample", () => {
  const cells = [
    { ix: 3, iy: 1, count: 4 }, { ix: 1, iy: 0, count: 8 },
    { ix: 0, iy: 2, count: 8 }, { ix: 2, iy: 0, count: 2 },
  ];
  assert.equal(heatmapSummary("Utility on Map A.", cells, 20, "rounds with a cast"),
    "Utility on Map A. Highest shown cells by count: A3: 8/20 rounds with a cast; B1: 8/20 rounds with a cast; D2: 4/20 rounds with a cast.");
  assert.equal(cells[0].ix, 3);
  assert.equal(heatmapSummary("Operator on Map A.", [{ ix: 2, iy: 3, count: 2 }], 5, "tracked first fights"),
    "Operator on Map A. Highest shown cells by count: C4: 2/5 tracked first fights.");
  assert.equal(heatmapSummary("Utility on Map A.", [{ ix: 0, iy: 0, count: 3, league: { count: 7, sample: 40 } }], 20, "rounds with a cast"),
    "Utility on Map A. Highest shown cells by count: A1: 3/20 rounds with a cast (league: 7/40).");
});

test("heatmap summaries explain when no cells are shown", () => {
  assert.equal(heatmapSummary("Utility on Map A.", [], 20, "rounds with a cast"), "Utility on Map A. No coloured cells are shown.");
});

test("compass words", () => {
  assert.equal(compass(0), "east");
  assert.equal(compass(90), "north");
  assert.equal(compass(-90), "south");
  assert.equal(compass(300), "south-east");
});

test("z score is zero at the league rate and grows with sample size", () => {
  assert.ok(Math.abs(zScore(25, 100, 0.25)) < 1e-9);
  assert.ok(zScore(64, 100, 0.25) > zScore(32, 50, 0.25));
});

test("insights are ranked by unusualness, not by raw rate", () => {
  const team: TeamData = {
    name: "T", series: {},
    maps: {
      "Map A": { attack: side(72, { rounds: 46, lgRounds: 90, lgTotal: 360 }) }, // 64% vs 25%
      "Map B": { attack: side(72, { rounds: 60, lgRounds: 270, lgTotal: 360 }) }, // 83% vs 75%: high rate, ordinary
    },
  };
  const league: LeagueData = { "Map A": { attack: lgSide(360) }, "Map B": { attack: lgSide(360) } };
  const res = buildInsights(team, league, { minRounds: 5, minSideRounds: 20 });
  assert.equal(res.length, 2);
  assert.equal(res[0].map, "Map A");
  assert.ok(res[0].z > res[1].z);
  assert.match(res[0].text, /Throws smokes around D12 in 64% of attack rounds on Map A \(n=72\)\. League average: 25%\./);
});

test("low-sample spots and sides are hidden", () => {
  const team: TeamData = { name: "T", series: {}, maps: { "Map A": { attack: side(72, { rounds: 4, lgRounds: 8, lgTotal: 360 }), defense: side(10, { rounds: 9, lgRounds: 20, lgTotal: 360 }) } } };
  const league: LeagueData = { "Map A": { attack: lgSide(360), defense: lgSide(360) } };
  assert.equal(buildInsights(team, league, { minRounds: 5, minSideRounds: 20 }).length, 0);
  assert.equal(buildInsights(team, league, { minRounds: 3, minSideRounds: 20 }).length, 1); // spot with 4 rounds appears at a lower threshold
});

test("spots the team uses less than the league are not headline insights", () => {
  const team: TeamData = { name: "T", series: {}, maps: { "Map A": { attack: side(72, { rounds: 10, lgRounds: 180, lgTotal: 360 }) } } };
  assert.equal(buildInsights(team, { "Map A": { attack: lgSide(360) } }, { minRounds: 5, minSideRounds: 20 }).length, 0);
});

test("aim is mentioned only when it is consistent", () => {
  const mk = (c: number): TeamData => ({ name: "T", series: {}, maps: { "Map A": { attack: side(72, { rounds: 46, lgRounds: 90, lgTotal: 360, aimDeg: 135, aimC: c }) } } });
  const lg: LeagueData = { "Map A": { attack: lgSide(360) } };
  assert.match(buildInsights(mk(0.9), lg, { minRounds: 5, minSideRounds: 20 })[0].text, /usually facing north-west/);
  assert.doesNotMatch(buildInsights(mk(0.3), lg, { minRounds: 5, minSideRounds: 20 })[0].text, /facing/);
});

test("pct rounds", () => assert.equal(pct(0.6449), "64%"));

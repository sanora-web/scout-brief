// Turns the aggregate JSON into plain-English insight cards, ranked by how unusual they are
// compared with the league. Pure functions: no DOM, so they can be tested with `npm test`.
import type { Aim, Evidence, LeagueData, OperatorPlayer, Side, TeamData } from "./types";

export interface Insight {
  id: string;
  kind: "utility" | "operator";
  map: string;
  side: Side;
  category?: string;
  /** hotspot centre, for "show on map" */
  ix?: number;
  iy?: number;
  text: string;
  /** rounds backing the claim / rounds in the sample */
  k: number;
  n: number;
  pTeam: number;
  pLeague: number;
  /** standard errors above the league rate, the sort key */
  z: number;
  lift: number;
  aim?: Aim | null;
  evidence: Evidence;
}

export interface InsightOptions {
  /** ignore spots / patterns backed by fewer rounds than this */
  minRounds: number;
  /** ignore map+side combinations with fewer rounds than this */
  minSideRounds: number;
}

const CATEGORY_VERB: Record<string, string> = {
  placeable: "Puts placeable utility (traps, alarm bots, walls)",
  smoke: "Throws smokes",
  recon: "Uses recon",
  flash: "Throws flashes",
  stall: "Uses stall (reactive) utility",
};

export const pct = (p: number): string => `${Math.round(p * 100)}%`;

/** Spreadsheet-style name for a heatmap cell: column letter + row number, e.g. D12. */
export function cellName(ix: number, iy: number): string {
  return `${String.fromCharCode(65 + ix)}${iy + 1}`;
}

/** Summarise the displayed cells without relying on colour or hover. */
export function heatmapSummary(subject: string, cells: readonly { ix: number; iy: number; count: number; league?: { count: number; sample: number } }[], sample: number, unit: string): string {
  if (!cells.length) return `${subject} No coloured cells are shown.`;
  const top = [...cells].sort((a, b) => b.count - a.count || a.ix - b.ix || a.iy - b.iy).slice(0, 3);
  return `${subject} Highest shown cells by count: ${top.map((c) => `${cellName(c.ix, c.iy)}: ${c.count}/${sample} ${unit}` +
    (c.league ? ` (league: ${c.league.count}/${c.league.sample})` : "")).join("; ")}.`;
}

const COMPASS = ["east", "north-east", "north", "north-west", "west", "south-west", "south", "south-east"];
/** Compass word for a direction in game coordinates (+x east, +y north on the schematic). */
export function compass(deg: number): string {
  return COMPASS[Math.round((((deg % 360) + 360) % 360) / 45) % 8];
}

/** How many standard errors the team's rate sits above the league rate (one-sided). */
export function zScore(k: number, n: number, q: number): number {
  if (n <= 0) return 0;
  const qq = Math.min(0.99, Math.max(0.01, q));
  return (k / n - qq) / Math.sqrt((qq * (1 - qq)) / n);
}

export function buildInsights(team: TeamData, league: LeagueData, opt: InsightOptions): Insight[] {
  const out: Insight[] = [];
  for (const [map, sides] of Object.entries(team.maps)) {
    for (const side of ["attack", "defense"] as Side[]) {
      const b = sides[side];
      if (!b || b.rounds < opt.minSideRounds) continue;
      const lg = league[map]?.[side];

      for (const [cat, verb] of Object.entries(CATEGORY_VERB)) {
        for (const [i, h] of (b.by_category[cat]?.hotspots ?? []).entries()) {
          if (h.rounds < opt.minRounds || !h.league_total) continue;
          const p = h.rounds / b.rounds;
          const q = h.league_rounds / h.league_total;
          if (p <= q) continue;
          const z = zScore(h.rounds, b.rounds, q);
          const facing = h.aim && h.aim.consistency >= 0.6 ? `, usually facing ${compass(h.aim.deg)}` : "";
          out.push({
            id: `u-${map}-${side}-${cat}-${i}`, kind: "utility", map, side, category: cat, ix: h.ix, iy: h.iy,
            text: `${verb} around ${cellName(h.ix, h.iy)} in ${pct(p)} of ${side} rounds on ${map}${facing} (n=${b.rounds}). League average: ${pct(q)}.`,
            k: h.rounds, n: b.rounds, pTeam: p, pLeague: q, z, lift: q > 0 ? p / q : Infinity, aim: h.aim, evidence: h.evidence,
          });
        }
      }

      // how often they have an Operator at all
      const op = b.operator;
      if (lg && lg.rounds && op.rounds_with_operator >= opt.minRounds) {
        const p = op.rounds_with_operator / b.rounds;
        const q = lg.operator.rounds_with_operator / lg.rounds;
        if (p > q) {
          const main = op.players[0];
          out.push({
            id: `o-rate-${map}-${side}`, kind: "operator", map, side,
            text: `Has an Operator in ${pct(p)} of ${side} rounds on ${map} (n=${b.rounds})${main ? `, mostly ${main.name}` : ""}. League average: ${pct(q)}.`,
            k: op.rounds_with_operator, n: b.rounds, pTeam: p, pLeague: q, z: zScore(op.rounds_with_operator, b.rounds, q),
            lift: q > 0 ? p / q : Infinity, evidence: main ? main.evidence.rounds : { total: 0, rounds: [] },
          });
        }
      }

      // when the main Operator player's first fight happens
      const main: OperatorPlayer | undefined = op.players[0];
      if (lg && main && main.engagements >= opt.minRounds) {
        const lgTimes: Record<string, number> = {};
        let lgTotal = 0;
        for (const p of lg.operator.players) for (const [lbl, c] of Object.entries(p.times)) {
          lgTimes[lbl] = (lgTimes[lbl] ?? 0) + c;
          lgTotal += c;
        }
        if (lgTotal > 0) {
          const [label, count] = Object.entries(main.times).sort((a, c) => c[1] - a[1])[0];
          const p = count / main.engagements;
          const q = (lgTimes[label] ?? 0) / lgTotal;
          if (p > q) {
            out.push({
              id: `o-time-${map}-${side}`, kind: "operator", map, side,
              text: `${main.name}'s first Operator fight on ${side} comes in the ${label} window in ${pct(p)} of tracked fights on ${map} (${count}/${main.engagements}). League average: ${pct(q)}.`,
              k: count, n: main.engagements, pTeam: p, pLeague: q, z: zScore(count, main.engagements, q),
              lift: q > 0 ? p / q : Infinity, evidence: main.evidence.by_time[label] ?? { total: 0, rounds: [] },
            });
          }
        }
      }
    }
  }
  return out.sort((a, b) => b.z - a.z);
}

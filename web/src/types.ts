// Mirrors what pipeline/src/scout_brief/aggregate.py writes. See docs/data-model.md.

export type Side = "attack" | "defense";

/** [ix, iy, casts, rounds_with_cast] */
export type UtilCell = [number, number, number, number];

/** [series_id, game_id, round_no] */
export type RoundRef = [string, string, number];

export interface Evidence {
  total: number;
  rounds: RoundRef[];
}

export interface Aim {
  /** direction in game coordinates, degrees counter-clockwise from +x */
  deg: number;
  /** 0..1, how consistently the casts faced the same way */
  consistency: number;
  n: number;
}

export interface Hotspot {
  ix: number;
  iy: number;
  /** distinct rounds with a cast in the 3x3 block around (ix, iy) */
  rounds: number;
  casts: number;
  /** same block, all teams on this map and side */
  league_rounds: number;
  league_total: number;
  aim: Aim | null;
  evidence: Evidence;
}

export interface UtilBlock {
  agent: string;
  casts: number;
  rounds: number;
  cells: UtilCell[];
  hotspots?: Hotspot[];
}

export interface OperatorPlayer {
  player_id: string;
  name: string;
  rounds: number;
  engagements: number;
  times: Record<string, number>;
  /** [ix, iy, count] */
  cells: [number, number, number][];
  evidence: { rounds: Evidence; by_time: Record<string, Evidence> };
}

export interface PredictComponent {
  key: string;
  label: string;
  value: number;
  n: number;
  detail: string;
}

export interface Predictability {
  eligible: boolean;
  reason: string | null;
  score: number | null;
  components: PredictComponent[];
  league_avg?: number;
  rank?: number;
  of?: number;
}

export interface SideBlock {
  rounds: number;
  matches: number;
  games: number;
  utility: Record<string, UtilBlock & { category: string }>;
  by_category: Record<string, UtilBlock>;
  operator: { rounds_with_operator: number; players: OperatorPlayer[] };
  /** team buckets only, absent in league.json */
  predictability?: Predictability;
}

export type MapBlock = Partial<Record<Side, SideBlock>>;

export interface TeamData {
  name: string;
  maps: Record<string, MapBlock>;
  /** human label per series id that appears in an evidence list */
  series: Record<string, string>;
}

export type LeagueData = Record<string, MapBlock>;

export interface TeamIndexEntry {
  id: string;
  name: string;
  rounds: number;
  matches: number;
  is_home: boolean;
}

/** Where each side starts (0..1 of the map bounds) and the quarter turns applied to the map data. */
export interface MapOrientation {
  attack: [number, number];
  defense: [number, number];
  rot: number;
  samples: number;
  separation: number;
}

export interface Index {
  synthetic: boolean;
  generated_at: string;
  source_note: string;
  grid_n: number;
  maps: string[];
  /** absent in the synthetic sample */
  orientation?: Record<string, MapOrientation>;
  time_buckets: string[];
  teams: TeamIndexEntry[];
  gates: { min_side_rounds: number; min_util_casts: number; min_op_rounds: number };
}

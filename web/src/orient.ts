// Per-map turn so that attackers always start at the bottom of the schematic and defenders at the top.
// The pipeline measures where each side's players stand when freeze time ends (index.orientation)
// and picks the number of quarter turns (counter-clockwise). We apply it once, right after loading,
// so every later step (cell names, "facing north", heatmaps, evidence) works in the turned frame.
// This is a presentation choice: the in-game minimap may be rotated differently.
import type { LeagueData, MapBlock, MapOrientation, SideBlock, TeamData } from "./types";

/** (ix, iy) on an n x n grid after k counter-clockwise quarter turns. */
export function rotateCell(ix: number, iy: number, n: number, k: number): [number, number] {
  let x = ix, y = iy;
  for (let i = 0; i < ((k % 4) + 4) % 4; i++) [x, y] = [n - 1 - y, x];
  return [x, y];
}

/** Normalised point (0..1) after k counter-clockwise quarter turns. */
export function rotateNorm(nx: number, ny: number, k: number): [number, number] {
  let x = nx, y = ny;
  for (let i = 0; i < ((k % 4) + 4) % 4; i++) [x, y] = [1 - y, x];
  return [x, y];
}

/** Angle in degrees (counter-clockwise from +x) after k quarter turns, kept in [0, 360). */
export function rotateDeg(deg: number, k: number): number {
  return (((deg + 90 * k) % 360) + 360) % 360;
}

function turnSide(b: SideBlock, n: number, k: number): void {
  const turnBlock = (u: { cells: number[][]; hotspots?: { ix: number; iy: number; aim: { deg: number } | null }[] }) => {
    for (const c of u.cells) [c[0], c[1]] = rotateCell(c[0], c[1], n, k);
    for (const h of u.hotspots ?? []) {
      [h.ix, h.iy] = rotateCell(h.ix, h.iy, n, k);
      if (h.aim) h.aim.deg = rotateDeg(h.aim.deg, k);
    }
  };
  Object.values(b.utility).forEach(turnBlock);
  Object.values(b.by_category).forEach(turnBlock);
  for (const p of b.operator.players) for (const c of p.cells) [c[0], c[1]] = rotateCell(c[0], c[1], n, k);
}

export function orientMaps(maps: Record<string, MapBlock>, orientation: Record<string, MapOrientation> | undefined, n: number): void {
  if (!orientation) return;
  for (const [map, block] of Object.entries(maps)) {
    const k = orientation[map]?.rot ?? 0;
    if (!k) continue;
    for (const side of Object.values(block)) if (side) turnSide(side, n, k);
  }
}

export const orientTeam = (t: TeamData, o: Record<string, MapOrientation> | undefined, n: number): TeamData => (orientMaps(t.maps, o, n), t);
export const orientLeague = (l: LeagueData, o: Record<string, MapOrientation> | undefined, n: number): LeagueData => (orientMaps(l, o, n), l);

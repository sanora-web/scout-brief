import type { Index, LeagueData, TeamData } from "./types";
import { orientLeague, orientTeam } from "./orient";

export interface Dataset {
  base: string;
  index: Index;
  league: LeagueData;
  team(id: string): Promise<TeamData>;
}

async function getJson<T>(url: string): Promise<T> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json() as Promise<T>;
}

/** Real aggregates (data/) win; otherwise fall back to the committed synthetic sample. */
export async function loadDataset(): Promise<Dataset> {
  let base = "data/";
  let index: Index;
  try {
    index = await getJson<Index>(`${base}index.json`);
  } catch {
    base = "sample/";
    index = await getJson<Index>(`${base}index.json`);
  }
  const league = orientLeague(await getJson<LeagueData>(`${base}league.json`), index.orientation, index.grid_n);
  const cache = new Map<string, Promise<TeamData>>();
  return {
    base,
    index,
    league,
    team(id) {
      if (!cache.has(id)) cache.set(id, getJson<TeamData>(`${base}teams/${id}.json`).then((t) => orientTeam(t, index.orientation, index.grid_n)));
      return cache.get(id)!;
    },
  };
}

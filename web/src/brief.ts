import type { Dataset } from "./data";
import { drawHeatmap, heatmapPoint, type HeatCell, type Marker, type Spawn } from "./heatmap";
import { rotateNorm } from "./orient";
import { buildInsights, cellName, compass, heatmapSummary, pct, type Insight } from "./insights";
import type { Evidence, Hotspot, OperatorPlayer, Predictability, Side, SideBlock, TeamData } from "./types";

export type BriefMode = "opponent" | "self";

interface State {
  teamId: string;
  map: string;
  side: Side;
  category: string;
  vsLeague: boolean;
  minRounds: number;
  highlight: { ix: number; iy: number } | null;
  showAll: boolean;
}

const TOP_CARDS = 8;

const el = <K extends keyof HTMLElementTagNameMap>(tag: K, cls = "", text = ""): HTMLElementTagNameMap[K] => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text) e.textContent = text;
  return e;
};

export async function mountBrief(root: HTMLElement, ds: Dataset, mode: BriefMode): Promise<void> {
  const teams = ds.index.teams.filter((t) => (mode === "self" ? t.is_home : !t.is_home));
  root.innerHTML = "";
  if (!teams.length) {
    root.append(el("p", "muted", mode === "self" ? "No home-team data in this dataset." : "No teams in this dataset."));
    return;
  }
  const gates = ds.index.gates;
  // Start on the team with the most rounds, and on that team's best-sampled map and side, so the
  // first screen always shows a populated map instead of an empty state.
  const startTeam = [...teams].sort((a, b) => b.rounds - a.rounds || a.name.localeCompare(b.name))[0];
  const st: State = { teamId: startTeam.id, map: ds.index.maps[0], side: "defense", category: "placeable",
    vsLeague: true, minRounds: 5, highlight: null, showAll: false };
  let explorerPicked = false;

  // ---- top bar -----------------------------------------------------------------
  const bar = el("div", "bar");
  const teamSel = select(teams.map((t) => [t.id, t.name]), st.teamId, (v) => ((st.teamId = v), (st.highlight = null), renderAll()));
  const minR = range(1, 15, st.minRounds, (v) => ((st.minRounds = v), renderAll()));
  const printBtn = el("button", "ghost", "Print / save as PDF");
  printBtn.type = "button";
  printBtn.addEventListener("click", () => window.print());
  bar.append(label(mode === "self" ? "Our team" : "Opponent", teamSel), label("Minimum rounds behind a spot", minR.wrap), printBtn);

  const title = el("h2", "page-title");
  const lead = el("p", "lead");
  const badges = el("div", "badges");
  const predHost = el("section", "block");
  const cardsHost = el("section", "block");
  const explHost = el("section", "block");
  explHost.id = "explorer";
  root.append(bar, title, lead, badges, predHost, cardsHost, explHost);

  // explorer controls are built once so dragging a slider never loses focus
  const exCtl = el("div", "controls");
  const mapSel = select(ds.index.maps.map((m) => [m, m]), st.map, (v) => ((st.map = v), (st.highlight = null), renderExplorer()));
  const sideSeg = segmented([["attack", "Attack"], ["defense", "Defense"]], st.side, (v) => ((st.side = v as Side), (st.highlight = null), renderExplorer()));
  const catSel = select([["placeable", "Placeable"], ["all", "All utility"], ["recon", "Recon"], ["smoke", "Smoke"], ["stall", "Stall"], ["flash", "Flash"]],
    st.category, (v) => ((st.category = v), (st.highlight = null), renderExplorer()));
  const vs = checkbox("Compare with league average", st.vsLeague, (v) => ((st.vsLeague = v), renderExplorer()));
  const sideCtl = el("div", "ctl");
  sideCtl.append(el("span", "ctl-label", "Side"), sideSeg);
  exCtl.append(label("Map", mapSel), sideCtl, label("Utility", catSel), vs);
  const exBody = el("div", "grid");
  explHost.append(el("h3", "", "Explore on the map"), exCtl, exBody);

  let team!: TeamData;
  teamSel.value = st.teamId;

  async function renderAll(): Promise<void> {
    team = await ds.team(st.teamId);
    minR.out.textContent = `${st.minRounds}`;
    const entry = teams.find((t) => t.id === st.teamId)!;
    title.textContent = mode === "self" ? `Self-scouting: ${entry.name}` : `Pre-match brief: ${entry.name}`;
    lead.textContent = mode === "self"
      ? "What an opponent could read about us from the same data, and how repetitive our habits are compared with the league."
      : "What this team does more often than the league, strongest signals first. Every card lists the rounds behind it.";
    badges.innerHTML = "";
    badges.append(badge(`${entry.rounds} rounds in sample`, entry.rounds < gates.min_side_rounds ? "warn" : "ok"),
      badge(`${entry.matches}+ matches`, "plain"),
      badge(`spots need ≥ ${st.minRounds} rounds, sides need ≥ ${gates.min_side_rounds}`, "plain"));
    renderPredictability();
    renderCards();
    if (!explorerPicked || !team.maps[st.map]?.[st.side]) {
      const best = bestSampled(team);
      if (best) {
        st.map = best.map; st.side = best.side;
        if (!hasUtility(team.maps[st.map]?.[st.side], st.category)) st.category = "all";
        mapSel.value = st.map; setSeg(sideSeg, st.side); catSel.value = st.category;
      }
      explorerPicked = true;
    }
    renderExplorer();
  }

  // ---- predictability (self-scouting) ---------------------------------------------
  function renderPredictability(): void {
    predHost.innerHTML = "";
    if (mode !== "self") return;
    predHost.append(el("h3", "", "How readable are we?"),
      el("p", "muted small", `Score 0–100 from how repetitive our utility spots and Operator habits are on each map and side. ` +
        `Higher means easier for an opponent to prepare for. It describes repetition in this sample, it does not predict results. ` +
        `Needs ≥ ${gates.min_side_rounds} rounds and ≥ ${gates.min_util_casts} placeable casts per map and side.`));
    const grid = el("div", "pred-grid");
    for (const map of ds.index.maps) for (const side of ["attack", "defense"] as Side[]) {
      const b = team.maps[map]?.[side];
      if (b?.predictability) grid.append(predCard(map, side, b.predictability, b.rounds));
    }
    predHost.append(grid);
  }

  // ---- headline cards ----------------------------------------------------------------
  function renderCards(): void {
    cardsHost.innerHTML = "";
    const all = buildInsights(team, ds.league, { minRounds: st.minRounds, minSideRounds: gates.min_side_rounds });
    cardsHost.append(el("h3", "", mode === "self" ? "What an opponent could read about us" : "Headline findings"));
    if (!all.length) {
      cardsHost.append(el("p", "muted", "Nothing stands out above the league at this threshold. Lower the minimum rounds, or the sample is too thin."));
      return;
    }
    const shown = st.showAll ? all : all.slice(0, TOP_CARDS);
    const grid = el("div", "cards");
    shown.forEach((ins, i) => grid.append(card(ins, i + 1, team, (x) => {
      st.map = x.map; st.side = x.side; st.category = x.category ?? "all";
      st.highlight = x.ix !== undefined && x.iy !== undefined ? { ix: x.ix, iy: x.iy } : null;
      mapSel.value = st.map;
      setSeg(sideSeg, st.side);
      catSel.value = st.category;
      renderExplorer();
      explHost.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth", block: "start" });
    })));
    cardsHost.append(grid);
    if (all.length > TOP_CARDS) {
      const more = el("button", "ghost", st.showAll ? "Show fewer" : `Show all ${all.length} findings`);
      more.type = "button";
      more.addEventListener("click", () => {
        st.showAll = !st.showAll;
        renderCards();
        cardsHost.querySelector<HTMLButtonElement>("button.ghost")?.focus();
      });
      cardsHost.append(more);
    }
  }

  // ---- explorer --------------------------------------------------------------------
  function renderExplorer(): void {
    exBody.innerHTML = "";
    const left = el("div", "panel");
    const right = el("div", "panel");
    exBody.append(left, right);
    const block: SideBlock | undefined = team.maps[st.map]?.[st.side];
    const lg: SideBlock | undefined = ds.league[st.map]?.[st.side];
    if (!block) {
      left.append(el("p", "muted", `No ${st.side} rounds on ${st.map} in this dataset.`));
      return;
    }
    left.append(sampleBadges(block, gates.min_side_rounds));
    renderUtility(left, block, lg);
    renderOperator(right, block, lg);
  }

  function renderUtility(host: HTMLElement, b: SideBlock, lg: SideBlock | undefined): void {
    host.append(el("h4", "", "Where the utility is thrown from"));
    const util = b.by_category[st.category];
    if (!util) {
      host.append(el("p", "muted", "No casts in this selection."));
      return;
    }
    const lgRounds = new Map<string, number>();
    const lgUtil = lg?.by_category[st.category];
    lgUtil?.cells.forEach(([ix, iy, , r]) => lgRounds.set(`${ix},${iy}`, r));
    const maxRate = Math.max(...util.cells.map((c) => c[3] / b.rounds), 0.0001);
    const cells: HeatCell[] = [];
    const summaryCells: { ix: number; iy: number; count: number; league?: { count: number; sample: number } }[] = [];
    for (const [ix, iy, casts, rounds] of util.cells) {
      if (rounds < st.minRounds) continue;
      const leagueCount = lgRounds.get(`${ix},${iy}`) ?? 0;
      summaryCells.push({ ix, iy, count: rounds,
        league: st.vsLeague && lg?.rounds ? { count: leagueCount, sample: lg.rounds } : undefined });
      const rate = rounds / b.rounds;
      const base = lg?.rounds ? leagueCount / lg.rounds : 0;
      cells.push({ ix, iy, v: st.vsLeague ? Math.max(-1, Math.min(1, (rate - base) / 0.12)) : rate / maxRate,
        label: `${cellName(ix, iy)}: ${rounds}/${b.rounds} rounds (${pct(rate)}), ${casts} casts` + (st.vsLeague ? ` · league ${pct(base)}` : "") });
    }
    const spots = (util.hotspots ?? []).filter((h) => h.rounds >= st.minRounds);
    const markers: Marker[] = spots.map((h, i) => ({
      ix: h.ix, iy: h.iy, text: String(i + 1),
      aimDeg: h.aim && h.aim.consistency >= 0.6 ? h.aim.deg : undefined,
      highlight: !!st.highlight && Math.abs(h.ix - st.highlight.ix) <= 1 && Math.abs(h.iy - st.highlight.iy) <= 1,
    }));
    const canvas = el("canvas");
    const summary = heatmapSummary(`${catSel.selectedOptions[0].textContent} cast locations on ${st.map}, ${st.side}.`,
      summaryCells, b.rounds, "rounds with a cast");
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", summary);
    const summaryText = el("p", "legend muted", summary);
    summaryText.setAttribute("aria-hidden", "true");
    const tip = el("div", "tip");
    const wrap = el("div", "canvas-wrap");
    wrap.append(canvas, tip);
    const hit = drawHeatmap(canvas, cells, { n: ds.index.grid_n, diverging: st.vsLeague, markers, spawns: spawnsFor(st.map) });
    canvas.addEventListener("mousemove", (e) => {
      const r = canvas.getBoundingClientRect();
      const [x, y] = heatmapPoint(e.clientX - r.left, e.clientY - r.top, r.width, r.height, parseFloat(canvas.style.width));
      const c = hit(x, y);
      tip.style.display = c ? "block" : "none";
      if (c) {
        tip.textContent = c.label;
        tip.style.left = `${e.clientX - r.left + 14}px`;
        tip.style.top = `${e.clientY - r.top + 14}px`;
      }
    });
    canvas.addEventListener("mouseleave", () => (tip.style.display = "none"));
    host.append(wrap, summaryText, el("p", "legend muted", (st.vsLeague
      ? "Red: used more than the league average. Blue: less. "
      : "Brighter: more rounds with a cast from that cell. ") +
      "Numbered rings are the strongest spots; an arrow means the casts mostly faced that way. " +
      (spawnsFor(st.map).length ? "North is toward the defenders' spawn, south toward the attackers'. " : "") +
      (spawnsFor(st.map).length ? "ATK and DEF mark where each side's players stand when freeze time ends; the map is turned so attackers start at the bottom, which may differ from the in-game minimap. " : "") +
      "Grid is a schematic square, not the real map layout. GRID gives where a cast started, not where it landed."));
    const ul = el("ol", "spots");
    spots.forEach((h) => ul.append(spotItem(h, b, team)));
    host.append(el("h4", "", "Spots"), ul.children.length ? ul : el("p", "muted", "No spot reaches the minimum rounds."));
  }

  function spawnsFor(map: string): Spawn[] {
    const o = ds.index.orientation?.[map];
    if (!o || o.separation < 0.12) return []; // e.g. Fracture: both sides start on both flanks
    const at = rotateNorm(o.attack[0], o.attack[1], o.rot);
    const de = rotateNorm(o.defense[0], o.defense[1], o.rot);
    return [{ nx: at[0], ny: at[1], text: "ATK", kind: "attack" }, { nx: de[0], ny: de[1], text: "DEF", kind: "defense" }];
  }

  function renderOperator(host: HTMLElement, b: SideBlock, lg: SideBlock | undefined): void {
    host.append(el("h4", "", "Operator"));
    const op = b.operator;
    host.append(el("p", "", `Has an Operator in ${op.rounds_with_operator}/${b.rounds} rounds (${pct(op.rounds_with_operator / Math.max(b.rounds, 1))}). ` +
      `League average: ${lg ? pct(lg.operator.rounds_with_operator / Math.max(lg.rounds, 1)) : "–"}.`));
    if (!op.players.length) {
      host.append(el("p", "muted", "No Operator rounds recorded."));
      return;
    }
    const p: OperatorPlayer = op.players[0];
    host.append(el("p", "", `Main Operator player: ${p.name}, ${p.rounds} rounds, first fight tracked in ${p.engagements}.`));
    const bars = el("div", "bars");
    const max = Math.max(...Object.values(p.times), 1);
    for (const lbl of ds.index.time_buckets) {
      const n = p.times[lbl] ?? 0;
      const row = el("div", "bar-row");
      const fill = el("div", "bar-fill");
      fill.style.width = `${(100 * n) / max}%`;
      const track = el("div", "bar-track");
      track.append(fill);
      row.append(el("span", "bar-label", lbl), track, el("span", "bar-num", `${n}/${p.engagements}`));
      bars.append(row);
    }
    host.append(el("h5", "", "When the first fight happens"), bars);
    const peak = Math.max(...p.cells.map((c) => c[2]), 1);
    const cells: HeatCell[] = p.cells.map(([ix, iy, n]) => ({ ix, iy, v: n / peak, label: `${cellName(ix, iy)}: ${n}/${p.engagements} first fights` }));
    const canvas = el("canvas", "small");
    const summary = heatmapSummary(`${p.name}'s Operator first-fight locations on ${st.map}, ${st.side}.`,
      p.cells.map(([ix, iy, count]) => ({ ix, iy, count })), p.engagements, "tracked first fights");
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", summary);
    const summaryText = el("p", "legend muted", summary);
    summaryText.setAttribute("aria-hidden", "true");
    drawHeatmap(canvas, cells, { n: ds.index.grid_n, size: 300, spawns: spawnsFor(st.map) });
    host.append(el("h5", "", "Where it happens"), canvas, summaryText);
    host.append(evidenceBlock(`Rounds with ${p.name} on the Operator`, p.evidence.rounds, team, st.map));
  }

  await renderAll();
}

// ---- cards -------------------------------------------------------------------------
function strength(z: number): [string, string] {
  if (z >= 5) return ["Strong signal", "strong"];
  if (z >= 3) return ["Clear signal", "clear"];
  return ["Weak signal", "weak"];
}

function card(ins: Insight, rank: number, team: TeamData, onShow: (i: Insight) => void): HTMLElement {
  const [sLabel, sCls] = strength(ins.z);
  const c = el("article", `card ${ins.kind}`);
  const head = el("div", "card-head");
  head.append(el("span", "rank", String(rank)),
    el("span", "tag", `${ins.kind === "operator" ? "Operator" : cap(ins.category ?? "utility")} · ${ins.map} · ${ins.side}`),
    el("span", `strength ${sCls}`, sLabel));
  c.append(head, el("p", "card-text", ins.text));
  const meta = el("div", "badges");
  meta.append(badge(`${ins.k}/${ins.n} rounds`, "plain"),
    badge(Number.isFinite(ins.lift) ? `${ins.lift.toFixed(1)}× league` : "league never", "plain"));
  c.append(meta);
  const show = el("button", "link", "Show on map ↓");
  show.type = "button";
  show.setAttribute("aria-label", `Show finding ${rank} for ${ins.map}, ${ins.side} on map`);
  show.addEventListener("click", () => onShow(ins));
  c.append(show, evidenceBlock("Evidence", ins.evidence, team, ins.map));
  return c;
}

function evidenceBlock(title: string, ev: Evidence, team: TeamData, map: string): HTMLElement {
  const d = el("details", "evidence");
  const shownN = ev.rounds.length;
  d.append(el("summary", "", `${title}: ${shownN < ev.total ? `${shownN} of ${ev.total}` : ev.total} round${ev.total === 1 ? "" : "s"}`));
  const ul = el("ul");
  for (const [sid, gid, rno] of ev.rounds) {
    const li = el("li");
    li.append(el("strong", "", `Round ${rno}`), document.createTextNode(` · ${map} · ${team.series[sid] ?? `series ${sid}`} `),
      el("span", "muted small", `(series ${sid}, game ${gid})`));
    ul.append(li);
  }
  d.append(ul);
  if (shownN < ev.total) d.append(el("p", "muted small", `Evenly spread sample of ${shownN}; the claim counts all ${ev.total}.`));
  return d;
}

function spotItem(h: Hotspot, b: SideBlock, team: TeamData): HTMLElement {
  const li = el("li");
  const q = h.league_total ? ` League: ${pct(h.league_rounds / h.league_total)}.` : "";
  const facing = h.aim && h.aim.consistency >= 0.6 ? ` Usually facing ${compass(h.aim.deg)}.` : "";
  li.append(el("span", "", `Around ${cellName(h.ix, h.iy)}: ${h.rounds}/${b.rounds} rounds (${pct(h.rounds / b.rounds)}), ${h.casts} casts.${q}${facing}`),
    evidenceBlock("Evidence", h.evidence, team, ""));
  return li;
}

// ---- predictability card ---------------------------------------------------------------
function predCard(map: string, side: Side, p: Predictability, rounds: number): HTMLElement {
  const c = el("div", "pred");
  c.append(el("div", "pred-title", `${map} · ${side}`));
  if (!p.eligible || p.score === null) {
    c.append(el("p", "muted", `Not enough data for a score: ${p.reason}.`), badge(`${rounds} rounds`, "warn"));
    return c;
  }
  const meter = el("div", "meter");
  const fill = el("div", "meter-fill");
  fill.style.width = `${p.score}%`;
  meter.append(fill);
  if (p.league_avg !== undefined) {
    const tick = el("div", "meter-tick");
    tick.style.left = `${p.league_avg}%`;
    tick.title = `league average ${p.league_avg}`;
    meter.append(tick);
  }
  c.append(el("div", "score", `${Math.round(p.score)}`), meter);
  const rank = p.rank && p.of ? ` Rank ${p.rank} of ${p.of} teams (1 = most readable).` : "";
  c.append(el("p", "small", `League average ${p.league_avg ?? "–"}.${rank} Based on ${p.components.length} of 5 signals, ${rounds} rounds.`));
  const ul = el("ul", "comps");
  for (const k of p.components) {
    const li = el("li");
    const track = el("div", "bar-track");
    const f = el("div", "bar-fill");
    f.style.width = `${Math.round(k.value * 100)}%`;
    track.append(f);
    li.append(el("span", "comp-label", k.label), track, el("span", "comp-detail muted small", k.detail));
    ul.append(li);
  }
  c.append(ul);
  return c;
}

/** The map/side where this team has the most rounds (only sides that have some placeable/utility data are preferred). */
function bestSampled(team: TeamData): { map: string; side: Side } | null {
  let best: { map: string; side: Side; rounds: number } | null = null;
  for (const [map, block] of Object.entries(team.maps)) for (const side of ["attack", "defense"] as Side[]) {
    const b = block[side];
    if (!b || b.rounds <= 0) continue;
    if (!best || b.rounds > best.rounds) best = { map, side, rounds: b.rounds };
  }
  return best && { map: best.map, side: best.side };
}

function hasUtility(b: SideBlock | undefined, category: string): boolean {
  return !!b && (b.by_category[category]?.cells.length ?? 0) > 0;
}

// ---- tiny DOM helpers -----------------------------------------------------------------
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

function sampleBadges(b: SideBlock, minSide: number): HTMLElement {
  const w = el("div", "badges");
  w.append(badge(`${b.rounds} rounds`, b.rounds < minSide ? "warn" : "ok"), badge(`${b.matches} matches`, b.matches < 3 ? "warn" : "ok"));
  if (b.rounds < minSide) w.append(badge("low sample, treat as hints", "warn"));
  return w;
}
function badge(text: string, kind: "ok" | "warn" | "plain"): HTMLElement {
  return el("span", `badge ${kind}`, text);
}
function label(text: string, child: HTMLElement): HTMLElement {
  const l = el("label", "ctl");
  l.append(el("span", "ctl-label", text), child);
  return l;
}
function select(opts: [string, string][], value: string, on: (v: string) => void): HTMLSelectElement {
  const s = el("select");
  for (const [v, t] of opts) s.append(new Option(t, v, false, v === value));
  s.addEventListener("change", () => on(s.value));
  return s;
}
function segmented(opts: [string, string][], value: string, on: (v: string) => void): HTMLElement {
  const g = el("div", "seg");
  g.setAttribute("role", "group");
  g.setAttribute("aria-label", "Side");
  for (const [v, t] of opts) {
    const b = el("button", v === value ? "on" : "", t);
    b.type = "button";
    b.dataset.v = v;
    b.setAttribute("aria-pressed", String(v === value));
    b.addEventListener("click", () => {
      setSeg(g, v);
      on(v);
    });
    g.append(b);
  }
  return g;
}
function setSeg(g: HTMLElement, v: string): void {
  g.querySelectorAll("button").forEach((b) => {
    const selected = b.dataset.v === v;
    b.classList.toggle("on", selected);
    b.setAttribute("aria-pressed", String(selected));
  });
}
function checkbox(text: string, value: boolean, on: (v: boolean) => void): HTMLElement {
  const l = el("label", "ctl check");
  const c = el("input");
  c.type = "checkbox";
  c.checked = value;
  c.addEventListener("change", () => on(c.checked));
  l.append(c, el("span", "", text));
  return l;
}
function range(min: number, max: number, value: number, on: (v: number) => void) {
  const wrap = el("div", "range");
  const input = el("input");
  input.type = "range";
  input.min = String(min);
  input.max = String(max);
  input.value = String(value);
  const out = el("span", "range-out");
  input.addEventListener("input", () => on(Number(input.value)));
  wrap.append(input, out);
  return { wrap, out };
}

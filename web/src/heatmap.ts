// Canvas heatmap over a plain schematic square. Deliberately NOT the real map art
// (third-party artwork); coordinates are normalised to the playable bounds.

export interface HeatCell {
  ix: number;
  iy: number;
  /** 0..1 intensity for sequential mode, -1..1 for diverging mode */
  v: number;
  label: string;
}

export interface Marker {
  ix: number;
  iy: number;
  text: string;
  /** aim direction in game coordinates (degrees, counter-clockwise from +x) */
  aimDeg?: number;
  highlight?: boolean;
}

export interface Spawn {
  /** position as 0..1 of the (already turned) map, y up */
  nx: number;
  ny: number;
  text: string;
  kind: "attack" | "defense";
}

export interface HeatOptions {
  spawns?: Spawn[];
  n: number;
  diverging?: boolean;
  /** game y grows "up"; canvas y grows down. A10 in docs/data-model.md: confirm on real data. */
  flipY?: boolean;
  markers?: Marker[];
  size?: number;
}

const GUTTER = 22;

/** Translate pointer coordinates when the canvas is scaled to fit its container. */
export function heatmapPoint(x: number, y: number, width: number, height: number, size: number): [number, number] {
  return [x * size / width, y * size / height];
}

export function drawHeatmap(canvas: HTMLCanvasElement, cells: HeatCell[], opt: HeatOptions): (px: number, py: number) => HeatCell | undefined {
  const size = opt.size ?? 520;
  const total = size + GUTTER;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = total * dpr;
  canvas.height = total * dpr;
  canvas.style.width = `${total}px`;
  canvas.style.height = `${total}px`;
  const ctx = canvas.getContext("2d")!;
  ctx.scale(dpr, dpr);
  const cw = size / opt.n;
  const flip = opt.flipY ?? true;
  const X0 = GUTTER; // plot origin (left gutter holds row numbers)
  const yOf = (iy: number) => (flip ? opt.n - 1 - iy : iy) * cw;

  ctx.fillStyle = "#0f1318";
  ctx.fillRect(0, 0, total, total);
  ctx.save();
  ctx.translate(X0, 0);
  ctx.fillStyle = "#12161c";
  ctx.fillRect(0, 0, size, size);
  ctx.strokeStyle = "#1c232d";
  ctx.lineWidth = 1;
  for (let i = 0; i <= opt.n; i++) {
    ctx.beginPath();
    ctx.moveTo(i * cw, 0);
    ctx.lineTo(i * cw, size);
    ctx.moveTo(0, i * cw);
    ctx.lineTo(size, i * cw);
    ctx.stroke();
  }
  for (const c of cells) {
    ctx.fillStyle = opt.diverging ? diverging(c.v) : sequential(c.v);
    ctx.fillRect(c.ix * cw + 0.5, yOf(c.iy) + 0.5, cw - 1, cw - 1);
  }
  for (const sp of opt.spawns ?? []) drawSpawn(ctx, sp, size, flip);
  for (const m of opt.markers ?? []) drawMarker(ctx, m, cw, yOf(m.iy), flip);
  ctx.strokeStyle = "#3a4452";
  ctx.strokeRect(0.5, 0.5, size - 1, size - 1);
  ctx.restore();

  // axis labels: letters across the bottom, numbers down the left
  ctx.fillStyle = "#a6b2c2";
  ctx.font = "12px system-ui, sans-serif";
  ctx.textAlign = "center";
  for (let i = 0; i < opt.n; i++) ctx.fillText(String.fromCharCode(65 + i), X0 + (i + 0.5) * cw, size + 14);
  ctx.textAlign = "right";
  for (let iy = 0; iy < opt.n; iy++) ctx.fillText(String(iy + 1), X0 - 5, yOf(iy) + cw / 2 + 3);

  const byKey = new Map(cells.map((c) => [`${c.ix},${c.iy}`, c]));
  return (px, py) => {
    const ix = Math.floor((px - X0) / cw);
    const rawY = Math.floor(py / cw);
    const iy = flip ? opt.n - 1 - rawY : rawY;
    return byKey.get(`${ix},${iy}`);
  };
}

function drawSpawn(ctx: CanvasRenderingContext2D, sp: Spawn, size: number, flip: boolean): void {
  const cx = sp.nx * size;
  const cy = (flip ? 1 - sp.ny : sp.ny) * size;
  const w = 34, h = 16;
  ctx.fillStyle = sp.kind === "attack" ? "rgba(255,120,90,0.9)" : "rgba(90,170,255,0.9)";
  ctx.beginPath();
  ctx.roundRect(cx - w / 2, cy - h / 2, w, h, 4);
  ctx.fill();
  ctx.fillStyle = "#0b0e12";
  ctx.font = "bold 12px system-ui, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(sp.text, cx, cy + 3.5);
}

function drawMarker(ctx: CanvasRenderingContext2D, m: Marker, cw: number, top: number, flip: boolean): void {
  const cx = (m.ix + 0.5) * cw;
  const cy = top + cw / 2;
  const r = cw * 1.6;
  ctx.lineWidth = m.highlight ? 3 : 2;
  ctx.strokeStyle = m.highlight ? "#ffd166" : "#ffffff";
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  ctx.stroke();
  if (m.aimDeg !== undefined) {
    const a = (m.aimDeg * Math.PI) / 180;
    const dx = Math.cos(a);
    const dy = flip ? -Math.sin(a) : Math.sin(a);
    const x1 = cx + dx * (r + cw * 1.4);
    const y1 = cy + dy * (r + cw * 1.4);
    ctx.beginPath();
    ctx.moveTo(cx + dx * r, cy + dy * r);
    ctx.lineTo(x1, y1);
    ctx.stroke();
    ctx.beginPath(); // arrow head
    ctx.moveTo(x1, y1);
    ctx.lineTo(x1 - dx * 8 + dy * 5, y1 - dy * 8 - dx * 5);
    ctx.lineTo(x1 - dx * 8 - dy * 5, y1 - dy * 8 + dx * 5);
    ctx.closePath();
    ctx.fillStyle = ctx.strokeStyle;
    ctx.fill();
  }
  ctx.fillStyle = "#ffffff";
  ctx.font = "bold 13px system-ui, sans-serif";
  ctx.textAlign = "center";
  ctx.fillText(m.text, cx, cy - r - 5);
}

function sequential(v: number): string {
  // deep indigo -> magenta -> orange -> pale yellow, alpha rises with intensity
  const t = Math.max(0, Math.min(1, v));
  const stops: [number, number, number][] = [[40, 30, 110], [160, 40, 140], [240, 110, 60], [255, 230, 140]];
  const k = t * (stops.length - 1);
  const i = Math.min(Math.floor(k), stops.length - 2);
  const f = k - i;
  const c = stops[i].map((a, n) => Math.round(a + (stops[i + 1][n] - a) * f));
  return `rgba(${c[0]}, ${c[1]}, ${c[2]}, ${0.45 + t * 0.55})`;
}

function diverging(v: number): string {
  const t = Math.max(-1, Math.min(1, v));
  return t >= 0 ? `hsla(8, 85%, 55%, ${0.2 + t * 0.8})` : `hsla(205, 80%, 55%, ${0.2 + -t * 0.8})`;
}

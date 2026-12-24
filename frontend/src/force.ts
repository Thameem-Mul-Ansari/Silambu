/** A small force layout: every node pushes the others away, every link pulls its two ends together. */
export type Spot = { x: number; y: number };

export function layout(ids: string[], links: [string, string][]): Map<string, Spot> {
  const n = ids.length, at = new Map(ids.map((id, i) => [id, i])), x = new Float64Array(n), y = new Float64Array(n), dx = new Float64Array(n), dy = new Float64Array(n), degree = new Float64Array(n);
  const pairs = links.flatMap(([a, b]) => { const i = at.get(a), j = at.get(b); return i === undefined || j === undefined ? [] : [[i, j]]; });
  pairs.forEach(([i, j]) => { degree[i]++; degree[j]++; });
  // The sunflower start is the same every time, so the picture does not change between visits.
  for (let i = 0; i < n; i++) { const r = 34 * Math.sqrt(i + 0.5), t = i * 2.39996; x[i] = r * Math.cos(t); y[i] = r * Math.sin(t); }
  const rounds = n > 250 ? 160 : 360, ideal = 96;
  for (let step = 0; step < rounds; step++) {
    dx.fill(0); dy.fill(0);
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      const a = x[i] - x[j], b = y[i] - y[j], d2 = Math.max(a * a + b * b, 25);
      if (d2 > 260 * 260) continue; // groups that share nothing may sit next to each other
      const f = (ideal * ideal * 0.9) / d2;
      dx[i] += a * f; dy[i] += b * f; dx[j] -= a * f; dy[j] -= b * f;
    }
    for (const [i, j] of pairs) {
      const a = x[i] - x[j], b = y[i] - y[j], d = Math.hypot(a, b) || 1, f = d / ideal / Math.sqrt(Math.min(degree[i], degree[j]) || 1);
      dx[i] -= a * f; dy[i] -= b * f; dx[j] += a * f; dy[j] += b * f;
    }
    const heat = 34 * (1 - step / rounds) + 0.5;
    for (let i = 0; i < n; i++) {
      dx[i] -= x[i] * 0.07; dy[i] -= y[i] * 0.09;
      const d = Math.hypot(dx[i], dy[i]) || 1, m = Math.min(d, heat);
      x[i] += (dx[i] / d) * m; y[i] += (dy[i] / d) * m;
    }
    // Labels are wide and flat, so two items that are too close move apart up and down, or sideways when that is shorter.
    if (step > rounds * 0.6) for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      const a = x[i] - x[j], b = y[i] - y[j], w = 128 - Math.abs(a), h = 62 - Math.abs(b);
      if (w <= 0 || h <= 0) continue;
      if (h < w) { const m = (b < 0 ? -h : h) / 2; y[i] += m; y[j] -= m; } else { const m = (a < 0 ? -w : w) / 2; x[i] += m; x[j] -= m; }
    }
  }
  return new Map(ids.map((id, i) => [id, { x: x[i], y: y[i] }]));
}

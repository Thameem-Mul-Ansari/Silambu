/* Lays out scam networks as a street map. A payment ID is a street, and a website that collects money through it is a building on that street. */

/** Splits sites into streets by payment ID, and shares the websites that are expected but not found between them. */
export function streetsOf<T extends { upi: string[] }>(sites: T[], hidden: number): { upi: string; lots: (T | null)[] }[] {
  const by = new Map<string, T[]>();
  for (const s of sites) by.set(s.upi[0] ?? "", [...(by.get(s.upi[0] ?? "") ?? []), s]);
  const rows = [...by].map(([upi, own]) => ({ upi, own, extra: 0 })).sort((a, b) => Number(!a.upi) - Number(!b.upi) || b.own.length - a.own.length);
  if (rows.length) for (let i = 0; i < Math.min(hidden, 24); i++) rows.reduce((a, b) => (b.own.length / (b.extra + 1) > a.own.length / (a.extra + 1) ? b : a)).extra++;
  return rows.map((r) => ({ upi: r.upi, lots: [...r.own, ...Array<null>(r.extra).fill(null)] }));
}

export type CityGroup<T> = { id: number; name: string; note: string; hidden: number; sites: T[] };
export type Lot<T> = { x: number; y: number; road: number; site: T | null; group: number };
export type Street = { name: string; y: number; from: number; to: number; side: number };
export type Point = { x: number; y: number };
export type City<T> = {
  lots: Lot<T>[]; streets: Street[]; areas: { x: number; y: number; w: number; h: number }[]; names: { id: number; name: string; note: string; at: Point; side: number; up: number }[];
  parks: { x: number; y: number; name: string; id: number }[]; river: number | null; top: number; bottom: number; box: { x: number; y: number; w: number; h: number };
};

export const LOT = { w: 44, h: 40 };
const PITCH = 54, STREET = 136, LABEL = 96, RIVER = 96, TILT = (-9 * Math.PI) / 180;
export const TILT_DEG = -9;
/** Map position to screen position: the whole map is tilted a little around its origin. */
export const turn = (x: number, y: number): Point => ({ x: x * Math.cos(TILT) - y * Math.sin(TILT), y: x * Math.sin(TILT) + y * Math.cos(TILT) });
/** Rough width of a label in Anek Tamil. */
const wide = (text: string, size: number) => text.length * size * 0.53;

export function buildCity<T extends { id: number; upi: string[] }>(groups: CityGroup<T>[], genuine: { id: number; domain: string }[]): City<T> {
  const c: City<T> = { lots: [], streets: [], areas: [], names: [], parks: [], river: null, top: 0, bottom: 0, box: { x: 0, y: 0, w: 1, h: 1 } };
  const free: { side: number; x: number; y: number }[] = [], corners: Point[] = [];
  let y = 0;
  for (let row = 0; row * 2 < groups.length; row++) {
    let height = 0;
    groups.slice(row * 2, row * 2 + 2).forEach((g, k) => {
      const side = k ? 1 : -1, streets = streetsOf(g.sites, g.hidden), top = y + LABEL, note = wide(g.name, 22);
      let most = 1, reach = 0;
      streets.forEach((s, i) => {
        const road = top + 62 + i * STREET, cols = Math.max(1, Math.ceil(s.lots.length / 2)), end = 26 + cols * PITCH, label = s.upi || "No payment ID seen";
        most = Math.max(most, cols);
        reach = Math.max(reach, end + wide(label, 17.5) + 24);
        c.streets.push({ name: label, y: road, from: side * end, to: side * (end + wide(label, 17.5) + 24), side });
        // The first website on a street gets the plot nearest to the main road.
        s.lots.forEach((site, n) => { const col = Math.floor(n / 2); c.lots.push({ x: side < 0 ? -(26 + col * PITCH + LOT.w) : 26 + col * PITCH, y: n % 2 ? road + 18 : road - 18 - LOT.h, road, site, group: g.id }); });
      });
      free.push({ side, x: 110 + most * PITCH, y: top + 86 }); // between the first two streets, beyond the last building
      const w = most * PITCH + 6, h = streets.length * STREET - 8;
      c.areas.push({ x: side < 0 ? -(18 + w) : 18, y: top, w, h });
      // The label is level, but the ground below it is tilted, so a label on the right needs more room.
      c.names.push({ id: g.id, name: g.name, note: g.note, side, at: turn(side * 38, top), up: side < 0 ? 18 : 18 + note * 0.16 });
      height = Math.max(height, LABEL + h);
      corners.push(turn(side * 38, y + 26), turn(side * (38 + note), y + 40), turn(side * reach, top + 40), turn(side * reach, top + h), turn(0, top + h));
    });
    y += height;
    if (!row) { c.river = y + 14; y += RIVER; }
  }
  // Genuine websites are parks, on free ground beside the streets.
  genuine.slice(0, free.length).forEach((g, i) => { const s = free[i]; c.parks.push({ x: s.side < 0 ? -(s.x + 128) : s.x, y: s.y, name: g.domain, id: g.id }); });
  c.top = -700; c.bottom = y + 700;
  if (!corners.length) corners.push(turn(-300, 0), turn(300, 400));
  const xs = corners.map((p) => p.x), ys = corners.map((p) => p.y), left = Math.min(...xs), up = Math.min(...ys);
  c.box = { x: left, y: up, w: Math.max(...xs) - left, h: Math.max(...ys) - up };
  return c;
}

/** The three visible faces of a building. It is taller when more people complained. */
export function block(x: number, y: number, reports: number, grown = 1) {
  const h = (5 + Math.min(reports, 7) * 4) * grown, a = x + 7, b = x + 38, t = y + 7, u = y + 34, dx = -h * 0.45;
  return { h, south: `M${a} ${u}H${b}L${b + dx} ${u - h}H${a + dx}Z`, east: `M${b} ${u}V${t}L${b + dx} ${t - h}V${u - h}Z`, roof: `M${a + dx} ${t - h}H${b + dx}V${u - h}H${a + dx}Z` };
}

/** A patrol route along the roads: down the main road, into a street, and back. */
export const routeOf = (stops: { x: number; road: number }[], top: number) => stops.reduce((d, s, i) => `${d}V${s.road}H${s.x}${i < stops.length - 1 ? "H0" : ""}`, `M0 ${top}`);

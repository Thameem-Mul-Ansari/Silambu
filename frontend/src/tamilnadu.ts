/** Tamil Nadu for the radar: a simplified outline and the headquarters of each district, as [longitude, latitude]. */
const OUTLINE: [number, number][] = [
  [80.33, 13.45], [80.3, 13.08], [80.25, 12.75], [80.19, 12.55], [80.02, 12.25], [79.86, 11.95], [79.78, 11.7], [79.83, 11.35], [79.86, 11], [79.85, 10.6], [79.86, 10.29], [79.55, 10.32], [79.27, 10.2], [79.22, 9.97], [78.98, 9.72],
  [78.95, 9.45], [79.15, 9.29], [79.45, 9.16], [79.1, 9.24], [78.7, 9.2], [78.4, 9.08], [78.2, 8.9], [78.2, 8.7], [78.13, 8.48], [78.03, 8.33], [77.75, 8.15], [77.55, 8.07], [77.25, 8.15], [77.1, 8.3], [77.22, 8.55], [77.2, 8.85], [77.18, 9.05],
  [77.32, 9.4], [77.38, 9.55], [77.2, 9.65], [77.15, 9.95], [77.25, 10.2], [76.95, 10.25], [76.82, 10.32], [76.85, 10.7], [76.72, 11], [76.7, 11.15], [76.45, 11.2], [76.25, 11.5], [76.4, 11.62], [76.85, 11.6], [77.05, 11.75], [77.45, 11.78],
  [77.72, 12.1], [77.5, 12.25], [77.6, 12.4], [77.75, 12.7], [78, 12.82], [78.25, 12.85], [78.45, 12.65], [78.65, 12.95], [78.9, 13.07], [79.2, 13.12], [79.45, 13.3], [79.75, 13.3], [79.95, 13.45], [80.05, 13.53],
];
const PLACES: Record<string, [number, number]> = {
  ariyalur: [79.08, 11.14], chengalpattu: [79.98, 12.69], chennai: [80.27, 13.08], coimbatore: [76.96, 11.02], cuddalore: [79.77, 11.75], dharmapuri: [78.16, 12.13], dindigul: [77.98, 10.37], erode: [77.72, 11.34], kallakurichi: [78.96, 11.74],
  kancheepuram: [79.7, 12.83], kanniyakumari: [77.41, 8.18], karur: [78.08, 10.96], krishnagiri: [78.21, 12.52], madurai: [78.12, 9.93], mayiladuthurai: [79.65, 11.1], nagapattinam: [79.84, 10.77], namakkal: [78.17, 11.22], nilgiris: [76.7, 11.41],
  perambalur: [78.88, 11.23], pudukkottai: [78.82, 10.38], ramanathapuram: [78.83, 9.37], ranipet: [79.33, 12.93], salem: [78.15, 11.66], sivaganga: [78.48, 9.84], tenkasi: [77.31, 8.96], thanjavur: [79.14, 10.79], theni: [77.48, 10.01],
  thoothukudi: [78.13, 8.76], tiruchirappalli: [78.7, 10.79], tirunelveli: [77.76, 8.71], tirupathur: [78.57, 12.5], tiruppur: [77.34, 11.11], tiruvallur: [79.91, 13.14], tiruvannamalai: [79.07, 12.23], tiruvarur: [79.64, 10.77], vellore: [79.13, 12.92],
  viluppuram: [79.49, 11.94], virudhunagar: [77.96, 9.58],
};
const OTHER: Record<string, string> = { trichy: "tiruchirappalli", tiruchy: "tiruchirappalli", tuticorin: "thoothukudi", kanyakumari: "kanniyakumari", kanchipuram: "kancheepuram", "the nilgiris": "nilgiris", villupuram: "viluppuram", thiruvallur: "tiruvallur", thiruvarur: "tiruvarur", tirupattur: "tirupathur", tanjore: "thanjavur", sivagangai: "sivaganga" };

export const SIZE = { w: 470, h: 590 };
const flat = ([lon, lat]: [number, number]) => ({ x: (lon - 76) * 98, y: (13.75 - lat) * 100 });
export const outline = OUTLINE.map((p) => { const { x, y } = flat(p); return `${x.toFixed(1)},${y.toFixed(1)}`; }).join(" ");
export const allPlaces = Object.values(PLACES).map(flat);
export const place = (district: string) => { const k = district.trim().toLowerCase().replace(/ (district|city)$/, ""), p = PLACES[OTHER[k] ?? k]; return p ? flat(p) : null; };

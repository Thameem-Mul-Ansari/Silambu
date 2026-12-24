import type { Level } from "./api";

/** Dark enough to read as text on white. */
export const LEVEL: Record<Level, string> = { Critical: "#c2281d", High: "#b35309", Medium: "#876200", Low: "#1c6640" };
/** Roof, front and side of a building on the map. */
export const FILL: Record<Level, [string, string, string]> = { Critical: ["#dc3f33", "#9d241b", "#b8301f"], High: ["#f28c28", "#a95608", "#c96a12"], Medium: ["#f6cb45", "#a98313", "#c89d1f"], Low: ["#7fb98a", "#3d7a4a", "#559763"] };

/** The brand mark: an anklet opened to show what is inside. */
export const Mark = ({ size = 28 }: { size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true"><rect width="64" height="64" rx="12" fill="#ffd84d" /><g fill="none" stroke="#16202e" strokeWidth={5.5} strokeLinecap="round"><path d="M28 13A19.500 19.500 0 0 0 28 51" /><path d="M36 13A19.500 19.500 0 0 1 36 51" /></g><circle cx="32" cy="32" r="5.500" fill="#dc3f33" /></svg>
);

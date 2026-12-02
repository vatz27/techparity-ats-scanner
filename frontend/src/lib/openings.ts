/** Job openings helpers (job-seeker side). Pure functions only, so they are easy to test. */
import type { Opening, ResumeChoice } from "./openingTypes";

/** What the server sends as the company when the employer hides it. */
export const CONFIDENTIAL_COMPANY = "Confidential company";

export const isConfidential = (o: Pick<Opening, "company">) => o.company === CONFIDENTIAL_COMPANY;

/** "?q=…&location=…" with the blank filters left out. */
export function openingsQuery(q: string, location: string): string {
  const params = new URLSearchParams();
  if (q.trim()) params.set("q", q.trim());
  if (location.trim()) params.set("location", location.trim());
  const query = params.toString();
  return query ? `?${query}` : "";
}

/** "Chennai, India", or the country alone. */
export const openingLocation = (o: Pick<Opening, "city" | "country">) => (o.city?.trim() ? `${o.city.trim()}, ${o.country}` : o.country);

/** The match chip: "72% · Good match", in the job search's bands (80 / 65 / 45); null without a resume. */
export type MatchTone = "success" | "primary" | "warning" | "neutral";

export function matchChip(match: number | null): { text: string; tone: MatchTone } | null {
  if (match === null) return null;
  // The colour follows the word, so a "Fair match" is always amber.
  if (match >= 80) return { text: `${match}% · Excellent match`, tone: "success" };
  if (match >= 65) return { text: `${match}% · Good match`, tone: "primary" };
  if (match >= 45) return { text: `${match}% · Fair match`, tone: "warning" };
  return { text: `${match}% · Low match`, tone: "neutral" };
}

/** What the Apply box shows: already applied, no resume to send yet, or ready to apply. */
export type ApplyState = "applied" | "no-resume" | "ready";

export function applyState(o: Pick<Opening, "applied">, resumes: ResumeChoice[]): ApplyState {
  if (o.applied) return "applied";
  return resumes.length ? "ready" : "no-resume";
}

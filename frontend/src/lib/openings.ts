/** Job openings helpers (job-seeker side). Pure functions only, so they are easy to test. */
import type { ApplicationJobStatus, Opening, ResumeChoice } from "./openingTypes";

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
export function matchChip(match: number | null): { text: string; cls: string } | null {
  if (match === null) return null;
  const word = match >= 80 ? "Excellent" : match >= 65 ? "Good" : match >= 45 ? "Fair" : "Low";
  const cls = match >= 80 ? "b-good" : match >= 65 ? "b-indigo" : match >= 50 ? "b-fair" : "";
  return { text: `${match}% · ${word} match`, cls };
}

/** What the Apply box shows: already applied, no resume to send yet, or ready to apply. */
export type ApplyState = "applied" | "no-resume" | "ready";

export function applyState(o: Pick<Opening, "applied">, resumes: ResumeChoice[]): ApplyState {
  if (o.applied) return "applied";
  return resumes.length ? "ready" : "no-resume";
}

/** Badge class per job status in My applications. */
export const APPLICATION_STATUS_CLASS: Record<ApplicationJobStatus, string> = { Open: "b-good", Closed: "", Expired: "b-fair" };

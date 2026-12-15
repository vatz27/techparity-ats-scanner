/** Job openings helpers (job-seeker side). Pure functions only, so they are easy to test. */
import type { Opening, ResumeChoice } from "./openingTypes";

/** What the server sends as the company when the employer hides it. */
export const CONFIDENTIAL_COMPANY = "Confidential company";

export const isConfidential = (o: Pick<Opening, "company">) => o.company === CONFIDENTIAL_COMPANY;

/** "?q=…&location=…&country=…" with the blank filters left out. */
export function openingsQuery(q: string, location: string, country = ""): string {
  const params = new URLSearchParams();
  if (q.trim()) params.set("q", q.trim());
  if (location.trim()) params.set("location", location.trim());
  if (country.trim()) params.set("country", country.trim());
  const query = params.toString();
  return query ? `?${query}` : "";
}

/** The search Job openings starts with: the resume's top technologies (as Tech Search finds them), comma-separated,
 * so each is its own term. At most `max` of them and within the search box's 80 characters. */
export function techQuery(technologies: string[], max = 5, maxChars = 80): string {
  let q = "";
  for (const name of technologies.slice(0, max)) {
    const next = q ? `${q}, ${name}` : name;
    if (next.length > maxChars) break;
    q = next;
  }
  return q;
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

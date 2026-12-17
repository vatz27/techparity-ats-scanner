/** Years-of-experience match, computed by backend/app/engine/experience.py and carried as `metrics.experience`. */

export type YearsVerdict = "meets" | "exceeds" | "short";

export interface ExperienceRole {
  line: number;
  title: string;
  /** "YYYY-MM" */
  start: string;
  /** "YYYY-MM" or "present" */
  end: string;
  kind: "job" | "intern" | "project";
  relevant: boolean;
}

export interface ExperienceLine {
  requirement_id: string;
  /** e.g. "7+ years overall" or "5+ years Java" */
  label: string;
  /** set for a per-skill need */
  term?: string | null;
  required: number;
  have: number;
  /** "relevant" for the overall need, "skill" for a per-skill need */
  basis: "relevant" | "skill";
  equivalent_years?: number;
  /** "YYYY-MM", "present" or null */
  last_used?: string | null;
  listed_only?: boolean;
  verdict: YearsVerdict;
  short_by: number;
}

export interface ExperienceMatch {
  total_years: number;
  relevant_years: number;
  internship_years: number;
  /** "dated" = from dated roles, "stated" = from a summary line like "8+ years", "none" = nothing found */
  source: "dated" | "stated" | "none";
  stated_years?: number | null;
  /** largest overall need the JD states, null when it states none */
  required_years: number | null;
  /** verdict for required_years against relevant_years; null when the JD states none */
  verdict: YearsVerdict | null;
  short_by: number;
  gaps: { from: string; to: string; months: number }[];
  roles: ExperienceRole[];
  lines: ExperienceLine[];
}

/** Compact years summary used by Triage rows and Talent Match candidates. */
export interface YearsSummary {
  total: number;
  relevant: number;
  required: number | null;
  verdict: YearsVerdict | null;
  short_by: number;
  /** set when the JD states years only per skill: the line summarised, e.g. "5+ years Java" */
  label?: string;
  /** with label: that skill's own years and name, so the chip compares like with like */
  have?: number | null;
  term?: string | null;
}

export function formatYears(y: number | null | undefined): string {
  if (y === null || y === undefined) return "–";
  const r = Math.round(y * 10) / 10;
  return `${Number.isInteger(r) ? r.toFixed(0) : r.toFixed(1)}y`;
}

export function verdictText(v: YearsVerdict | null, shortBy: number): string {
  if (v === null) return "No years stated";
  if (v === "short") return `${shortBy.toFixed(shortBy % 1 ? 1 : 0)}y short`;
  return v === "exceeds" ? "Exceeds" : "Meets";
}

export function summarize(e: ExperienceMatch): YearsSummary {
  return { total: e.total_years, relevant: e.relevant_years, required: e.required_years, verdict: e.verdict, short_by: e.short_by };
}

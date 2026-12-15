/** Talent Match helpers (employer side). Pure functions only, so they are easy to test. */
import type { CandidateStatus, JdSuggestion, MatchCandidate, UploadResult } from "./talentTypes";

/** What happened to one uploaded file. People can share an email (an agency's), so a possible duplicate
 * is only pointed out, by name unless blind mode hides names. */
export function uploadNote(r: UploadResult, blind = false): string {
  if (!r.ok) return r.error ?? "not added";
  if (r.updated) return "updated (same name and email)";
  if (!r.same_email_as) return "added";
  return `added, but ${blind ? "another candidate" : r.same_email_as} has the same email: check it isn't a duplicate`;
}

// ---------- Employer labels (fairness: never "Skip" or "Reject") ----------

export type EmployerLabel = "Strong" | "Good" | "Stretch" | "Low";

const LABELS: Record<string, EmployerLabel> = {
  "Apply now": "Strong",
  "Tailor first": "Good",
  Stretch: "Stretch",
  Skip: "Low",
};

/** Seeker verdicts from verdict.py mapped to the employer wording. Unknown values fall back to the fit score band. */
export function employerLabel(verdict: string, overall?: number): EmployerLabel {
  // The label follows the score the recruiter sees (80 / 65 / 50), so a 68% candidate never reads "Low".
  if (overall !== undefined) return fitBand(overall).label;
  return LABELS[verdict] ?? "Low";
}

export const LABEL_TONE: Record<EmployerLabel, "good" | "indigo" | "fair" | "neutral"> = {
  Strong: "good",
  Good: "indigo",
  Stretch: "fair",
  Low: "neutral",
};

// ---------- Fit bands (80 / 65 / 50) ----------

export interface FitBand {
  label: EmployerLabel;
}

/** The band's colours live with the components (FitRing, CandidateDrawer), on design tokens. */
export function fitBand(score: number): FitBand {
  if (score >= 80) return { label: "Strong" };
  if (score >= 65) return { label: "Good" };
  if (score >= 50) return { label: "Stretch" };
  return { label: "Low" };
}

// ---------- Blind mode ----------

export const STATUS_LABEL: Record<CandidateStatus, string> = {
  new: "New",
  applied: "Applied",
  shortlisted: "Shortlisted",
  contacted: "Contacted",
  interviewing: "Interviewing",
  rejected: "Rejected",
  hired: "Hired",
};

export const STATUSES = Object.keys(STATUS_LABEL) as CandidateStatus[];

/** Statuses that reveal the name in blind mode: the person was shortlisted or got further. */
const REVEALED: ReadonlySet<CandidateStatus> = new Set(["shortlisted", "contacted", "interviewing", "hired"]);

export function isRevealed(status: CandidateStatus, blind: boolean): boolean {
  return !blind || REVEALED.has(status);
}

export function blindLabel(id: number): string {
  return `Candidate #${id}`;
}

/** "Candidate #12" in blind mode unless the candidate is shortlisted or further; otherwise the parsed name. */
export function displayName(c: { id: number; name: string; status: CandidateStatus }, blind: boolean): string {
  if (!isRevealed(c.status, blind)) return blindLabel(c.id);
  return c.name.trim() || blindLabel(c.id);
}

export const candidateName = (c: MatchCandidate, blind: boolean) =>
  displayName({ id: c.resume_id, name: c.name, status: c.status }, blind);

/** The years requirement as the JD states it: "6+ years C#" when it is per skill, else "6+ years", "–" when none. */
export function yearsAsked(y: { required: number | null; label?: string }): string {
  if (y.required === null) return "–";
  return y.label || `${y.required}+ years`;
}

// ---------- Threshold filter (never hides who is closest) ----------

export type Threshold = 80 | 65 | 50 | 0;

export const THRESHOLDS: { value: Threshold; label: string }[] = [
  { value: 80, label: "80%+" },
  { value: 65, label: "65%+" },
  { value: 50, label: "50%+" },
  { value: 0, label: "All" },
];

export interface Filtered {
  shown: MatchCandidate[];
  /** candidates under the threshold, still reachable through "Show all" */
  hidden: number;
  /** best candidate under the threshold, so an empty list still names who came closest */
  closest: MatchCandidate | null;
}

export function filterByThreshold(candidates: MatchCandidate[], threshold: Threshold): Filtered {
  const shown = candidates.filter((c) => c.overall >= threshold);
  const below = candidates.filter((c) => c.overall < threshold);
  const closest = below.reduce<MatchCandidate | null>((best, c) => (!best || c.overall > best.overall ? c : best), null);
  return { shown, hidden: below.length, closest };
}

export function thresholdCounts(candidates: MatchCandidate[]): Record<Threshold, number> {
  return {
    80: candidates.filter((c) => c.overall >= 80).length,
    65: candidates.filter((c) => c.overall >= 65).length,
    50: candidates.filter((c) => c.overall >= 50).length,
    0: candidates.length,
  };
}

// ---------- Sorting ----------

export type SortKey = "fit" | "years" | "recent";

export const SORTS: { value: SortKey; label: string }[] = [
  { value: "fit", label: "Best fit" },
  { value: "years", label: "Relevant years" },
  { value: "recent", label: "Recently added" },
];

/** `addedAt` maps resume id to its ISO upload time; without it, higher ids count as more recent. */
export function sortCandidates(candidates: MatchCandidate[], key: SortKey, addedAt: Record<number, string> = {}): MatchCandidate[] {
  const byFit = (a: MatchCandidate, b: MatchCandidate) =>
    b.overall - a.overall || b.must_met - a.must_met || b.years.relevant - a.years.relevant || a.resume_id - b.resume_id;
  const time = (c: MatchCandidate) => {
    const t = addedAt[c.resume_id];
    const parsed = t ? Date.parse(t) : NaN;
    return Number.isNaN(parsed) ? c.resume_id : parsed;
  };
  const sorted = [...candidates];
  if (key === "fit") sorted.sort(byFit);
  if (key === "years") sorted.sort((a, b) => b.years.relevant - a.years.relevant || byFit(a, b));
  if (key === "recent") sorted.sort((a, b) => time(b) - time(a) || byFit(a, b));
  return sorted;
}

// ---------- Common gaps ----------

export interface CommonMissing {
  term: string;
  count: number;
  share: number;
}

/** Must-haves most candidates lack: often a sign the JD asks for something rare. Case-insensitive, first spelling wins. */
export function commonMissing(candidates: MatchCandidate[], limit = 5): CommonMissing[] {
  const counts = new Map<string, { term: string; count: number }>();
  for (const c of candidates) {
    const own = new Map<string, string>();
    for (const t of c.missing_must) {
      const term = t.trim();
      if (term && !own.has(term.toLowerCase())) own.set(term.toLowerCase(), term);
    }
    for (const [key, term] of own) {
      const entry = counts.get(key) ?? { term, count: 0 };
      entry.count += 1;
      counts.set(key, entry);
    }
  }
  const total = candidates.length || 1;
  return [...counts.values()]
    .sort((a, b) => b.count - a.count || a.term.localeCompare(b.term))
    .slice(0, limit)
    .map((e) => ({ ...e, share: e.count / total }));
}

// ---------- CSV export ----------

/** Quote when needed, and neutralise spreadsheet formulas (a cell starting with = + - @ runs in Excel). */
export function csvCell(value: string | number | null | undefined): string {
  if (value === null || value === undefined) return "";
  let text = String(value);
  if (typeof value === "string" && /^[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return /[",\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

const CSV_HEADER = [
  "Rank",
  "Candidate",
  "Origin",
  "Status",
  "Fit %",
  "Label",
  "Why",
  "Must-haves met",
  "Must-haves",
  "Total years",
  "Relevant years",
  "Years asked",
  "Years verdict",
  "Matched",
  "Equivalent",
  "Missing must-haves",
  "To verify",
];

export function toTalentCsv(candidates: MatchCandidate[], blind: boolean): string {
  const lines = candidates.map((c, i) =>
    [
      i + 1,
      candidateName(c, blind),
      c.origin,
      STATUS_LABEL[c.status] ?? c.status,
      c.overall,
      employerLabel(c.verdict, c.overall),
      c.why,
      c.must_met,
      c.must_total,
      c.years.total,
      c.years.relevant,
      c.years.required,
      c.years.verdict === "short" ? `short by ${c.years.short_by}` : c.years.verdict,
      c.matched.join("; "),
      c.equivalent.join("; "),
      c.missing_must.join("; "),
      c.flags.join("; "),
    ]
      .map(csvCell)
      .join(","),
  );
  return [CSV_HEADER.join(","), ...lines].join("\n");
}

// ---------- JD fixes ----------

const escapeRe = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Apply one machine fix from jd_quality.py to plain JD text. A fix whose `find` is absent leaves the text unchanged. */
export function applyFix(text: string, fix: JdSuggestion["fixes"][number]): string {
  switch (fix.op) {
    case "prepend":
      return text.startsWith(fix.to) ? text : `${fix.to}\n${text}`;
    case "append":
      return text.trimEnd().endsWith(fix.to) ? text : `${text.trimEnd()}\n${fix.to}`;
    case "word": {
      if (!fix.find) return text;
      const re = new RegExp(`(^|[^\\w])${escapeRe(fix.find)}(?=$|[^\\w])`, "gi");
      return text.replace(re, (_m, pre: string) => `${pre}${fix.to}`);
    }
    case "line": {
      if (!fix.find) return text;
      const needle = fix.find.trim().toLowerCase();
      const lines = text.split("\n");
      const index = lines.findIndex((line) => line.toLowerCase().includes(needle));
      if (index < 0) return text;
      if (fix.to === "") lines.splice(index, 1);
      else lines[index] = fix.to;
      return lines.join("\n");
    }
    default:
      return text;
  }
}

export function applySuggestion(text: string, s: JdSuggestion): string {
  return s.fixes.reduce(applyFix, text);
}

/** Whether applying the suggestion would change the text (used to disable "Apply fix" once applied). */
export function canApply(text: string, s: JdSuggestion): boolean {
  return s.fixes.length > 0 && applySuggestion(text, s) !== text;
}

// ---------- Retention ----------

export function daysUntil(iso: string, now: number = Date.now()): number {
  const t = Date.parse(iso);
  if (Number.isNaN(t)) return 0;
  return Math.max(0, Math.ceil((t - now) / 86_400_000));
}

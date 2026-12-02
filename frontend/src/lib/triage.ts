// Apply-or-Skip Triage: run many job descriptions against one resume, rank them and find the gaps they share.
// Kept apart from the page so it can be tested without a DOM. Results live only in the page's state.

import { formatYears, verdictText, type YearsSummary } from "./experience";
import type { TriageResult, TriageVerdict } from "./types";

/** The years summary the backend adds to a Triage result; absent on older servers. */
export const yearsOf = (r: TriageResult): YearsSummary | null =>
  (r as TriageResult & { years?: YearsSummary | null }).years ?? null;

/**
 * "6.5 / 7+ yrs · 0.5y short" (relevant years against the overall ask), "Python: 0 / 3+ yrs · 3y short" when the job
 * states years only per skill (that skill's years against its ask), "8 yrs" when the job states no years; null
 * without a years summary.
 */
export function yearsChip(y: YearsSummary | null): string | null {
  if (!y) return null;
  const num = (years: number) => formatYears(years).replace(/y$/, "");
  if (y.required === null) return `${num(y.relevant)} yrs`;
  const verdict = verdictText(y.verdict, y.short_by);
  if (y.label) {
    // Never the overall relevant years against a per-skill ask; an older server sends no per-skill years.
    if (y.term && typeof y.have === "number") return `${y.term}: ${num(y.have)} / ${y.required}+ yrs · ${verdict}`;
    return `${y.label} · ${verdict}`;
  }
  return `${num(y.relevant)} / ${y.required}+ yrs · ${verdict}`;
}

export const MAX_JOBS = 20;
/** Scans in flight at once, so results fill in row by row without queueing a whole batch on the server. */
export const CONCURRENCY = 2;

const VERDICT_RANK: Record<TriageVerdict, number> = { "Apply now": 0, "Tailor first": 1, Stretch: 2, Skip: 3 };

/** Runs `task` for every item, at most `limit` at a time, in order. A failed task doesn't stop the others. */
export async function runPool<T>(items: T[], limit: number, task: (item: T, index: number) => Promise<void>): Promise<void> {
  // One iterator shared by every worker: each takes the next item when it is free.
  const queue = items.entries();
  const worker = async () => {
    for (const [index, item] of queue) await task(item, index).catch(() => undefined);
  };
  await Promise.all(Array.from({ length: Math.min(limit, items.length) }, worker));
}

/** Best first: by verdict, then recruiter view, then ATS view. */
export function rankResults<T extends { result: TriageResult }>(rows: T[]): T[] {
  return [...rows].sort(
    (a, b) =>
      VERDICT_RANK[a.result.verdict] - VERDICT_RANK[b.result.verdict] ||
      b.result.recruiter - a.result.recruiter ||
      b.result.ats - a.result.ats,
  );
}

export interface CommonGap {
  label: string;
  count: number;
}

/** Must-haves missing from more than one job, most common first: "Terraform: missing in 9 of 14". */
export function commonGaps(results: TriageResult[], limit = 5): CommonGap[] {
  const counts = new Map<string, CommonGap>();
  for (const result of results) {
    const labels = new Map(result.missing_must.map((label) => [label.toLowerCase(), label]));
    for (const [key, label] of labels) {
      const gap = counts.get(key) ?? { label, count: 0 };
      gap.count += 1;
      counts.set(key, gap);
    }
  }
  return [...counts.values()]
    .filter((gap) => gap.count > 1)
    .sort((a, b) => b.count - a.count || a.label.localeCompare(b.label))
    .slice(0, limit);
}

const csvCell = (value: string | number) => {
  const text = String(value);
  return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
};

const CSV_HEADER = ["Job", "Verdict", "Why", "Recruiter view", "ATS view", "Must-haves met", "Must-haves", "Domain fit", "Missing must-haves", "Wording risks"];

const YEARS_HEADER = ["Relevant years", "Years asked", "Years verdict"];

/** Years columns are added only when some result carries a years summary. */
export function toCsv(rows: { title: string; result: TriageResult }[]): string {
  const withYears = rows.some(({ result }) => yearsOf(result));
  const lines = rows.map(({ title, result: r }) => {
    const cells: (string | number)[] = [
      title,
      r.verdict,
      r.why,
      r.recruiter,
      r.ats,
      r.must_met,
      r.must_total,
      r.domain_fit,
      r.missing_must.join("; "),
      r.wording_risk_count,
    ];
    if (withYears) {
      const y = yearsOf(r);
      cells.push(y ? y.relevant : "", y?.required ?? "", y && y.required !== null ? verdictText(y.verdict, y.short_by) : "");
    }
    return cells.map(csvCell).join(",");
  });
  return [[...CSV_HEADER, ...(withYears ? YEARS_HEADER : [])].join(","), ...lines].join("\n");
}

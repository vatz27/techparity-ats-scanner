// Category Scorecard notes and Before -> Now: pure functions over two versions' metrics.
// Every number comes from the engine's metrics; this file only compares and words them.

import { bulletId, viewsOf } from "./evidence";
import type { AiStatus, Audit, AuditVersion, BulletResult, CategoryScore, Metrics } from "./types";

export interface ScoreChange {
  before: number;
  now: number;
  change: number;
}

export interface CategoryChange {
  name: string;
  weight_pct: number;
  /** null when the category is new in the newer version. */
  before: number | null;
  now: number;
  change: number | null;
  notes: string[];
}

export interface ProgressDiff {
  overall: ScoreChange;
  ats: ScoreChange;
  recruiter: ScoreChange;
  /** null when either version was saved before the Category Scorecard. */
  categories: CategoryChange[] | null;
  /** Every requirement whose status changed, e.g. "Jira added", "Angular now partial", "Kafka dropped". */
  notes: string[];
}

/** One piece of a scorecard row's notes; `strong` marks what is missing. */
export interface NoteSegment {
  text: string;
  strong?: boolean;
}

const RANK: Record<AiStatus, number> = { missing: 0, partial: 1, equivalent: 2, met: 3 };

const scoreChange = (before: number, now: number): ScoreChange => ({ before, now, change: now - before });

const bulletLabel = (b: BulletResult) => b.terms[0]?.name ?? b.text;

/** What changed for one requirement, or null when its status is the same. */
function changeNote(label: string, before: AiStatus, now: AiStatus): string | null {
  if (before === now) return null;
  if (now === "missing") return `${label} dropped`;
  if (now === "partial") return `${label} now partial`;
  if (RANK[before] <= RANK.partial) return `${label} added`;
  if (now === "met") return `${label} now named exactly`;
  return `${label} now equivalent`;
}

function requirementNotes(older: Metrics, newer: Metrics): { category?: string; text: string }[] {
  const before = new Map(older.bullets.map((b, i) => [bulletId(b, i), b.ai_status]));
  return newer.bullets.flatMap((b, i) => {
    const was = before.get(bulletId(b, i));
    const text = was && b.ai_status ? changeNote(bulletLabel(b), was, b.ai_status) : null;
    return text ? [{ category: b.category, text }] : [];
  });
}

export function progressDiff(older: Metrics, newer: Metrics): ProgressDiff {
  const [was, now] = [viewsOf(older), viewsOf(newer)];
  const notes = requirementNotes(older, newer);
  const beforeByName = new Map((older.categories ?? []).map((c) => [c.name, c.score]));
  const categories =
    older.categories && newer.categories
      ? newer.categories.map((c) => {
          const before = beforeByName.get(c.name) ?? null;
          return {
            name: c.name,
            weight_pct: c.weight_pct,
            before,
            now: c.score,
            change: before === null ? null : c.score - before,
            notes: notes.filter((n) => n.category === c.name).map((n) => n.text),
          };
        })
      : null;
  return {
    overall: scoreChange(older.overall, newer.overall),
    ats: scoreChange(was.ats, now.ats),
    recruiter: scoreChange(was.recruiter, now.recruiter),
    categories,
    notes: notes.map((n) => n.text),
  };
}

export const signed = (n: number) => (n > 0 ? `+${n}` : String(n));

/** "Overall 68% -> 84% (+16)". */
export const progressHeadline = (d: ProgressDiff, arrow = "→") =>
  `Overall ${d.overall.before}% ${arrow} ${d.overall.now}% (${signed(d.overall.change)})`;

/** A scorecard row's notes: what is present (equivalents named), partial, and missing (must-haves marked). */
export function scorecardNotes(c: CategoryScore, bullets: BulletResult[]): NoteSegment[] {
  const equivalent = new Map(
    bullets
      .filter((b) => b.category === c.name && b.ai_status === "equivalent" && b.resume_equivalent)
      .map((b) => [bulletLabel(b), b.resume_equivalent!]),
  );
  const must = new Set(c.must_missing);
  const segments: NoteSegment[] = [];
  if (c.biggest_gap && c.missing.length) segments.push({ text: `Biggest hidden gap: no ${c.missing.join("/")}`, strong: true });
  if (c.present.length) {
    const named = c.present.map((p) => (equivalent.has(p) ? `${p} (via ${equivalent.get(p)})` : p));
    segments.push({ text: `${named.join(", ")} present` });
  }
  if (c.partial.length) segments.push({ text: `${c.partial.join(", ")} partial` });
  if (c.missing.length && !c.biggest_gap) {
    const named = c.missing.map((p) => (must.has(p) ? `${p} (must-have)` : p));
    segments.push({ text: `${named.join(", ")} missing`, strong: true });
  }
  return segments;
}

export const notesText = (segments: NoteSegment[]) => segments.map((s) => s.text).join("; ");

export interface Alignment {
  label: string;
  /** The resume's equivalent when the match came through one ("PostgreSQL" via "SQL Server"). */
  via?: string;
}

export interface GapTerm {
  label: string;
  kind: "missing" | "partial";
  must: boolean;
}

/** The scorecard's two columns: what the resume covers, and what it lacks (must-haves, other missing, then partial). */
export function scorecardColumns(c: CategoryScore, bullets: BulletResult[]): { aligned: Alignment[]; gaps: GapTerm[] } {
  const equivalent = new Map(
    bullets
      .filter((b) => b.category === c.name && b.ai_status === "equivalent" && b.resume_equivalent)
      .map((b) => [bulletLabel(b), b.resume_equivalent!]),
  );
  const must = new Set(c.must_missing);
  const missing = c.missing.map((label) => ({ label, kind: "missing" as const, must: must.has(label) }));
  return {
    aligned: c.present.map((label) => ({ label, via: equivalent.get(label) })),
    gaps: [
      ...missing.filter((g) => g.must),
      ...missing.filter((g) => !g.must),
      ...c.partial.map((label) => ({ label, kind: "partial" as const, must: false })),
    ],
  };
}

/** The version a report compares against by default: the first one, or none when this is the first. */
export function baselineOf(audit: Audit, version: AuditVersion): AuditVersion | undefined {
  const first = audit.versions[0];
  return first && first.id !== version.id ? first : undefined;
}

/** Scorecard and Before -> Now for the TXT export; empty for versions saved before the scorecard and for v1.0. */
export function progressTxt(audit: Audit, version: AuditVersion): string[] {
  const m = version.metrics;
  const base = baselineOf(audit, version);
  const d = base && progressDiff(base.metrics, m);
  return [
    ...(m.categories?.length
      ? [
          "CATEGORY SCORECARD",
          ...m.categories.map(
            (c) =>
              `  ${c.name.padEnd(26)} ${String(c.weight_pct).padStart(3)}% ${String(c.score).padStart(4)}%  ${notesText(scorecardNotes(c, m.bullets))}`,
          ),
          "",
        ]
      : []),
    ...(d && base
      ? [
          `BEFORE -> NOW (against ${base.label})`,
          `  ${progressHeadline(d, "->")}`,
          `  ATS ${d.ats.before}% -> ${d.ats.now}% (${signed(d.ats.change)}) · Recruiter ${d.recruiter.before}% -> ${d.recruiter.now}% (${signed(d.recruiter.change)})`,
          ...(d.categories
            ? d.categories.map(
                (c) =>
                  `  ${c.name.padEnd(26)} ${c.before === null ? "  -" : `${String(c.before).padStart(3)}%`} -> ${String(c.now).padStart(3)}%  ${c.change === null ? "new" : signed(c.change)}  ${c.notes.join("; ")}`,
              )
            : ["  Category breakdown not available for versions saved before this update.", ...d.notes.map((n) => `  ${n}`)]),
          "",
        ]
      : []),
  ];
}

/** The same two sections as HTML for the Word and PDF exports; `e` escapes text. */
export function progressHtml(audit: Audit, version: AuditVersion, e: (text: string) => string): string {
  const m = version.metrics;
  const base = baselineOf(audit, version);
  const d = base && progressDiff(base.metrics, m);
  const scorecard = m.categories?.length
    ? `<h2>Category scorecard</h2>
  <table><tr><th>Category</th><th>Weight</th><th>Score</th><th>Notes</th></tr>
  ${m.categories
    .map(
      (c) =>
        `<tr><td>${e(c.name)}</td><td>${c.weight_pct}%</td><td>${c.score}%</td><td>${scorecardNotes(c, m.bullets)
          .map((s) => (s.strong ? `<b>${e(s.text)}</b>` : e(s.text)))
          .join("; ")}</td></tr>`,
    )
    .join("")}</table>`
    : "";
  if (!d || !base) return scorecard;
  const rows = d.categories
    ? `<table><tr><th>Category</th><th>Weight</th><th>Before</th><th>Now</th><th>Change</th><th>Notes</th></tr>
  ${d.categories
    .map(
      (c) =>
        `<tr><td>${e(c.name)}</td><td>${c.weight_pct}%</td><td>${c.before === null ? "-" : `${c.before}%`}</td><td>${c.now}%</td><td>${
          c.change === null ? "new" : signed(c.change)
        }</td><td>${e(c.notes.join("; "))}</td></tr>`,
    )
    .join("")}</table>`
    : `<p class="muted">Category breakdown not available for versions saved before this update.</p>${
        d.notes.length ? `<p>${e(d.notes.join("; "))}</p>` : ""
      }`;
  return `${scorecard}
  <h2>Before → Now (against ${e(base.label)})</h2>
  <p><b>${e(progressHeadline(d))}</b> · ATS ${d.ats.before}% → ${d.ats.now}% (${signed(d.ats.change)}) · Recruiter ${d.recruiter.before}% → ${
    d.recruiter.now
  }% (${signed(d.recruiter.change)})</p>
  ${rows}`;
}

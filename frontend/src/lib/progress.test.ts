import { describe, expect, it } from "vitest";

import { buildReportHtml, buildTxtReport } from "./export";
import { notesText, progressDiff, progressHeadline, scorecardNotes } from "./progress";
import type { Audit, AuditVersion, BulletResult, CategoryScore, Metrics } from "./types";

const bullet = (id: string, name: string, ai_status: BulletResult["ai_status"], category = "Frontend"): BulletResult => ({
  id,
  text: `${name} requirement`,
  score: 0,
  terms: [{ name, status: "missing" }],
  ai_status,
  category,
});

const category = (name: string, weight_pct: number, score: number, extra: Partial<CategoryScore> = {}): CategoryScore => ({
  name,
  weight_pct,
  score,
  present: [],
  partial: [],
  missing: [],
  must_missing: [],
  biggest_gap: false,
  ...extra,
});

const metrics = (overall: number, extra: Partial<Metrics> = {}): Metrics => ({
  engine: "semantic",
  engine_version: "2.0",
  overall,
  stack_parity: overall,
  keyword_exactness: overall,
  seniority: 50,
  jd_term_count: 0,
  matched: [],
  implicit: [],
  missing: [],
  bullets: [],
  competencies: [],
  seniority_signals: [],
  recommendations: [],
  resume_word_count: 100,
  duration_ms: 1,
  ...extra,
});

const older = metrics(68, {
  views: { ats: 60, recruiter: 70, must_met: 2, must_total: 4 },
  bullets: [bullet("R1", "Jira", "missing", "Tools"), bullet("R2", "Angular", "missing"), bullet("R3", "Kafka", "met", "Backend")],
  categories: [category("Frontend", 60, 40), category("Tools", 30, 0), category("Backend", 10, 100)],
});

const newer = metrics(84, {
  views: { ats: 82, recruiter: 88, must_met: 3, must_total: 4 },
  bullets: [bullet("R1", "Jira", "met", "Tools"), bullet("R2", "Angular", "partial"), bullet("R3", "Kafka", "missing", "Backend")],
  categories: [category("Frontend", 60, 62), category("Tools", 30, 100), category("Backend", 10, 0), category("Testing", 0, 0)],
});

describe("progressDiff", () => {
  it("compares overall and both lenses", () => {
    const d = progressDiff(older, newer);
    expect(d.overall).toEqual({ before: 68, now: 84, change: 16 });
    expect(d.ats).toEqual({ before: 60, now: 82, change: 22 });
    expect(d.recruiter.change).toBe(18);
    expect(progressHeadline(d)).toBe("Overall 68% → 84% (+16)");
  });

  it("words each requirement change and puts it under its category", () => {
    const d = progressDiff(older, newer);
    expect(d.notes).toEqual(["Jira added", "Angular now partial", "Kafka dropped"]);
    expect(d.categories?.map((c) => [c.name, c.before, c.now, c.change, c.notes])).toEqual([
      ["Frontend", 40, 62, 22, ["Angular now partial"]],
      ["Tools", 0, 100, 100, ["Jira added"]],
      ["Backend", 100, 0, -100, ["Kafka dropped"]],
      ["Testing", null, 0, null, []],
    ]);
  });

  it("has no category breakdown when the older version was saved before it", () => {
    const legacy = metrics(68, { bullets: older.bullets.map(({ category: _, ...b }) => b) });
    const d = progressDiff(legacy, newer);
    expect(d.categories).toBeNull();
    expect(d.overall.change).toBe(16);
    expect(d.ats.before).toBe(68);
    expect(d.notes).toEqual(["Jira added", "Angular now partial", "Kafka dropped"]);
  });

  it("notes an equivalent becoming an exact name", () => {
    const d = progressDiff(metrics(50, { bullets: [bullet("R1", "Kubernetes", "equivalent")] }), metrics(55, { bullets: [bullet("R1", "Kubernetes", "met")] }));
    expect(d.notes).toEqual(["Kubernetes now named exactly"]);
  });
});

describe("scorecardNotes", () => {
  it("lists present, partial and missing, with equivalents and must-haves named", () => {
    const c = category("Frontend", 20, 40, { present: ["React", "TypeScript"], partial: ["Redux"], missing: ["Angular"], must_missing: ["Angular"] });
    const bullets = [{ ...bullet("R1", "TypeScript", "equivalent"), resume_equivalent: "JavaScript" }];
    const segments = scorecardNotes(c, bullets);
    expect(notesText(segments)).toBe("React, TypeScript (via JavaScript) present; Redux partial; Angular (must-have) missing");
    expect(segments.at(-1)?.strong).toBe(true);
  });

  it("leads with the biggest hidden gap", () => {
    const c = category("Testing", 8, 10, { missing: ["xUnit", "Playwright"], biggest_gap: true });
    expect(notesText(scorecardNotes(c, []))).toBe("Biggest hidden gap: no xUnit/Playwright");
  });
});

describe("exports", () => {
  const version = (id: number, label: string, m: Metrics): AuditVersion => ({
    id,
    label,
    note: "scan",
    jd_text: "jd",
    resume_text: "resume",
    metrics: m,
    created_at: "2026-11-20T10:00:00Z",
  });
  const audit: Audit = {
    id: 1,
    title: "Frontend dev",
    owner_id: 1,
    owner_name: "Asha",
    created_at: "2026-11-20T10:00:00Z",
    updated_at: "2026-11-20T10:00:00Z",
    versions: [version(1, "v1.0", older), version(2, "v1.1", newer)],
    answers: [],
  };

  it("add the scorecard and Before -> Now to TXT and HTML", () => {
    const txt = buildTxtReport(audit, audit.versions[1]!);
    expect(txt).toContain("CATEGORY SCORECARD");
    expect(txt).toContain("BEFORE -> NOW (against v1.0)");
    expect(txt).toContain("Overall 68% -> 84% (+16)");
    const html = buildReportHtml(audit, audit.versions[1]!);
    expect(html).toContain("<h2>Category scorecard</h2>");
    expect(html).toContain("Overall 68% → 84% (+16)");
    expect(html).toContain("Jira added");
  });

  it("leave both out for v1.0 of a version saved before the scorecard", () => {
    const legacy: Audit = { ...audit, versions: [version(1, "v1.0", metrics(60))] };
    expect(buildTxtReport(legacy, legacy.versions[0]!)).not.toContain("CATEGORY SCORECARD");
    expect(buildReportHtml(legacy, legacy.versions[0]!)).not.toContain("Before →");
  });
});

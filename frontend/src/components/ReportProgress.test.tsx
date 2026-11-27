import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { CategoryScorecard } from "./CategoryScorecard";
import { ProgressCard } from "./Progress";
import { ScoreSummary } from "./ScoreSummary";
import type { AuditVersion, Metrics } from "@/lib/types";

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

const card = (name: string, weight_pct: number, score: number, missing: string[] = [], biggest_gap = false) => ({
  name,
  weight_pct,
  score,
  present: ["React"],
  partial: [],
  missing,
  must_missing: [],
  biggest_gap,
});

const version = (id: number, label: string, m: Metrics): AuditVersion => ({
  id,
  label,
  note: "scan",
  jd_text: "jd",
  resume_text: "resume",
  metrics: m,
  created_at: "2026-11-20T10:00:00Z",
});

const v1 = version(1, "v1.0", metrics(68, { views: { ats: 60, recruiter: 70, must_met: 1, must_total: 2 } }));
const v2 = version(
  2,
  "v1.1",
  metrics(84, {
    views: { ats: 82, recruiter: 88, must_met: 2, must_total: 2 },
    categories: [card("Frontend", 92, 40, ["Angular"]), card("Testing", 8, 10, ["xUnit"], true)],
  }),
);

describe("ScoreSummary", () => {
  it("shows the overall, its verdict, both lenses, must-haves and the change since v1.0", () => {
    const html = renderToStaticMarkup(<ScoreSummary version={v2} first={v1} />);
    expect(html).toContain("84%");
    expect(html).toContain("Strong alignment");
    expect(html).toContain("ATS view 82% · Recruiter view 88%");
    expect(html).toContain("2 / 2");
    expect(html).toContain("+16 since v1.0");
    expect(renderToStaticMarkup(<ScoreSummary version={v1} first={v1} />)).not.toContain("since");
  });
});

describe("CategoryScorecard", () => {
  it("renders a row per category with alignments, gaps and the biggest gap labelled", () => {
    const html = renderToStaticMarkup(<CategoryScorecard m={v2.metrics} />);
    expect(html).toContain("Frontend");
    expect(html).toContain("92% of the job");
    expect(html).toContain("Key alignments");
    expect(html).toContain('aria-label="Frontend: key alignments"');
    expect(html).toContain('aria-label="Frontend: gaps"');
    expect(html).toContain("Angular");
    expect(html).toContain("Biggest hidden gap");
  });

  it("puts must-have gaps first and marks them", () => {
    const m: Metrics = metrics(50, {
      categories: [{ ...card("Backend", 100, 20, ["Node.js", "Kafka"]), must_missing: ["Kafka"], partial: ["gRPC"] }],
    });
    const html = renderToStaticMarkup(<CategoryScorecard m={m} />);
    expect(html.indexOf("Kafka")).toBeLessThan(html.indexOf("Node.js"));
    expect(html.indexOf("Node.js")).toBeLessThan(html.indexOf("gRPC"));
    expect(html).toContain(">Must<");
    expect(html).toContain("1 must-have gap<");
  });

  it("renders nothing for versions saved before it", () => {
    expect(renderToStaticMarkup(<CategoryScorecard m={v1.metrics} />)).toBe("");
  });
});

describe("ProgressCard", () => {
  it("says the breakdown is missing for an older version but still compares the scores", () => {
    const html = renderToStaticMarkup(<ProgressCard version={v2} earlier={[v1]} />);
    expect(html).toContain("Overall 68% → 84% (+16)");
    expect(html).toContain("ATS 60% → 82%");
    expect(html).toContain("Category breakdown not available for versions saved before this update");
    expect(html).not.toContain("<select");
  });

  it("shows the category table and a version picker when there are categories on both sides", () => {
    const v3 = version(3, "v1.2", { ...v2.metrics, overall: 90, categories: [card("Frontend", 92, 70), card("Testing", 8, 10)] });
    const html = renderToStaticMarkup(<ProgressCard version={v3} earlier={[v1, v2]} />);
    expect(html).toContain("Overall 68% → 90% (+22)");
    expect(html).toContain("<select");
    expect(html).toContain("Category breakdown not available");
    const against = renderToStaticMarkup(<ProgressCard version={v3} earlier={[v2]} />);
    expect(against).toContain(">Before<");
    expect(against).toContain("+30");
  });
});

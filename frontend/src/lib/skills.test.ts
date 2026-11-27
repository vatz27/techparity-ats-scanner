import { describe, expect, it } from "vitest";

import { pct, skillsMatch } from "./skills";
import type { JdTerm, Metrics } from "./types";

const base = (extra: Partial<Metrics> = {}): Metrics => ({
  engine: "semantic",
  engine_version: "2.0",
  overall: 50,
  stack_parity: 50,
  keyword_exactness: 50,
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

const term = (name: string, category: string, status: JdTerm["status"]): JdTerm => ({ id: name, name, category, status });

describe("skillsMatch", () => {
  it("reads the scorecard categories and counts must-have gaps", () => {
    const m = base({
      categories: [
        { name: "Backend", weight_pct: 60, score: 40, present: ["REST"], partial: ["gRPC"], missing: ["Kafka", "Go"], must_missing: ["Kafka"], biggest_gap: true },
        { name: "Cloud", weight_pct: 40, score: 100, present: ["Azure", "AWS"], partial: [], missing: [], must_missing: [], biggest_gap: false },
      ],
    });
    const { groups, totals } = skillsMatch(m);
    expect(groups.map((g) => g.name)).toEqual(["Backend", "Cloud"]);
    expect(totals).toEqual({ matched: 3, partial: 1, missing: 2, mustMissing: 1, all: 6 });
  });

  it("falls back to the term chips for versions saved before categories, largest group first", () => {
    const m = base({
      matched: [term("Docker", "DevOps", "exact")],
      implicit: [term("Kubernetes", "DevOps", "implicit")],
      missing: [term("Terraform", "DevOps", "missing"), term("Kafka", "Backend", "missing")],
    });
    const { groups, totals } = skillsMatch(m);
    expect(groups.map((g) => [g.name, g.matched.length, g.partial.length, g.missing.length])).toEqual([
      ["DevOps", 1, 1, 1],
      ["Backend", 0, 0, 1],
    ]);
    expect(totals).toEqual({ matched: 1, partial: 1, missing: 2, mustMissing: 0, all: 4 });
  });

  it("is empty when the job names nothing", () => {
    expect(skillsMatch(base()).totals.all).toBe(0);
    expect(pct(1, 0)).toBe(0);
  });
});

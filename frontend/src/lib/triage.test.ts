import { describe, expect, it } from "vitest";

import { commonGaps, rankResults, runPool, toCsv } from "./triage";
import type { TriageResult } from "./types";

const result = (over: Partial<TriageResult> = {}): TriageResult => ({
  title: null,
  verdict: "Stretch",
  why: "Stretch: adjacent field",
  recruiter: 60,
  ats: 40,
  must_met: 3,
  must_total: 5,
  domain_fit: "same",
  missing_must: [],
  wording_risk_count: 0,
  duration_ms: 120,
  ...over,
});

describe("runPool", () => {
  it("never runs more than the limit at once, and runs every item", async () => {
    let running = 0;
    let peak = 0;
    const done: number[] = [];
    await runPool([1, 2, 3, 4, 5], 2, async (item) => {
      running += 1;
      peak = Math.max(peak, running);
      await new Promise((resolve) => setTimeout(resolve, 5));
      running -= 1;
      done.push(item);
    });
    expect(peak).toBe(2);
    expect(done.sort()).toEqual([1, 2, 3, 4, 5]);
  });

  it("keeps going after a failed item", async () => {
    const done: number[] = [];
    await runPool([1, 2, 3], 2, async (item) => {
      if (item === 1) throw new Error("429");
      done.push(item);
    });
    expect(done.sort()).toEqual([2, 3]);
  });
});

describe("rankResults", () => {
  it("orders by verdict, then recruiter view", () => {
    const rows = [
      { title: "a", result: result({ verdict: "Skip", recruiter: 90 }) },
      { title: "b", result: result({ verdict: "Tailor first", recruiter: 50 }) },
      { title: "c", result: result({ verdict: "Apply now", recruiter: 71 }) },
      { title: "d", result: result({ verdict: "Tailor first", recruiter: 65 }) },
    ];
    expect(rankResults(rows).map((r) => r.title)).toEqual(["c", "d", "b", "a"]);
  });
});

describe("commonGaps", () => {
  it("counts each job once and keeps gaps shared by more than one job", () => {
    const results = [
      result({ missing_must: ["Terraform", "Go"] }),
      result({ missing_must: ["terraform", "Terraform"] }),
      result({ missing_must: ["Terraform", "Go"] }),
      result({ missing_must: ["Rust"] }),
    ];
    expect(commonGaps(results)).toEqual([
      { label: "Terraform", count: 3 },
      { label: "Go", count: 2 },
    ]);
  });
});

describe("toCsv", () => {
  it("quotes cells with commas and quotes", () => {
    const csv = toCsv([{ title: 'Lead, "Platform"', result: result({ missing_must: ["Go", "Rust"] }) }]);
    const [header, row] = csv.split("\n");
    expect(header?.startsWith("Job,Verdict,Why")).toBe(true);
    expect(row).toBe('"Lead, ""Platform""",Stretch,Stretch: adjacent field,60,40,3,5,same,Go; Rust,0');
  });
});

import { describe, expect, it } from "vitest";

import { bridgeEdit, bulletStatus, evidenceLine, resumeLines, supportedBy, viewsOf } from "./evidence";
import type { BulletResult, Metrics } from "./types";

const RESUME = "Asha Rao\r\nPlatform Engineer\n\n- Ran Kubernetes clusters for 12 teams\n- Built CI on GitHub Actions\n";
const lines = resumeLines(RESUME);

const bullet = (over: Partial<BulletResult>): BulletResult => ({
  text: "Run Kubernetes",
  score: 100,
  terms: [{ name: "Kubernetes", status: "exact" }],
  ai_status: "met",
  ...over,
});

describe("resumeLines", () => {
  it("numbers lines like Python's splitlines", () => {
    expect(lines).toEqual(["Asha Rao", "Platform Engineer", "", "- Ran Kubernetes clusters for 12 teams", "- Built CI on GitHub Actions"]);
    expect(resumeLines("a b")).toEqual(["a", "b"]);
  });
});

describe("evidenceLine", () => {
  it("uses evidence_line when the scan set it", () => {
    expect(evidenceLine(bullet({ evidence: ["Ran Kubernetes clusters for 12 teams"], evidence_line: 3 }), lines)).toBe(3);
  });

  it("falls back to a substring match on the quote for older versions", () => {
    expect(evidenceLine(bullet({ evidence: ["built CI on GitHub…"] }), lines)).toBe(4);
    expect(evidenceLine(bullet({ evidence: ["Not in the resume"] }), lines)).toBeNull();
    expect(evidenceLine(bullet({ evidence: [] }), lines)).toBeNull();
  });

  it("ignores a line number past the end of the text", () => {
    expect(evidenceLine(bullet({ evidence_line: 99 }), lines)).toBeNull();
  });
});

describe("supportedBy", () => {
  it("lists the requirements whose evidence is on a line, never missing ones", () => {
    const bullets = [
      bullet({ id: "R1", evidence_line: 3 }),
      bullet({ id: "R2", evidence_line: 4 }),
      bullet({ id: "R3", evidence: ["Ran Kubernetes clusters"] }),
      bullet({ id: "R4", ai_status: "missing", evidence_line: 3 }),
    ];
    expect(supportedBy(3, bullets, lines)).toEqual(["R1", "R3"]);
    expect(supportedBy(0, bullets, lines)).toEqual([]);
  });
});

describe("bulletStatus", () => {
  it("derives a status for rule engine rows", () => {
    const rules = (score: number, statuses: ("exact" | "implicit" | "missing")[]) =>
      bulletStatus({ text: "x", score, terms: statuses.map((status) => ({ name: status, status })) });
    expect(rules(100, ["exact"])).toBe("met");
    expect(rules(60, ["implicit"])).toBe("equivalent");
    expect(rules(50, ["exact", "missing"])).toBe("partial");
    expect(rules(0, ["missing"])).toBe("missing");
  });
});

describe("viewsOf", () => {
  const base = { keyword_exactness: 40, stack_parity: 90, jd_term_count: 4, matched: [], implicit: [], bullets: [] } as unknown as Metrics;

  it("prefers the scan's views", () => {
    const views = { ats: 1, recruiter: 2, must_met: 3, must_total: 4 };
    expect(viewsOf({ ...base, views })).toBe(views);
  });

  it("rebuilds them for older versions, capped by the domain", () => {
    const old = { ...base, domain: { cap: 75 }, bullets: [bullet({ importance: "must" }), bullet({ importance: "must", ai_status: "partial" })] };
    expect(viewsOf(old as Metrics)).toEqual({ ats: 40, recruiter: 75, must_met: 1, must_total: 2 });
  });
});

describe("bridgeEdit", () => {
  it("replaces the bridge's line, naming the text it expects there", () => {
    const bridge = { requirement_id: "R1", line: 4, old: "Ran OpenShift", new: "Ran OpenShift (comparable to Kubernetes)", why: "", source: "parity" } as const;
    expect(bridgeEdit(bridge)).toEqual({ type: "replace_line", line: 4, old: "Ran OpenShift", text: "Ran OpenShift (comparable to Kubernetes)" });
  });
});

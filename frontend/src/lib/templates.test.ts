import { describe, expect, it } from "vitest";

import { blankData, sampleData } from "./resumeData";
import { atsPicks, filterTemplates, getTemplate, recommendTemplates, TEMPLATES } from "./templates";

describe("templates", () => {
  it("has 28 templates with unique ids", () => {
    expect(TEMPLATES).toHaveLength(28);
    expect(new Set(TEMPLATES.map((t) => t.id)).size).toBe(28);
  });

  it("falls back to Clarity for unknown ids", () => {
    expect(getTemplate("nope").id).toBe("clarity");
    expect(getTemplate(null).id).toBe("clarity");
  });
});

describe("recommendTemplates", () => {
  it("ranks every template and picks at most three ATS-safe ones from the top 12", () => {
    const recs = recommendTemplates(sampleData(), { ats: { score: 64 } });
    expect(recs).toHaveLength(28);
    const picks = atsPicks(recs);
    expect(picks.length).toBeGreaterThan(0);
    expect(picks.length).toBeLessThanOrEqual(3);
    for (const p of picks) {
      expect(p.template.ats).toBeGreaterThanOrEqual(85);
      expect(recs.indexOf(p)).toBeLessThan(12);
    }
    for (let i = 1; i < recs.length; i++) expect(recs[i - 1]!.score).toBeGreaterThanOrEqual(recs[i]!.score);
  });

  it("favours domain and level matches", () => {
    const recs = recommendTemplates({ ...blankData(), domain: "Technology", level: "Experienced" }, { ats: { score: 90 } });
    expect(recs[0]!.reasons).toContain("Built for Technology");
    expect(recs[0]!.reasons).toContain("Suits Experienced profiles");
  });

  it("matches the approved preview's picks for a Technology / Experienced resume at 64", () => {
    const recs = recommendTemplates({ ...blankData(), domain: "Technology", level: "Experienced" }, { ats: { score: 64 } });
    expect(atsPicks(recs).map((r) => r.id)).toEqual(["nimbus", "summit", "clarity"]);
  });

  it("lifts single-column designs when the ATS score is weak", () => {
    const base = { ...blankData(), domain: "Creative & Design", level: "Fresher" };
    const weak = recommendTemplates(base, { ats: { score: 40 } });
    const strong = recommendTemplates(base, { ats: { score: 95 } });
    const lead = (list: typeof weak) => list.find((r) => r.id === "clarity")!.score - list.find((r) => r.id === "prism")!.score;
    expect(lead(weak)).toBeGreaterThan(lead(strong));
  });

  it("filters by level, domain and ATS", () => {
    const recs = recommendTemplates(sampleData());
    const freshers = filterTemplates(recs, { level: "Fresher", domain: "All", atsOnly: false });
    expect(freshers.every((r) => r.template.levels === "all" || r.template.levels.includes("Fresher"))).toBe(true);
    const ats = filterTemplates(recs, { level: "All", domain: "All", atsOnly: true });
    expect(ats.every((r) => r.template.ats >= 85)).toBe(true);
    expect(filterTemplates(recs, { level: "All", domain: "All", atsOnly: false })).toHaveLength(28);
  });
});

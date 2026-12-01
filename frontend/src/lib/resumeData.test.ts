import { describe, expect, it } from "vitest";

import { applyImprove, blankData, completeness, localAts, normalize, sampleData, splitList, stepDone, stripTags, toPlainText } from "./resumeData";

describe("toPlainText", () => {
  it("renders every section as plain lines", () => {
    const text = toPlainText(sampleData());
    const lines = text.split("\n");
    expect(lines[0]).toBe("Priya Raman");
    expect(lines[1]).toBe("Senior Build & Release Engineer");
    expect(text).toContain("SUMMARY");
    expect(text).toContain("Build & Release Lead, Fabrikam Retail (2020 - Present)");
    expect(text).toContain("• Led the Azure migration, cutting hosting costs by 35%");
    expect(text).toContain("EDUCATION\nB.E. Computer Science, Anna University (2012 - 2016) · 8.1 CGPA");
    expect(text).toContain("SKILLS: Jenkins, Azure DevOps, OpenShift, Python, PowerShell, Splunk");
    expect(text).toContain("CERTIFICATIONS\nMicrosoft Certified: Azure Administrator (Microsoft, 2022)");
    expect(text).toContain("LANGUAGES: English, Tamil");
  });

  it("skips empty sections and strips markup", () => {
    const d = blankData({ name: "Alex" });
    d.summary = "<b>Lead</b> engineer";
    expect(toPlainText(d)).toBe("Alex\n\nSUMMARY\nLead engineer");
    expect(toPlainText(blankData())).toBe("");
  });
});

describe("completeness", () => {
  it("is 0 for a blank resume", () => {
    expect(completeness(blankData())).toBe(0);
  });

  it("counts filled parts out of ten", () => {
    expect(completeness(sampleData())).toBe(100);
    const d = sampleData();
    d.languages = [];
    d.personal.phone = "";
    expect(completeness(d)).toBe(80);
  });
});

describe("localAts", () => {
  it("uses the same ten weighted checks as the backend", () => {
    const r = localAts(sampleData());
    const failing = r.checks.filter((c) => !c.ok).map((c) => c.id);
    expect(failing).toEqual(expect.arrayContaining(["bullets_count", "quantified", "verbs", "spelling", "skills"]));
    expect(r.stats.typos).toEqual(["enviroments"]);
    expect(r.checks.reduce((s, c) => s + c.weight, 0)).toBe(100);
    expect(r.score).toBe(100 - r.checks.filter((c) => !c.ok).reduce((s, c) => s + c.weight, 0));
  });
});

describe("helpers", () => {
  it("normalize fills missing fields", () => {
    const d = normalize({ personal: { name: "A" } as never, experience: [{ role: "Dev", bullets: "one\ntwo" } as never] });
    expect(d.personal.email).toBe("");
    expect(d.experience[0]!.bullets).toEqual(["one", "two"]);
    expect(d.skills).toEqual([]);
  });

  it("splitList de-duplicates", () => {
    expect(splitList("Go, go, Python,\nAWS, ")).toEqual(["Go", "Python", "AWS"]);
  });

  it("stripTags removes tags and entities", () => {
    expect(stripTags("<b>A</b> &amp; B")).toBe("A & B");
  });

  it("stepDone tracks the minimum per step", () => {
    expect(stepDone(sampleData(), 0)).toBe(true);
    expect(stepDone(blankData(), 0)).toBe(false);
    expect(stepDone(sampleData(), 4)).toBe(true);
  });

  it("applyImprove builds a diff for each kind", () => {
    const d = sampleData();
    expect(applyImprove("summary", d, { before: d.summary, after: "New summary", mode: "rules" })?.next.summary).toBe("New summary");
    expect(applyImprove("skills", d, { before: d.skills, after: ["Terraform", "Python"], mode: "rules" })?.next.skills).toEqual([...d.skills, "Terraform"]);
    expect(applyImprove("bullets", d, { before: [], after: ["Built X", "Led Y"], mode: "rules" }, 1)?.next.experience[1]!.bullets).toEqual(["Built X", "Led Y"]);
    expect(applyImprove("fix_all", d, { before: d, after: { ...d, summary: "Fixed" }, mode: "rules" })?.next.summary).toBe("Fixed");
    expect(applyImprove("skills", d, { before: [], after: ["Python"], mode: "rules" })).toBeNull();
  });
});

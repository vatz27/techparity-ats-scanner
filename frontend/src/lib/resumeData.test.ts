import { describe, expect, it, vi } from "vitest";

import {
  appliedKey,
  applyImprove,
  blankData,
  blankExperience,
  clearSeekerStorage,
  completeness,
  defaultTitle,
  localAts,
  namedFor,
  normalize,
  printablePhone,
  readApplied,
  resumeGaps,
  sampleData,
  splitList,
  stepDone,
  stripTags,
  textToResumeData,
  toPlainText,
  unlinkedAudits,
  writeApplied,
} from "./resumeData";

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

  it("keeps a role that has bullets or dates but no title or company", () => {
    const d = blankData({ name: "Alex" });
    d.experience = [
      { ...blankExperience(), role: "Senior Engineer", company: "Acme", start: "2020", current: true, bullets: ["Built APIs"] },
      { ...blankExperience(), start: "2016", end: "2020", bullets: ["Developed Python Django services"] },
      { ...blankExperience(), bullets: ["Ran releases"] },
      blankExperience(),
    ];
    expect(toPlainText(d)).toBe(
      "Alex\n\nEXPERIENCE\nSenior Engineer, Acme (2020 - Present)\n• Built APIs\n\n2016 - 2020\n• Developed Python Django services\n\n• Ran releases",
    );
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

describe("textToResumeData", () => {
  it("reads a saved resume's text back into builder sections, with no API call", () => {
    const d = textToResumeData(toPlainText(sampleData()));
    expect(d.personal.name).toBe("Priya Raman");
    expect(d.personal.headline).toBe("Senior Build & Release Engineer");
    expect(d.personal.email).toContain("@");
    expect(d.summary).not.toBe("");
    expect(d.experience[0]).toMatchObject({ role: "Build & Release Lead", company: "Fabrikam Retail", current: true });
    expect(d.experience[0]!.bullets).toContain("Led the Azure migration, cutting hosting costs by 35%");
    expect(d.skills).toEqual(expect.arrayContaining(["Jenkins", "Python"]));
    expect(d.languages).toEqual(["English", "Tamil"]);
    expect(d.education[0]!.degree).toBe("B.E. Computer Science");
  });

  it("reads a project's organisation from the scan text's \"Name · Org\" line", () => {
    const d = textToResumeData("Pat Lee\nPROJECTS\nBilling Portal · Acme Bank\n• Built invoice APIs");
    expect(d.projects).toEqual([expect.objectContaining({ name: "Billing Portal", org: "Acme Bank", responsibilities: ["Built invoice APIs"] })]);
  });
});

describe("unlinkedAudits", () => {
  it("leaves out audits already listed as their builder resume", () => {
    expect(unlinkedAudits([{ id: 1, resume_id: 4 }, { id: 2, resume_id: null }, { id: 3 }]).map((a) => a.id)).toEqual([2, 3]);
  });
});

describe("applied jobs storage", () => {
  it("keys marks by account and clears every account's on sign-out", () => {
    const store = new Map<string, string>([["techparity-applied-jobs", "{}"], ["other", "keep"]]);
    const fake = {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => void store.set(k, v),
      removeItem: (k: string) => void store.delete(k),
      key: (i: number) => [...store.keys()][i] ?? null,
      get length() {
        return store.size;
      },
    };
    vi.stubGlobal("localStorage", fake);
    try {
      writeApplied(7, { job1: "Priya – Engineer" });
      expect(appliedKey(7)).toBe("techparity-applied-jobs:7");
      expect(readApplied(7)).toEqual({ job1: "Priya – Engineer" });
      expect(readApplied(8)).toEqual({});
      expect(readApplied(undefined)).toEqual({});
      clearSeekerStorage();
      expect([...store.keys()]).toEqual(["other"]);
    } finally {
      vi.unstubAllGlobals();
    }
  });
});

describe("resumeGaps", () => {
  it("finds nothing missing on a complete resume", () => {
    expect(resumeGaps(sampleData())).toEqual([]);
  });

  it("lists what a recruiter expects first, in reading order", () => {
    expect(resumeGaps(blankData())).toEqual([
      "Contact details: an email or a phone number",
      "A 2–3 line summary at the top",
      "Achievements under your jobs",
      "Education",
      "Skills",
    ]);
  });

  it("puts unfilled placeholders first", () => {
    const d = sampleData();
    d.experience = [{ ...d.experience[1]!, bullets: ["Ran containers on OpenShift, improving [metric] by [X%]"] }];
    expect(resumeGaps(d)).toEqual(["2 placeholders to fill in, such as [X%] or [metric]: replace each with your real number"]);
  });

  it("accepts a phone number without an email", () => {
    const d = sampleData();
    d.personal.email = "";
    expect(resumeGaps(d)).toEqual([]);
  });
});

describe("printablePhone", () => {
  it("keeps a real number and drops a year range or a too-short value", () => {
    expect(printablePhone("+91 98765 43210")).toBe("+91 98765 43210");
    expect(printablePhone("2014 - 2019")).toBe("");
    expect(printablePhone("2020 – Present")).toBe("");
    expect(printablePhone("12345")).toBe("");
  });
});

describe("namedFor", () => {
  const asha = { ...blankData(), personal: { ...blankData().personal, name: "Asha Rao", headline: "Nurse" } };

  it("gives an automatic title the new person's name", () => {
    expect(namedFor(defaultTitle(sampleData()), null, asha)).toBe("Asha Rao – Nurse");
    expect(namedFor(defaultTitle(sampleData()), sampleData(), asha)).toBe("Asha Rao – Nurse");
  });

  it("keeps a title the user typed", () => {
    expect(namedFor("For Acme", sampleData(), asha)).toBe("For Acme");
  });
});

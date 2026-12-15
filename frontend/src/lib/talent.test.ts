import { describe, expect, it } from "vitest";

import {
  applyFix,
  applySuggestion,
  canApply,
  candidateName,
  commonMissing,
  csvCell,
  daysUntil,
  displayName,
  employerLabel,
  filterByThreshold,
  fitBand,
  sortCandidates,
  thresholdCounts,
  toTalentCsv,
  uploadNote,
  yearsAsked,
} from "./talent";
import type { JdSuggestion, MatchCandidate } from "./talentTypes";

describe("uploadNote", () => {
  it("says what happened to each file and names a possible duplicate", () => {
    const file = { file: "cv.pdf", ok: true };
    expect(uploadNote(file)).toBe("added");
    expect(uploadNote({ ...file, updated: true })).toBe("updated (same name and email)");
    expect(uploadNote({ ...file, same_email_as: "Priya Nair" })).toContain("Priya Nair has the same email");
    expect(uploadNote({ ...file, same_email_as: "Priya Nair" }, true)).not.toContain("Priya");
    expect(uploadNote({ file: "x.exe", ok: false, error: "Unsupported file" })).toBe("Unsupported file");
  });
});

const cand = (over: Partial<MatchCandidate> = {}): MatchCandidate => ({
  resume_id: 1,
  name: "Asha Rao",
  email: "asha@example.com",
  origin: "Referral",
  status: "new",
  overall: 70,
  recruiter: 72,
  ats: 60,
  must_met: 5,
  must_total: 7,
  domain_fit: "same",
  years: { total: 8, relevant: 6, required: 7, verdict: "short", short_by: 1 },
  matched: ["Java"],
  equivalent: [],
  missing_must: ["Kafka"],
  verdict: "Tailor first",
  why: "5/7 must-haves, missing Kafka",
  flags: [],
  ...over,
});

describe("employerLabel", () => {
  it("maps seeker verdicts to employer wording and never says Skip", () => {
    expect(employerLabel("Apply now")).toBe("Strong");
    expect(employerLabel("Tailor first")).toBe("Good");
    expect(employerLabel("Stretch")).toBe("Stretch");
    expect(employerLabel("Skip")).toBe("Low");
    expect(employerLabel("Reject", 90)).toBe("Strong");
    expect(employerLabel("whatever")).toBe("Low");
  });

  it("follows the score when there is one, so a 68% candidate is Good even if the seeker verdict was Skip", () => {
    expect(employerLabel("Skip", 68)).toBe("Good");
    expect(employerLabel("Apply now", 40)).toBe("Low");
  });

  it("bands fit at 80 / 65 / 50", () => {
    expect(fitBand(80).label).toBe("Strong");
    expect(fitBand(79).label).toBe("Good");
    expect(fitBand(65).label).toBe("Good");
    expect(fitBand(50).label).toBe("Stretch");
    expect(fitBand(49).label).toBe("Low");
  });
});

describe("blind mode", () => {
  it("hides names until shortlisted or blind mode is off", () => {
    expect(candidateName(cand({ resume_id: 12 }), true)).toBe("Candidate #12");
    expect(candidateName(cand({ resume_id: 12, status: "rejected" }), true)).toBe("Candidate #12");
    expect(candidateName(cand({ status: "shortlisted" }), true)).toBe("Asha Rao");
    expect(candidateName(cand({ status: "hired" }), true)).toBe("Asha Rao");
    expect(candidateName(cand(), false)).toBe("Asha Rao");
    expect(displayName({ id: 3, name: "  ", status: "new" }, false)).toBe("Candidate #3");
  });
});

describe("filterByThreshold", () => {
  const list = [cand({ resume_id: 1, overall: 85 }), cand({ resume_id: 2, overall: 62 }), cand({ resume_id: 3, overall: 40 })];

  it("filters on overall and names the closest one below", () => {
    const r = filterByThreshold(list, 65);
    expect(r.shown.map((c) => c.resume_id)).toEqual([1]);
    expect(r.hidden).toBe(2);
    expect(r.closest?.resume_id).toBe(2);
  });

  it("keeps the closest even when nothing passes", () => {
    const r = filterByThreshold(list, 80 as const);
    expect(r.shown).toHaveLength(1);
    const none = filterByThreshold([cand({ overall: 30 }), cand({ resume_id: 9, overall: 45 })], 80);
    expect(none.shown).toEqual([]);
    expect(none.closest?.resume_id).toBe(9);
  });

  it("All shows everyone", () => {
    expect(filterByThreshold(list, 0).shown).toHaveLength(3);
    expect(thresholdCounts(list)).toEqual({ 80: 1, 65: 1, 50: 2, 0: 3 });
  });
});

describe("sortCandidates", () => {
  const a = cand({ resume_id: 1, overall: 70, years: { total: 3, relevant: 2, required: null, verdict: null, short_by: 0 } });
  const b = cand({ resume_id: 2, overall: 90, years: { total: 5, relevant: 4, required: null, verdict: null, short_by: 0 } });
  const c = cand({ resume_id: 3, overall: 70, must_met: 6, years: { total: 9, relevant: 9, required: null, verdict: null, short_by: 0 } });

  it("sorts by fit, then must-haves", () => {
    expect(sortCandidates([a, b, c], "fit").map((x) => x.resume_id)).toEqual([2, 3, 1]);
  });
  it("sorts by relevant years", () => {
    expect(sortCandidates([a, b, c], "years").map((x) => x.resume_id)).toEqual([3, 2, 1]);
  });
  it("sorts by recency using upload time when given", () => {
    expect(sortCandidates([a, b, c], "recent").map((x) => x.resume_id)).toEqual([3, 2, 1]);
    const at = { 1: "2026-11-20T00:00:00Z", 2: "2026-01-01T00:00:00Z", 3: "2026-05-01T00:00:00Z" };
    expect(sortCandidates([a, b, c], "recent", at).map((x) => x.resume_id)).toEqual([1, 3, 2]);
  });
  it("does not mutate the input", () => {
    const input = [a, b];
    sortCandidates(input, "fit");
    expect(input[0]).toBe(a);
  });
});

describe("commonMissing", () => {
  it("counts each term once per candidate, case-insensitively", () => {
    const r = commonMissing([
      cand({ missing_must: ["Kafka", "kafka", "Go"] }),
      cand({ missing_must: ["KAFKA"] }),
      cand({ missing_must: [] }),
    ]);
    expect(r[0]).toEqual({ term: "Kafka", count: 2, share: 2 / 3 });
    expect(r[1]?.term).toBe("Go");
  });
});

describe("CSV", () => {
  it("escapes quotes, commas, newlines and formulas", () => {
    expect(csvCell('say "hi", ok')).toBe('"say ""hi"", ok"');
    expect(csvCell("a\nb")).toBe('"a\nb"');
    expect(csvCell("=HYPERLINK(1)")).toBe("'=HYPERLINK(1)");
    expect(csvCell(-3)).toBe("-3");
    expect(csvCell(null)).toBe("");
  });

  it("includes why and years and respects blind mode", () => {
    const csv = toTalentCsv([cand({ resume_id: 7, why: "5/7 must-haves, missing Kafka" })], true);
    const [header, row] = csv.split("\n");
    expect(header).toContain("Why");
    expect(header).toContain("Relevant years");
    expect(row).toContain("Candidate #7");
    expect(row).not.toContain("Asha");
    expect(row).toContain('"5/7 must-haves, missing Kafka"');
    expect(row).toContain("short by 1");
    expect(row).toContain("Good");
    expect(row).not.toMatch(/Skip|Reject/);
  });
});

describe("JD fixes", () => {
  const jd = "Rockstar Developer\nMust have 10+ years React (5 years old)\nWork with ninjas";

  it("applies word, line, prepend and append ops", () => {
    expect(applyFix(jd, { op: "word", find: "rockstar", to: "Senior" })).toMatch(/^Senior Developer/);
    expect(applyFix(jd, { op: "line", find: "10+ years React", to: "4+ years React" })).toContain("\n4+ years React\n");
    expect(applyFix(jd, { op: "line", find: "ninjas", to: "" }).split("\n")).toHaveLength(2);
    expect(applyFix(jd, { op: "prepend", to: "About us" }).startsWith("About us\n")).toBe(true);
    expect(applyFix(jd, { op: "append", to: "Salary: 30-40 LPA" }).endsWith("Salary: 30-40 LPA")).toBe(true);
    expect(applyFix(jd, { op: "word", find: "missing", to: "x" })).toBe(jd);
  });

  it("knows when a suggestion is already applied", () => {
    const s: JdSuggestion = { id: "s1", severity: "medium", title: "t", desc: "d", fixes: [{ op: "word", find: "ninjas", to: "engineers" }] };
    const fixed = applySuggestion(jd, s);
    expect(canApply(jd, s)).toBe(true);
    expect(canApply(fixed, s)).toBe(false);
  });
});

describe("daysUntil", () => {
  it("rounds up and floors at zero", () => {
    const now = Date.parse("2026-11-28T00:00:00Z");
    expect(daysUntil("2026-12-01T12:00:00Z", now)).toBe(4);
    expect(daysUntil("2026-01-01T00:00:00Z", now)).toBe(0);
  });
});

describe("yearsAsked", () => {
  it("names the requirement, so a row never reads 6y short of 6y", () => {
    expect(yearsAsked({ required: 6, label: "6+ years C#" })).toBe("6+ years C#");
    expect(yearsAsked({ required: 6 })).toBe("6+ years");
    expect(yearsAsked({ required: null })).toBe("–");
  });
});

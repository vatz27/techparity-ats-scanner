import { describe, expect, it } from "vitest";

import {
  DEFAULT_COLUMNS,
  LOG_MODE_NOTE,
  canEmail,
  emailResultMessage,
  enhancedMessage,
  fillTemplate,
  fixable,
  highlightParts,
  hiringStats,
  htmlToText,
  jdPreview,
  jobLocation,
  jobStatusLabel,
  parseColumnPrefs,
  postingNote,
  profileName,
  savedJobMessage,
  textToHtml,
  visibleColumns,
  wordCount,
} from "./hiring";

describe("job grid columns", () => {
  it("defaults to no optional columns", () => {
    expect(parseColumnPrefs(null)).toEqual(DEFAULT_COLUMNS);
    expect(visibleColumns(DEFAULT_COLUMNS)).toEqual([]);
  });
  it("keeps known boolean keys and ignores the rest", () => {
    const prefs = parseColumnPrefs(JSON.stringify({ quality: true, updated: "yes", bogus: true }));
    expect(prefs.quality).toBe(true);
    expect(prefs.updated).toBe(false);
    expect(visibleColumns(prefs).map((c) => c.key)).toEqual(["quality"]);
  });
  it("survives corrupt storage", () => {
    expect(parseColumnPrefs("{not json")).toEqual(DEFAULT_COLUMNS);
  });
  it("returns columns in their fixed order", () => {
    const prefs = { ...DEFAULT_COLUMNS, updated: true, ranked: true };
    expect(visibleColumns(prefs).map((c) => c.key)).toEqual(["ranked", "updated"]);
  });
});

describe("text helpers", () => {
  it("turns editor HTML into plain text", () => {
    expect(htmlToText("<p><b>About</b></p><ul><li>C# &amp; .NET</li><li>Azure</li></ul>")).toBe("About\n• C# & .NET\n• Azure");
  });
  it("starts a new line at an opening block tag, as Chrome saves a typed JD", () => {
    const chrome = "Senior Backend Engineer<div>We build payment services.</div><div>Requirements: 5+ years of Python</div>";
    expect(htmlToText(chrome)).toBe("Senior Backend Engineer\nWe build payment services.\nRequirements: 5+ years of Python");
    expect(htmlToText("intro<p>para</p>a<br>b<h2>Head</h2><ul><li>one</li></ul>end")).toBe("intro\npara\na\nb\nHead\n• one\nend");
    expect(htmlToText("<b>Bold</b> and <span>inline</span> stay together")).toBe("Bold and inline stay together");
  });
  it("turns plain text into paragraphs and lists", () => {
    expect(textToHtml("Role\n- One\n- Two <x>\nEnd")).toBe("<p>Role</p><ul><li>One</li><li>Two &lt;x&gt;</li></ul><p>End</p>");
  });
  it("previews the first 100 characters", () => {
    const long = "word ".repeat(40);
    const p = jdPreview(long);
    expect(p.more).toBe(true);
    expect(p.text.length).toBeLessThanOrEqual(100);
    expect(jdPreview("short JD")).toEqual({ text: "short JD", more: false });
  });
  it("counts words", () => {
    expect(wordCount("  one two\nthree ")).toBe(3);
  });
  it("highlights keywords case-insensitively, longest first", () => {
    const parts = highlightParts("Use ASP.NET Core and .net", ["ASP.NET Core", ".NET"]);
    expect(parts.filter((p) => p.hit).map((p) => p.text)).toEqual(["ASP.NET Core", ".net"]);
    expect(parts.map((p) => p.text).join("")).toBe("Use ASP.NET Core and .net");
  });
});

describe("jobs", () => {
  it("formats the location", () => {
    expect(jobLocation("India", " Chennai ")).toBe("Chennai, India");
    expect(jobLocation("India", "")).toBe("India");
  });
  const now = new Date(2026, 11, 1);
  it("counts open jobs (not Completed, not expired) and strong fits, null before any scoring", () => {
    expect(
      hiringStats(
        [
          { status: "Open", expiry_date: "2026-12-31", strong: 2 },
          { status: "Draft", expiry_date: null, strong: null },
          { status: "Open", expiry_date: "2026-11-30", strong: 0 },
          { status: "Completed", expiry_date: null, strong: 1 },
        ],
        now,
      ),
    ).toEqual({ openJobs: 2, strongFits: 3 });
    expect(hiringStats([{ status: "Open", expiry_date: null, strong: null }], now).strongFits).toBeNull();
  });
  it("shows Expired once the expiry date has passed and stops outreach", () => {
    const expired = { status: "Open" as const, expiry_date: "2026-11-30" };
    expect(jobStatusLabel(expired, now)).toBe("Expired");
    expect(jobStatusLabel({ status: "Open", expiry_date: "2026-12-01" }, now)).toBe("Open");
    expect(jobStatusLabel({ status: "Completed", expiry_date: "2026-11-30" }, now)).toBe("Completed");
    expect(canEmail(expired, now)).toBe(false);
    expect(canEmail({ status: "Completed", expiry_date: null }, now)).toBe(false);
    expect(canEmail({ status: "In Progress", expiry_date: null }, now)).toBe(true);
  });
  it("words the save toast by status", () => {
    expect(savedJobMessage({ role: "Dev", status: "Draft", expiry_date: null }, now)).toBe('Saved "Dev" as a draft');
    expect(savedJobMessage({ role: "Dev", status: "Open", expiry_date: null }, now)).toBe('Saved "Dev" (Open)');
    expect(savedJobMessage({ role: "Dev", status: "Completed", expiry_date: null }, now)).toBe('Saved "Dev" as Completed');
    expect(savedJobMessage({ role: "Dev", status: "Open", expiry_date: "2026-01-01" }, now)).toMatch(/shows as Expired/);
    expect(savedJobMessage({ role: "Dev", status: "Open", expiry_date: null }, now)).not.toMatch(/Reviewed/);
  });
});

describe("enhance", () => {
  it("claims AI only when Claude did the rewrite", () => {
    expect(enhancedMessage("claude")).toMatch(/with AI/);
    expect(enhancedMessage("rules")).toMatch(/AI isn't available/);
  });
});

describe("suggested profiles", () => {
  it("offers Apply fix only for suggestions with a fix", () => {
    const s = (id: string, fixes: unknown[]) => ({ id, severity: "low" as const, title: id, desc: "", evidence: [], fixes });
    expect(fixable([s("a", [{ op: "append", to: "x" }]), s("b", [])]).map((x) => x.id)).toEqual(["a"]);
  });
  it("hides names in blind mode until the person was contacted", () => {
    const pool = { key: "pool:12", source: "pool" as const, name: "Priya Nair", contacted: false };
    expect(profileName(pool, true)).toBe("Candidate #12");
    expect(profileName({ ...pool, contacted: true }, true)).toBe("Priya Nair");
    expect(profileName(pool, false)).toBe("Priya Nair");
    expect(profileName({ ...pool, key: "platform:3", source: "platform" }, true)).toBe("TechParity Candidate #3");
  });
  it("says when SMTP isn't set up instead of claiming the email was sent", () => {
    expect(emailResultMessage("Priya", { mode: "log" })).toContain(LOG_MODE_NOTE);
    expect(emailResultMessage("Priya", { mode: "log" })).not.toMatch(/sent/);
    expect(emailResultMessage("Priya", { mode: "smtp" })).toMatch(/^Email sent to Priya/);
  });
});

describe("fillTemplate", () => {
  it("fills every placeholder and leaves unknown ones", () => {
    const out = fillTemplate("Hi {first_name}, {role} at {company} in {location}: {matched_skills}. {from_name} {other}", {
      candidate: "Meera Iyer",
      role: ".NET Developer",
      company: "Northwind",
      location: "Chennai, India",
      matched: ["C#", ".NET 8", "ASP.NET Core", "Azure"],
      from_name: "Alex",
    });
    expect(out).toBe("Hi Meera, .NET Developer at Northwind in Chennai, India: C#, .NET 8 and ASP.NET Core. Alex {other}");
  });
  it("fills skills like the server: short names only, the role when none match", () => {
    const vars = { candidate: "", role: "DevOps Engineer", company: "X", location: "Dubai", matched: [] as string[], from_name: "A" };
    expect(fillTemplate("Hi {first_name}, your experience with {matched_skills}.", vars)).toBe("Hi there, your experience with DevOps Engineer.");
    const long = { ...vars, matched: ["DevOps", "4+ years in DevOps or platform…", "Azure"] };
    expect(fillTemplate("{matched_skills}", long)).toBe("DevOps and Azure");
  });
});

describe("posting note", () => {
  it("counts applicants of a posted job", () => {
    expect(postingNote({ posted: true, applicants: 0 })).toBe("0 applicants");
    expect(postingNote({ posted: true, applicants: 1 })).toBe("1 applicant");
    expect(postingNote({ posted: true, applicants: 3 })).toBe("3 applicants");
  });
  it("says when job seekers can't see the job", () => {
    expect(postingNote({ posted: false, applicants: 2 })).toBe("Not posted to job seekers");
  });
});

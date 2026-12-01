import { describe, expect, it } from "vitest";

import {
  DEFAULT_COLUMNS,
  fillTemplate,
  highlightParts,
  hiringStats,
  htmlToText,
  jdPreview,
  jobLocation,
  parseColumnPrefs,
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
  it("counts open jobs (not Completed) and strong matches", () => {
    expect(
      hiringStats([
        { status: "Open", strong: 2 },
        { status: "Draft", strong: 0 },
        { status: "Completed", strong: 1 },
      ]),
    ).toEqual({ openJobs: 2, strong: 3 });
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
});

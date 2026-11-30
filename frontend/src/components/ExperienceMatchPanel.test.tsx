import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { ExperienceMatchPanel, gapText } from "./ExperienceMatchPanel";
import type { ExperienceMatch } from "@/lib/experience";

// Drop the comment markers React puts between adjacent text nodes.
const render = (node: Parameters<typeof renderToStaticMarkup>[0]) => renderToStaticMarkup(node).replace(/<!-- -->/g, "");

const experience = (over: Partial<ExperienceMatch> = {}): ExperienceMatch => ({
  total_years: 8.4,
  relevant_years: 6.5,
  internship_years: 0.5,
  source: "dated",
  stated_years: null,
  required_years: 7,
  verdict: "short",
  short_by: 0.5,
  gaps: [{ from: "2019-03", to: "2020-01", months: 10 }],
  roles: [
    { line: 12, title: "Senior Java Dev", start: "2021-01", end: "present", kind: "job", relevant: true },
    { line: 30, title: "Summer Intern", start: "2015-06", end: "2015-12", kind: "intern", relevant: false },
  ],
  lines: [
    { requirement_id: "R7", label: "7+ years overall", term: null, required: 7, have: 6.5, basis: "relevant", verdict: "short", short_by: 0.5 },
    { requirement_id: "R3", label: "5+ years Java", term: "Java", required: 5, have: 6.1, basis: "skill", last_used: "present", verdict: "meets", short_by: 0 },
  ],
  ...over,
});

describe("gapText", () => {
  it("states the gap neutrally", () => {
    expect(gapText({ from: "2019-03", to: "2020-01", months: 10 })).toBe("10-month gap 2019–2020 — not penalised");
    expect(gapText({ from: "2016-01", to: "2018-06", months: 29 })).toBe("2-year gap 2016–2018 — not penalised");
  });
});

describe("ExperienceMatchPanel", () => {
  it("renders the bar, each verdict, roles and gaps", () => {
    const html = render(<ExperienceMatchPanel experience={experience()} />);
    expect(html).toContain("Years of experience match");
    expect(html).toContain("0.5y short");
    expect(html).toContain("Meets");
    expect(html).toContain("Senior Java Dev");
    expect(html).toContain("Internship");
    expect(html).toContain("Relevant");
    expect(html).toContain("10-month gap 2019–2020 — not penalised");
    expect(html).not.toContain("est.");
  });

  it("marks years from a summary line as estimated", () => {
    const html = render(
      <ExperienceMatchPanel experience={experience({ source: "stated", stated_years: 12, roles: [], gaps: [] })} />,
    );
    expect(html).toContain("est.");
    expect(html).toContain("12+ years");
  });

  it("handles a resume with nothing dated and a job that states no years", () => {
    const html = render(
      <ExperienceMatchPanel
        experience={experience({
          source: "none",
          total_years: 0,
          relevant_years: 0,
          internship_years: 0,
          required_years: null,
          verdict: null,
          gaps: [],
          roles: [],
          lines: [],
        })}
      />,
    );
    expect(html).toContain("could not be measured");
    expect(html).not.toContain("Roles counted");
    expect(html).not.toContain("not penalised");
  });

  it("survives missing lists from a partial payload", () => {
    const partial = { ...experience(), gaps: undefined, roles: undefined, lines: undefined } as unknown as ExperienceMatch;
    expect(() => render(<ExperienceMatchPanel experience={partial} />)).not.toThrow();
  });
});

import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { SkillYearsTable, lastUsedText } from "./SkillYearsTable";
import type { ExperienceLine } from "@/lib/experience";

// Drop the comment markers React puts between adjacent text nodes.
const render = (node: Parameters<typeof renderToStaticMarkup>[0]) => renderToStaticMarkup(node).replace(/<!-- -->/g, "");

const line = (over: Partial<ExperienceLine> = {}): ExperienceLine => ({
  requirement_id: "R3",
  label: "5+ years Java",
  term: "Java",
  required: 5,
  have: 6.1,
  basis: "skill",
  equivalent_years: 0,
  last_used: "present",
  listed_only: false,
  verdict: "meets",
  short_by: 0,
  ...over,
});

describe("lastUsedText", () => {
  it("reads present as current and a month as its year", () => {
    expect(lastUsedText("present")).toBe("current");
    expect(lastUsedText("2021-06")).toBe("last used 2021");
    expect(lastUsedText(null)).toBeNull();
    expect(lastUsedText(undefined)).toBeNull();
  });
});

describe("SkillYearsTable", () => {
  it("renders nothing without lines", () => {
    expect(render(<SkillYearsTable lines={[]} />)).toBe("");
  });

  it("shows a requirement the JD repeats only once", () => {
    const html = render(<SkillYearsTable lines={[line(), line({ requirement_id: "R9" })]} />);
    expect(html.split("5+ years Java").length - 1).toBeLessThanOrEqual(1);
  });

  it("shows the term, years against the need, and current use", () => {
    const html = render(<SkillYearsTable lines={[line()]} />);
    expect(html).toContain("Java");
    expect(html).toContain("6.1y");
    expect(html).toContain("/ 5+");
    expect(html).toContain("current");
    expect(html).toContain("Meets");
  });

  it("uses the label for an overall need and says how short it is", () => {
    const html = render(
      <SkillYearsTable
        lines={[
          line({
            requirement_id: "R7",
            label: "7+ years overall",
            term: null,
            basis: "relevant",
            required: 7,
            have: 6.5,
            last_used: null,
            verdict: "short",
            short_by: 0.5,
          }),
        ]}
      />,
    );
    expect(html).toContain("7+ years overall");
    expect(html).toContain("0.5y short");
    expect(html).toContain("text-danger-fg");
  });

  it("marks equivalent years in the info colour and listed-only skills in the warning colour", () => {
    const html = render(
      <SkillYearsTable
        lines={[
          line({ requirement_id: "R4", term: "Kubernetes", equivalent_years: 2, last_used: "2021-03" }),
          line({ requirement_id: "R5", term: "Kafka", have: 0, listed_only: true, last_used: null, verdict: "short", short_by: 5 }),
        ]}
      />,
    );
    expect(html).toMatch(/text-info-fg[^>]*>≈ 2y via equivalent/);
    expect(html).toContain("last used 2021");
    expect(html).toContain('text-warning-fg">listed only, not shown in a role');
  });
});

import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { ResumeHealth } from "./ResumeHealth";
import type { HealthCheck, Metrics, ResumeHealth as Health } from "@/lib/types";

const check = (id: string, group: HealthCheck["group"], status: HealthCheck["status"], fix = ""): HealthCheck => ({
  id,
  group,
  label: id,
  status,
  detail: `${id} detail`,
  fix,
});

const health = (extra: Partial<Health> = {}): Health => ({
  checks: [
    check("contact", "parse", "pass", "unused fix"),
    check("tables", "parse", "warn", "Move skills out of tables"),
    check("title_match", "title", "fail", "Never claim a title you haven't held"),
    check("numbers", "bullets", "pass"),
  ],
  title_match: { jd_title: "QA Lead", resume_title: "Tester", status: "fail" },
  bullets: { total: 4, with_numbers: 2, examples: [{ line: 9, text: "Responsible for testing", issue: "Weak opener" }] },
  file_checked: true,
  ...extra,
});

const render = (m: Partial<Metrics>) => renderToStaticMarkup(<ResumeHealth m={m as Metrics} />);

describe("ResumeHealth", () => {
  it("renders nothing for versions saved before it", () => {
    expect(render({})).toBe("");
  });

  it("shows the three groups, says it never scores, and shows fixes only for problems", () => {
    const html = render({ health: health() });
    for (const text of ["Parse check", "Job title match", "Bullet strength", "never change your scores", "2 to check"]) {
      expect(html).toContain(text);
    }
    expect(html).toContain("Move skills out of tables");
    expect(html).not.toContain("unused fix");
    expect(html).toContain("Line 10: Responsible for testing");
    expect(html).not.toContain("Upload a PDF or DOCX");
  });

  it("asks for a file when the layout wasn't checked", () => {
    expect(render({ health: health({ file_checked: false }) })).toContain("Upload a PDF or DOCX");
  });
});

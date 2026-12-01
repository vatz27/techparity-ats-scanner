import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { CoverLetterDialog, CoverLetterView, wordCount } from "./CoverLetter";
import type { Audit, AuditVersion, CoverLetter } from "@/lib/types";

const letter: CoverLetter = {
  version_label: "v1.1",
  role: "Senior Platform Engineer",
  text: "Dear Hiring Manager,\n\nOn Terraform: I wrote Terraform modules adopted by 12 teams.\n\nSincerely,\nAsha Rao",
  word_count: 16,
  claims: [
    { requirement_id: "R2", label: "Terraform", status: "met", line: 8, evidence: "Wrote Terraform modules adopted by 12 teams" },
    { requirement_id: "R1", label: "Kubernetes", status: "equivalent", line: 7, evidence: "Managed 40+ OpenShift clusters" },
  ],
  ramping: "Angular",
};

const view = (props: Partial<Parameters<typeof CoverLetterView>[0]> = {}) =>
  renderToStaticMarkup(<CoverLetterView letter={letter} text={letter.text} onTextChange={() => undefined} {...props} />);

describe("CoverLetterView", () => {
  it("shows the draft in an editable textarea with its word count", () => {
    const html = view();
    expect(html).toContain("<textarea");
    expect(html).toContain("On Terraform: I wrote Terraform modules adopted by 12 teams.");
    expect(html).toContain("Draft for the Senior Platform Engineer role");
    expect(html).toContain("16 words");
  });

  it("counts the edited text, not the draft", () => {
    expect(view({ text: "Two words" })).toContain("2 words");
  });

  it("lists each cited resume line and the honest ramping-up skill", () => {
    const html = view();
    expect(html).toContain("Line 9: “Wrote Terraform modules adopted by 12 teams”");
    expect(html).toContain("Kubernetes<span class=\"font-normal text-slate-400\"> (equivalent)</span>");
    expect(html).toContain("still ramping up: Angular");
  });

  it("says so when there was nothing to cite", () => {
    const html = view({ letter: { ...letter, claims: [], ramping: null } });
    expect(html).toContain("makes no claims");
    expect(html).not.toContain("ramping up:");
  });
});

describe("CoverLetterDialog", () => {
  it("shows a loading state until the draft arrives, with no download buttons yet", () => {
    const version = { id: 2, label: "v1.1" } as AuditVersion;
    const audit = { id: 9, title: "Platform", versions: [version] } as Audit;
    const html = renderToStaticMarkup(<CoverLetterDialog audit={audit} version={version} onClose={() => undefined} />);
    expect(html).toContain("Cover letter draft");
    expect(html).toContain('aria-label="Loading cover letter"');
    expect(html).not.toContain("Download .docx");
  });
});

describe("wordCount", () => {
  it("counts words across lines and spacing", () => {
    expect(wordCount("  Dear  Hiring\n\nManager, ")).toBe(3);
    expect(wordCount("")).toBe(0);
  });
});

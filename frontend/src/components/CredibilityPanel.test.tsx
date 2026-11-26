import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { CredibilityPanel, credibilitySummary, ListedAfterNo } from "./CredibilityPanel";
import type { Credibility } from "@/lib/types";

const flag = (kind: Credibility["flags"][number]["kind"], line: number | null, requirement_id: string | null = null) => ({
  kind,
  line,
  requirement_id,
  term: null,
  message: `${kind} message`,
  fix: `${kind} fix`,
});

const credibility: Credibility = {
  flags: [flag("unsupported_claim", 5, "R1"), flag("unsupported_claim", 5, "R2"), flag("jd_copy", null, "R3")],
  unsupported_count: 2,
};

describe("CredibilityPanel", () => {
  it("summarises with plain counts, not a score", () => {
    expect(credibilitySummary(credibility)).toBe("2 skills listed but not backed by a role · 1 line copied from the job ad");
    expect(credibilitySummary({ flags: [flag("legacy_block", 3)], unsupported_count: 0 })).toBe("");
  });

  it("links each flag to its resume line, or its requirement when it has no line", () => {
    const html = renderToStaticMarkup(<CredibilityPanel credibility={credibility} onShow={() => {}} />);
    expect(html).toContain("Line 6");
    expect(html).toContain(">R3</button>");
    expect(html).toContain("unsupported_claim fix");
  });

  it("offers Check-in for a skill listed but not shown, only when Check-in is available", () => {
    const html = renderToStaticMarkup(<CredibilityPanel credibility={credibility} onShow={() => {}} onBackUp={() => {}} />);
    expect(html.match(/>Back it up</g)).toHaveLength(2);
    expect(renderToStaticMarkup(<CredibilityPanel credibility={credibility} onShow={() => {}} />)).not.toContain("Back it up");
  });

  it("offers Remove line for a skill listed but not shown, next to Back it up", () => {
    const listed: Credibility = { flags: [{ ...flag("unsupported_claim", 1, "R1"), term: "Kubernetes" }], unsupported_count: 1 };
    const lines = ["Asha", "Kubernetes, Terraform"];
    const html = renderToStaticMarkup(<CredibilityPanel credibility={listed} onShow={() => {}} onBackUp={() => {}} onRemove={() => {}} lines={lines} />);
    expect(html).toContain(">Back it up<");
    expect(html).toContain("Remove from line");
    expect(html).toContain('title="Terraform"');
    const only = renderToStaticMarkup(<CredibilityPanel credibility={listed} onShow={() => {}} onRemove={() => {}} lines={["Asha", "Kubernetes"]} />);
    expect(only).toContain(">Remove line<");
    expect(renderToStaticMarkup(<CredibilityPanel credibility={listed} onShow={() => {}} lines={lines} />)).not.toContain("Remove");
  });

  it("says so when there is nothing to flag", () => {
    const html = renderToStaticMarkup(<CredibilityPanel credibility={{ flags: [], unsupported_count: 0 }} onShow={() => {}} />);
    expect(html).toContain("Nothing a recruiter would question");
    expect(html).not.toContain("Credibility flags");
  });

  it("after a No, says the skill is still listed and offers to remove it", () => {
    const listed: Credibility = { flags: [{ ...flag("unsupported_claim", 1, "R1"), term: "Kubernetes" }], unsupported_count: 1 };
    const props = { credibility: listed, lines: ["Asha", "Kubernetes, Terraform"], onRemove: () => {} };
    const html = renderToStaticMarkup(<ListedAfterNo {...props} saidNo={new Set(["R1"])} />);
    expect(html).toContain("You said you haven&#x27;t done Kubernetes, but your resume still lists it");
    expect(html).toContain(">Remove Kubernetes from line 2<");
    expect(renderToStaticMarkup(<ListedAfterNo {...props} saidNo={new Set(["R2"])} />)).toBe("");
  });
});

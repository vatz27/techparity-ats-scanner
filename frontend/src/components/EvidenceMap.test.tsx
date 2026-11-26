import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { EvidenceMap } from "./EvidenceMap";
import type { AuditVersion, Bridge, Metrics } from "@/lib/types";

const metrics = {
  engine: "semantic",
  wording_risk: ["R2"],
  resume_word_count: 12,
  bullets: [
    { id: "R1", text: "Run Kubernetes", score: 100, terms: [{ name: "Kubernetes", status: "exact" }], ai_status: "met", importance: "must", evidence_line: 1 },
    { id: "R2", text: "Terraform", score: 80, terms: [{ name: "Terraform", status: "implicit" }], ai_status: "equivalent", importance: "nice", evidence_line: 2 },
  ],
} as unknown as Metrics;

const version = { id: 1, label: "v1.0", resume_text: "Asha\nRan Kubernetes\nWrote ARM templates", metrics } as AuditVersion;

describe("EvidenceMap", () => {
  it("renders every requirement and every resume line, numbered like the backend", () => {
    const html = renderToStaticMarkup(<EvidenceMap version={version} riskOnly={false} onRiskOnlyChange={() => {}} />);
    expect(html).toContain("Kubernetes");
    expect(html).toContain("Terraform");
    expect(html).toContain('data-line="2"');
    expect(html).toContain("ATS can&#x27;t see it");
  });

  it("the wording-risk filter shows only those requirements", () => {
    const html = renderToStaticMarkup(<EvidenceMap version={version} riskOnly onRiskOnlyChange={() => {}} />);
    expect(html).toContain("Terraform");
    expect(html).not.toContain("Run Kubernetes</span>");
  });

  it("marks a requirement the user said they haven't done", () => {
    const missing = { ...metrics, bullets: [{ ...metrics.bullets[0]!, ai_status: "missing", score: 0 }] } as Metrics;
    const html = renderToStaticMarkup(
      <EvidenceMap version={{ ...version, metrics: missing }} riskOnly={false} onRiskOnlyChange={() => {}} genuineGaps={new Set(["R1"])} />,
    );
    expect(html.match(/You said you haven&#x27;t done this/g)).toHaveLength(1);
  });

  it("a No on a requirement the resume still lists is explained, not shown as a green Met", () => {
    const html = renderToStaticMarkup(<EvidenceMap version={version} riskOnly={false} onRiskOnlyChange={() => {}} genuineGaps={new Set(["R1"])} />);
    expect(html).toContain("Listed on your resume, but you said you haven&#x27;t done it: remove it or back it up");
    expect(html).not.toContain("You said you haven&#x27;t done this");
    expect(html).not.toContain("text-emerald-300\">Met<");
    expect(html).toContain(">Met<");
    const plain = renderToStaticMarkup(<EvidenceMap version={version} riskOnly={false} onRiskOnlyChange={() => {}} />);
    expect(plain).toContain("text-emerald-300\">Met<");
  });

  describe("Parity Bridge", () => {
    const bridge: Bridge = {
      requirement_id: "R2",
      line: 2,
      old: "Wrote ARM templates",
      new: "Wrote ARM templates (comparable to Terraform)",
      why: "ARM templates and Terraform do the same job (Tech KB)",
      source: "parity",
    };
    const bridged = { ...version, metrics: { ...metrics, bridges: [bridge] } } as AuditVersion;

    it("shows the before, the after, the reason and its source on the requirement", () => {
      const html = renderToStaticMarkup(<EvidenceMap version={bridged} riskOnly={false} onRiskOnlyChange={() => {}} onBridge={() => {}} />);
      expect(html).toContain("Bridge wording");
      expect(html).toContain("<del");
      expect(html).toContain("Wrote ARM templates (comparable to Terraform)");
      expect(html).toContain("do the same job (Tech KB)");
      expect(html).toContain(">Accept<");
    });

    it("offers nothing without onBridge (an older version)", () => {
      const html = renderToStaticMarkup(<EvidenceMap version={bridged} riskOnly={false} onRiskOnlyChange={() => {}} />);
      expect(html).not.toContain("Bridge wording");
      expect(html).not.toContain("comparable to");
    });
  });
});

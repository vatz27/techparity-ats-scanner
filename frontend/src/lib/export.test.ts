import { describe, expect, it } from "vitest";

import { buildReportHtml, buildResumeHtml, buildTxtReport, reportFilename, resumeFilename } from "./export";
import type { Audit, AuditVersion, Metrics } from "./types";
import { addedLines, scoreTone } from "./utils";

const metrics: Metrics = {
  engine_version: "2.0",
  overall: 72,
  stack_parity: 80,
  keyword_exactness: 60,
  seniority: 55,
  jd_term_count: 3,
  matched: [{ id: "kubernetes", name: "Kubernetes", category: "DevOps & IaC", status: "exact", found_as: "K8s", via_alias: true }],
  implicit: [{ id: "terraform", name: "Terraform", category: "DevOps & IaC", status: "implicit", found_as: "Bicep", via_term: "ARM templates" }],
  missing: [{ id: "kafka", name: "Kafka", category: "Backend & APIs", status: "missing" }],
  bullets: [{ text: "Kafka <streams> & Kubernetes", score: 50, terms: [{ name: "Kafka", status: "missing" }] }],
  competencies: [{ category: "DevOps & IaC", score: 80, terms: 2 }],
  seniority_signals: [{ label: "Team size", count: 1, target: 3 }],
  recommendations: [{ kind: "terminology", title: "Name Terraform explicitly", detail: "Use <Terraform>." }],
  resume_word_count: 420,
  duration_ms: 3.1,
};

const version: AuditVersion = {
  id: 1,
  label: "v1.2",
  note: "Initial scan",
  jd_text: "jd",
  resume_text: "resume",
  metrics,
  created_at: "2026-11-20T10:00:00Z",
};

const audit: Audit = {
  id: 9,
  title: "Principal Architect <Cloud>",
  owner_id: 1,
  owner_name: "Alex Mercer",
  created_at: version.created_at,
  updated_at: version.created_at,
  versions: [version],
  answers: [],
};

describe("buildTxtReport", () => {
  const txt = buildTxtReport(audit, version);

  it("includes scores and version", () => {
    expect(txt).toContain("Overall match       72%");
    expect(txt).toContain("v1.2 (Initial scan)");
  });

  it("explains alias and parity matches", () => {
    expect(txt).toContain('+ Kubernetes (as "K8s")');
    expect(txt).toContain("~ Terraform (via ARM templates)");
    expect(txt).toContain("- Kafka");
  });
});

describe("vocabulary", () => {
  const semantic: AuditVersion = {
    ...version,
    metrics: {
      ...metrics,
      engine: "semantic",
      views: { ats: 40, recruiter: 70, must_met: 2, must_total: 3 },
      wording_risk: ["R1"],
      bullets: [{ ...metrics.bullets[0]!, id: "R1", ai_status: "equivalent", evidence: ["Ran Kafka"], evidence_line: 4 }],
    },
  };

  it("uses the two views and the real engine name in every export", () => {
    for (const out of [buildTxtReport(audit, semantic), buildReportHtml(audit, semantic)]) {
      expect(out).toContain("Keyword ATS view");
      expect(out).toContain("Recruiter view");
      expect(out).toContain("Local semantic");
      expect(out).not.toMatch(/stack parity|seniority scope/i);
    }
  });

  it("lists wording risk and the evidence line", () => {
    const txt = buildTxtReport(audit, semantic);
    expect(txt).toContain("Keyword ATS view    40%");
    expect(txt).toContain("Must-have coverage  2/3");
    expect(txt).toContain("  ! Kafka");
    expect(txt).toContain('evidence (resume line 5): "Ran Kafka"');
  });

  it("falls back to the old scores for versions without views", () => {
    const txt = buildTxtReport(audit, version);
    expect(txt).toContain("Engine:       Rule engine");
    expect(txt).toContain("Recruiter view      80%");
    expect(txt).toContain("Keyword ATS view    60%");
    expect(txt).not.toMatch(/stack parity|seniority scope/i);
  });
});

describe("buildReportHtml", () => {
  it("escapes user-controlled text", () => {
    const html = buildReportHtml(audit, version);
    expect(html).toContain("Principal Architect &lt;Cloud&gt;");
    expect(html).toContain("Kafka &lt;streams&gt; &amp; Kubernetes");
    expect(html).not.toContain("<Terraform>");
  });
});

describe("resume download", () => {
  const edited = { ...version, resume_text: "Asha <Rao>\nAcme Corp, 2019 - 2024\n\n• Ran Kubernetes & Helm" };

  it("keeps every line as its own escaped paragraph", () => {
    const html = buildResumeHtml(audit, edited);
    expect(html).toContain("<p>Asha &lt;Rao&gt;</p>");
    expect(html).toContain("<p>&nbsp;</p>");
    expect(html).toContain("<p>• Ran Kubernetes &amp; Helm</p>");
    expect(html.match(/<p>/g)).toHaveLength(4);
  });

  it("names the file after the audit and version", () => {
    expect(resumeFilename(audit, version, "txt")).toBe("resume-principal-architect-cloud-v1.2.txt");
  });
});

describe("helpers", () => {
  it("builds a safe filename", () => {
    expect(reportFilename(audit, version, "doc")).toBe("techparity-principal-architect-cloud-v1.2.doc");
  });

  it("finds lines added between versions", () => {
    expect([...addedLines("a\nb", "a\nb\nc\n  d  ")]).toEqual(["c", "d"]);
    expect(addedLines(undefined, "a").size).toBe(0);
  });

  it("maps scores to tones", () => {
    expect([scoreTone(90), scoreTone(60), scoreTone(10)]).toEqual(["good", "fair", "poor"]);
  });
});

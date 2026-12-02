import { describe, expect, it } from "vitest";

import { buildDocx, crc32 } from "./docx";
import {
  atsResumeBlocks,
  buildAtsResumeDocx,
  buildChangesTxt,
  buildReportHtml,
  buildTxtReport,
  bulletText,
  coverLetterParagraphs,
  healthTxt,
  liftTxt,
  reportFilename,
  resumeFilename,
  sectionHeading,
} from "./export";
import type { Audit, AuditVersion, Metrics, ResumeHealth } from "./types";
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
  it("names the file after the audit and version", () => {
    expect(resumeFilename(audit, version, "txt")).toBe("resume-principal-architect-cloud-v1.2.txt");
  });
});

const RESUME = [
  "Asha Rao | asha@example.com",
  "☎ +1 555 010 2030   •   linkedin.com/in/asha   •   Pune, India",
  "Senior Platform Engineer",
  "",
  "PROFESSIONAL SUMMARY:",
  "Platform engineer & <SRE> lead.",
  "",
  "Work Experience",
  "Acme Corp\t\t2019 - 2024",
  "➢ Managed 40+ OpenShift clusters, cutting deploy time by 30%",
  "✓Wrote Terraform modules for 12 teams",
  "- Led a team of 6 🚀",
  "1. Ran on-call for 3 services",
  "•",
  "",
  "",
  "Technical Skills",
  "Kubernetes, Terraform",
  "Education & Certifications",
  "BSc Computer Science, 2015",
  "ATS-ALIGNED SKILLS",
  "• DevOps & IaC: Kafka",
  "",
].join("\n");

describe("ATS-safe resume", () => {
  const blocks = atsResumeBlocks(RESUME);
  const texts = (kind: string) => blocks.filter((b) => b.kind === kind).map((b) => ("text" in b ? b.text : ""));

  it("puts the name, then one contact line, then the headline at the top", () => {
    expect(blocks.slice(0, 3)).toEqual([
      { kind: "title", text: "Asha Rao" },
      { kind: "text", text: "asha@example.com | +1 555 010 2030 | linkedin.com/in/asha | Pune, India" },
      { kind: "text", text: "Senior Platform Engineer" },
    ]);
  });

  it("uses standard headings", () => {
    expect(texts("heading")).toEqual(["Summary", "Experience", "Skills", "Education & Certifications", "Additional Skills"]);
    expect(sectionHeading("Employment History:")).toBe("Experience");
    expect(sectionHeading("Kubernetes, Terraform")).toBeNull();
  });

  it("gives every bullet one marker and keeps its words as written", () => {
    expect(texts("bullet")).toEqual([
      "Managed 40+ OpenShift clusters, cutting deploy time by 30%",
      "Wrote Terraform modules for 12 teams",
      "Led a team of 6",
      "Ran on-call for 3 services",
      "DevOps & IaC: Kafka",
    ]);
    expect(bulletText("2019 - 2024 at Acme")).toBeNull();
    expect(bulletText("-5% churn")).toBeNull();
  });

  it("turns column gaps into separators and drops extra blank lines", () => {
    expect(texts("text")).toContain("Acme Corp | 2019 - 2024");
    expect(texts("text")).toContain("Platform engineer & <SRE> lead.");
    blocks.forEach((b, i) => {
      if (b.kind === "blank") expect(blocks[i - 1]?.kind).not.toMatch(/blank|heading/);
    });
    expect(blocks[blocks.length - 1]?.kind).not.toBe("blank");
  });

  it("writes a single-column .docx with no header, footer, table or icon", () => {
    const xml = new TextDecoder().decode(buildAtsResumeDocx({ ...version, resume_text: RESUME }));
    expect(xml.startsWith("PK")).toBe(true);
    for (const part of ["[Content_Types].xml", "word/document.xml", "word/styles.xml", 'w:ascii="Calibri"', "Heading1"]) {
      expect(xml).toContain(part);
    }
    expect(xml).toContain("Platform engineer &amp; &lt;SRE&gt; lead.");
    expect(xml).not.toMatch(/<w:tbl|<w:hdr|<w:ftr|headerReference|footerReference|<w:txbxContent|<w:drawing|w:num="[2-9]"/);
    expect(xml).not.toMatch(/[➢✓☎🚀]/u);
  });

  it("is deterministic and the zip checksums are standard CRC-32", () => {
    expect(crc32(new TextEncoder().encode("123456789"))).toBe(0xcbf43926);
    const a = buildDocx([{ kind: "text", text: "x" }]);
    expect(buildDocx([{ kind: "text", text: "x" }])).toEqual(a);
  });
});

describe("changes vs original", () => {
  it("lists added and removed lines and the versions in between", () => {
    const v0 = { ...version, id: 1, label: "v1.0", resume_text: "Asha\nRan servers\nWrote docs" };
    const v1 = { ...version, id: 2, label: "v1.1", note: "Skill Check-in: added 1 bullet", resume_text: "Asha\nRan servers\n• Ran Kubernetes" };
    const txt = buildChangesTxt({ ...audit, versions: [v0, v1] }, v1);
    expect(txt).toContain("CHANGES VS ORIGINAL: v1.0 -> v1.1");
    expect(txt).toContain("v1.1  Skill Check-in: added 1 bullet");
    expect(txt).toContain("  + • Ran Kubernetes");
    expect(txt).toContain("  - Wrote docs");
    expect(txt).not.toContain("+ Ran servers");
  });
});

describe("cover letter download", () => {
  it("keeps each line as a paragraph and blank lines as spacing", () => {
    expect(coverLetterParagraphs("Dear Hiring Manager,\n\nI am writing.\n\nSincerely,\nAsha\n")).toEqual([
      { kind: "text", text: "Dear Hiring Manager," },
      { kind: "blank" },
      { kind: "text", text: "I am writing." },
      { kind: "blank" },
      { kind: "text", text: "Sincerely," },
      { kind: "text", text: "Asha" },
    ]);
  });
});

describe("resume health in report exports", () => {
  const health: ResumeHealth = {
    checks: [
      { id: "contact", group: "parse", label: "Contact details", status: "pass", detail: "Email and phone found.", fix: "" },
      { id: "tables", group: "parse", label: "Tables", status: "warn", detail: "1 table.", fix: "Move skills out of tables." },
      { id: "title_match", group: "title", label: "Job title match", status: "fail", detail: "No match.", fix: "Use your real title." },
    ],
    title_match: { jd_title: "Architect", resume_title: "Engineer", status: "fail" },
    bullets: { total: 8, with_numbers: 3, examples: [] },
    file_checked: false,
  };
  const withHealth = { ...version, metrics: { ...metrics, health } };

  it("adds the checks, problems first, with fixes only for problems", () => {
    const txt = buildTxtReport(audit, withHealth);
    expect(txt).toContain("RESUME HEALTH (ADVICE ONLY, NEVER PART OF A SCORE)");
    expect(txt).toContain("[Check] Tables: 1 table.");
    expect(txt).toContain("Fix: Move skills out of tables.");
    expect(txt).toContain("[Fix] Job title match: No match.");
    expect(txt).toContain("Bullets with a number: 3 of 8");
    expect(txt).toContain("wasn't checked");
    expect(txt.indexOf("[Check] Tables")).toBeLessThan(txt.indexOf("[Pass] Contact details"));
    const html = buildReportHtml(audit, withHealth);
    expect(html).toContain("Resume health (advice only, never part of a score)");
    expect(html).toContain("<td>Tables</td><td>Check</td>");
    expect(html).toContain("Use your real title.");
  });

  it("is left out for versions saved before Resume health", () => {
    expect(healthTxt(metrics)).toEqual([]);
    expect(buildTxtReport(audit, version)).not.toContain("RESUME HEALTH");
    expect(buildReportHtml(audit, version)).not.toContain("Resume health");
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

describe("Path to 85% in report exports", () => {
  const lift: Metrics["lift"] = {
    start: 70,
    target: 85,
    ceiling: 100,
    projected: 86,
    reached: true,
    limit: null,
    note: null,
    steps: [
      {
        id: "R1",
        label: "Kafka",
        category: "Backend & APIs",
        importance: "must",
        status: "missing",
        action: "add_evidence",
        action_label: "Add evidence under a role",
        detail: "If you have used Kafka, add a bullet under that role.",
        gain: 9,
        overall_after: 79,
      },
      {
        id: "R2",
        label: "Terraform",
        category: "DevOps & IaC",
        importance: "nice",
        status: "equivalent",
        action: "exact_word",
        action_label: "Use the job's exact word",
        detail: "If you have used Terraform, name it.",
        gain: 7,
        overall_after: 86,
      },
    ],
    strengths: [],
  };
  const withLift = { ...version, metrics: { ...metrics, lift } };

  it("adds the plan to the text and Word reports", () => {
    const txt = buildTxtReport(audit, withLift);
    expect(txt).toContain("PATH TO 85%");
    expect(txt).toContain("Now 72%, target 85%. These steps take it to ~88% (estimate).");
    expect(txt).toContain("1. Kafka (must-have) +9 -> ~81%: Add evidence under a role.");
    const html = buildReportHtml(audit, withLift);
    expect(html).toContain("<h2>Path to 85%</h2>");
    expect(html).toContain("<li>Terraform (nice to have) +7 -&gt; ~88%");
  });

  it("leaves out steps answered No in Check-in, and the section for versions without a plan", () => {
    const said = { ...audit, answers: [{ requirement_id: "R1", label: "Kafka", answer: "no" as const }] };
    expect(buildTxtReport(said, withLift)).not.toContain("Kafka (must-have)");
    expect(liftTxt(audit, metrics)).toEqual([]);
  });
});

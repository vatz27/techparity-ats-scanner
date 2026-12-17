import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { CheckIn } from "./CheckIn";
import {
  MAX_CHECKIN_CARDS,
  buildCheckinBullet,
  bulletMarker,
  checkinCards,
  checkinDelta,
  checkinSubmission,
  draftProblem,
  namesTerm,
  verbsFor,
  withVerb,
  type CheckinCard,
  type CheckinDraft,
} from "@/lib/checkin";
import type { BulletResult, Metrics } from "@/lib/types";

const row = (id: string, overrides: Partial<BulletResult> = {}): BulletResult => ({
  id,
  text: `Experience with ${id}`,
  score: 0,
  terms: [{ name: id, status: "missing" }],
  ai_status: "missing",
  importance: "must",
  keywords: [id],
  mergeable: true,
  literal: null,
  ...overrides,
});

const metrics = (bullets: BulletResult[], extra: Partial<Metrics> = {}) =>
  ({ bullets, views: { ats: 40, recruiter: 62, must_met: 1, must_total: 2 }, ...extra }) as unknown as Metrics;

const lines = ["Asha Rao", "Experience", "Acme Corp, 2019 - 2024", "Ran Linux servers", "Beta Ltd, 2016 - 2019", "Wrote reports"];
const roles = [
  { line: 2, title: "Acme Corp", end_line: 3 },
  { line: 4, title: "Beta Ltd", end_line: 5 },
];
const card = (id: string): CheckinCard => ({ id, label: id, term: id, text: `Experience with ${id}`, importance: "must", unsupported: false });
const yes = (what: string, extra: Partial<CheckinDraft> = {}): CheckinDraft => ({ answer: "yes", role: 1, what, result: "", ...extra });

describe("checkinCards", () => {
  it("asks about missing or partial named terms and skills listed but not shown, must-haves first", () => {
    const m = metrics(
      [
        row("Kafka", { importance: "nice" }),
        row("Kubernetes"),
        row("Terraform", { ai_status: "partial", score: 40 }),
        row("Python", { ai_status: "met", score: 100, literal: "Python" }),
        row("Docker", { ai_status: "met", score: 100, literal: "Docker" }),
        row("5 years", { mergeable: false }),
      ],
      { credibility: { flags: [{ kind: "unsupported_claim", requirement_id: "Docker", term: "Docker", line: 9, message: "", fix: "" }], unsupported_count: 1 } },
    );
    const cards = checkinCards(m, []);
    expect(cards.map((c) => c.id)).toEqual(["Kubernetes", "Terraform", "Docker", "Kafka"]);
    expect(cards.find((c) => c.id === "Docker")).toMatchObject({ unsupported: true, term: "Docker" });
  });

  it("never asks again about a 'No', puts the requested card first and stops at the session limit", () => {
    const m = metrics(Array.from({ length: 14 }, (_, i) => row(`T${i}`)));
    const cards = checkinCards(m, [{ requirement_id: "T0", label: "T0", answer: "no" }], "T13");
    expect(cards).toHaveLength(MAX_CHECKIN_CARDS);
    expect(cards[0]!.id).toBe("T13");
    expect(cards.map((c) => c.id)).not.toContain("T0");
  });
});

describe("buildCheckinBullet", () => {
  it("always names the job's term, once", () => {
    expect(buildCheckinBullet("Kubernetes", "deployed 40 services")).toBe("• Deployed 40 services using Kubernetes");
    expect(buildCheckinBullet("Kubernetes", "Deployed 40 services on kubernetes.")).toBe("• Deployed 40 services on Kubernetes");
  });

  it("appends the result when given", () => {
    expect(buildCheckinBullet("Kubernetes", "Deployed 40 services on Kubernetes", "Cutting release time 30%.")).toBe(
      "• Deployed 40 services on Kubernetes, cutting release time 30%",
    );
    expect(buildCheckinBullet("Kafka", "Built the event pipeline", "SLA 99.9%")).toBe("• Built the event pipeline using Kafka, SLA 99.9%");
  });

  it("reads grammatically for every answer and keeps the term's casing", () => {
    expect(buildCheckinBullet("xUnit", "Used it to test the billing APIs", "", "some")).toBe("• Hands-on with xUnit: used it to test the billing APIs");
    expect(buildCheckinBullet("xUnit", "writing tests for billing", "", "some")).toBe("• Hands-on with xUnit: writing tests for billing");
    expect(buildCheckinBullet("xUnit", "xunit tests for the billing APIs", "Cut regressions 40%")).toBe(
      "• xUnit tests for the billing APIs, cut regressions 40%",
    );
    expect(buildCheckinBullet("xUnit", "Wrote tests", "xUnit suites now gate releases")).toBe("• Wrote tests using xUnit, xUnit suites now gate releases");
    expect(buildCheckinBullet("Kafka", "Built the event pipeline", "Kafka lag under 1s")).toBe("• Built the event pipeline using Kafka, Kafka lag under 1s");
  });

  it("uses the resume's own bullet marker", () => {
    expect(bulletMarker(["Asha Rao", "- Ran Linux servers", "- Wrote reports", "• one odd line"])).toBe("-");
    expect(bulletMarker(["Asha Rao", "Ran Linux servers", "- 2019 - 2024"])).toBe("-");
    expect(bulletMarker(["Asha Rao", "Ran Linux servers"])).toBe("•");
    expect(buildCheckinBullet("Kafka", "Built the event pipeline", "", "yes", "-")).toBe("- Built the event pipeline using Kafka");
    const dashed = lines.map((line, i) => (i === 3 || i === 5 ? `- ${line}` : line));
    const { edits } = checkinSubmission([card("Kafka")], { Kafka: yes("Built the event pipeline", { skills: false }) }, dashed, roles);
    expect(edits.map((e) => e.text)).toEqual(["- Built the event pipeline using Kafka"]);
  });

  it("offers testing verbs for testing skills", () => {
    for (const term of ["xUnit", "Unit testing", "pytest", "Playwright"]) expect(verbsFor("tool", term)).toContain("Tested");
    expect(verbsFor("tool", "Kubernetes")).toContain("Deployed");
    expect(verbsFor("soft_skill", "Unit testing")).toContain("Led");
    expect(withVerb("Tested the payment flows", "Wrote")).toBe("Wrote the payment flows");
  });

  it("never writes a keyword block", () => {
    expect(buildCheckinBullet("Kafka", "Built the event pipeline", "2M events a day")).not.toContain("ATS-ALIGNED SKILLS");
  });

  it("matches the term as a word", () => {
    expect(namesTerm("Wrote JavaScript", "Java")).toBe(false);
    expect(namesTerm("Wrote C++ services", "C++")).toBe(true);
  });
});

describe("checkinSubmission", () => {
  const cards = [card("Kubernetes"), card("Kafka"), card("Terraform")];

  it("'No' saves an answer and never an edit; an unanswered card sends nothing", () => {
    const { answers, edits } = checkinSubmission(cards, { Kafka: { answer: "no", role: 0, what: "", result: "" } }, lines, roles);
    expect(answers).toEqual([{ requirement_id: "Kafka", label: "Kafka", answer: "no" }]);
    expect(edits).toEqual([]);
  });

  it("sends an insert after the chosen role's last line only for Yes or Some", () => {
    const drafts = {
      Kubernetes: yes("Deployed 40 services on Kubernetes"),
      Kafka: { answer: "no" as const, role: 0, what: "Never used it at all, sorry", result: "" },
      Terraform: yes("Wrote modules for 12 teams", { answer: "some", role: 0, bullet: "• Wrote a few Terraform modules" }),
    };
    const { answers, edits } = checkinSubmission(cards, drafts, lines, roles);
    expect(answers.map((a) => a.answer)).toEqual(["yes", "no", "some"]);
    expect(edits).toEqual([
      { type: "insert_after_line", line: 5, old: "Wrote reports", text: "• Deployed 40 services on Kubernetes", requirement_id: "Kubernetes" },
      { type: "insert_after_line", line: 3, old: "Ran Linux servers", text: "• Wrote a few Terraform modules", requirement_id: "Terraform" },
      // No skills line in this resume, so the answered terms go in a new SKILLS section at the end.
      { type: "insert_after_line", line: 5, old: "Wrote reports", text: "SKILLS", requirement_id: "Kubernetes" },
      { type: "insert_after_line", line: 5, old: "Wrote reports", text: "Kubernetes, Terraform", requirement_id: "Kubernetes" },
    ]);
  });

  it("appends only the answered terms the skills line doesn't already name", () => {
    const withSkills = [...lines, "Skills: Linux, Kafka"];
    const drafts = { Kubernetes: yes("Deployed 40 services on Kubernetes"), Kafka: yes("Built the event pipeline"), Terraform: yes("Wrote modules for 12 teams", { skills: false }) };
    const { edits } = checkinSubmission(cards, drafts, withSkills, roles, [6]);
    expect(edits.filter((e) => e.type === "replace_line")).toEqual([
      { type: "replace_line", line: 6, old: "Skills: Linux, Kafka", text: "Skills: Linux, Kafka, Kubernetes", requirement_id: "Kubernetes" },
    ]);
  });

  it("a Yes needs at least 15 characters of what the user did", () => {
    expect(draftProblem(card("Kafka"), yes("Used it"), roles)).toMatch(/at least 15/);
    expect(checkinSubmission([card("Kafka")], { Kafka: yes("Used it") }, lines, roles).edits).toEqual([]);
    expect(draftProblem(card("Kafka"), yes("Built the event pipeline"), roles)).toBeNull();
  });
});

describe("CheckIn", () => {
  it("starts with no answer chosen and nothing to apply", () => {
    const html = renderToStaticMarkup(
      <CheckIn cards={[card("Kubernetes"), card("Kafka")]} roles={roles} lines={lines} onApply={() => {}} onClose={() => {}} busy={false} />,
    );
    expect(html).toContain("Check in on 2 gaps");
    expect(html).toContain("Have you done this?");
    expect(html.match(/aria-pressed="false"/g)).toHaveLength(3);
    expect(html).not.toContain('aria-pressed="true"');
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*>Save answers<\/button>/);
  });
});

describe("checkinDelta", () => {
  it("reports both views and how many added skills Truth Guard still flags", () => {
    const before = metrics([], { overall: 55 });
    const after = metrics([], {
      overall: 68,
      views: { ats: 70, recruiter: 78, must_met: 2, must_total: 2 },
      credibility: { flags: [{ kind: "unsupported_claim", requirement_id: "R9", term: "Go", line: 1, message: "", fix: "" }], unsupported_count: 1 },
    });
    expect(checkinDelta(before, after, ["R1"])).toBe("Overall 55 → 68 · Recruiter 62 → 78 · ATS 40 → 70 · 0 unsupported skills added");
    expect(checkinDelta(before, after, ["R9"])).toContain("1 unsupported skill added");
  });
});

import { renderToStaticMarkup } from "react-dom/server";
import { StaticRouter } from "react-router-dom/server";
import { describe, expect, it } from "vitest";

import { LiftPlan, liftView } from "./LiftPlan";
import type { LiftPlan as Plan, LiftStep, Metrics } from "@/lib/types";

const step = (id: string, gain: number, overall_after: number, extra: Partial<LiftStep> = {}): LiftStep => ({
  id,
  label: id,
  category: "DevOps & IaC",
  importance: "must",
  status: "missing",
  action: "checkin",
  action_label: "Answer Yes/Some in Skill Check-in",
  detail: `If you have used ${id}, answer Yes or Some in Skill Check-in.`,
  gain,
  overall_after,
  ...extra,
});

const plan = (extra: Partial<Plan> = {}): Plan => ({
  start: 66,
  target: 85,
  ceiling: 100,
  projected: 86,
  reached: true,
  limit: null,
  note: null,
  steps: [
    step("Kubernetes", 9, 75, { status: "equivalent", action: "exact_word", action_label: "Use the job's exact word" }),
    step("Helm", 6, 81),
    step("Go", 5, 86, { importance: "nice" }),
  ],
  strengths: [
    { id: "R1", label: "Terraform", category: "DevOps & IaC", importance: "must", proof: "Wrote Terraform modules for 12 teams", proof_line: 6 },
  ],
  ...extra,
});

const metrics = (overall: number, lift?: Plan) => ({ overall, lift }) as Metrics;
const render = (m: Metrics, props: Partial<Parameters<typeof LiftPlan>[0]> = {}) => renderToStaticMarkup(<LiftPlan m={m} {...props} />);

describe("liftView", () => {
  it("anchors on the overall shown at the top and adds each step's cumulative gain", () => {
    // The top score is 68 (Resume health's parts included), the plan started from 66.
    const view = liftView(metrics(68, plan()))!;
    expect(view.steps.map((s) => s.projected)).toEqual([77, 83, 88]);
    expect(view).toMatchObject({ now: 68, projected: 88, reached: true, already: false });
  });

  it("stops at the target and never passes the ceiling", () => {
    expect(liftView(metrics(72, plan()))!.steps).toHaveLength(2);
    const capped = liftView(metrics(30, plan({ target: 35, ceiling: 35 })))!;
    expect(capped.projected).toBe(35);
  });

  it("leaves out what the user said No to", () => {
    const view = liftView(metrics(66, plan()), new Set(["Kubernetes"]))!;
    expect(view.steps.map((s) => s.id)).toEqual(["Helm", "Go"]);
    expect(view).toMatchObject({ projected: 77, reached: false, skipped: 1 });
  });

  it("is null without a plan", () => {
    expect(liftView(metrics(60))).toBeNull();
  });
});

describe("LiftPlan", () => {
  it("renders nothing for versions saved before it", () => {
    expect(render(metrics(60))).toBe("");
  });

  it("leads with strengths, then the ordered plan with each step's projection", () => {
    const html = render(metrics(66, plan()));
    expect(html).toContain("Path to 85%");
    expect(html).toContain("You&#x27;re at 66%. These 3 fixes take you to ~86%.");
    expect(html.indexOf("What&#x27;s already working")).toBeLessThan(html.indexOf("The plan, biggest lift first"));
    expect(html).toContain("“Wrote Terraform modules for 12 teams”");
    expect(html).toContain("Use the job&#x27;s exact word");
    expect(html).toContain("→ ~75%");
    expect(html).toContain("Nice to have");
    expect(html).toContain('aria-label="Now 66%"');
    expect(html).toContain('aria-label="After these fixes (estimate) 86%"');
  });

  it("offers Check-in only for steps Check-in can ask about", () => {
    const html = render(metrics(66, plan()), { checkinIds: new Set(["Helm"]), onCheckIn: () => {} });
    expect(html.match(/Check in on /g)).toHaveLength(1);
    expect(html).toContain("Check in on Helm");
    expect(render(metrics(66, plan()), { checkinIds: new Set(["Helm"]) })).not.toContain("Check in on");
  });

  it("explains a domain cap instead of promising 85", () => {
    const note = "This job is in a different field from your resume, so the match tops out at 35%.";
    const html = render(metrics(30, plan({ target: 35, ceiling: 35, limit: "domain", note, steps: [step("Helm", 3, 33)] })));
    expect(html).toContain("Path to 35%");
    expect(html).toContain(note);
    expect(html).not.toContain("85%");
  });

  it("says the steps are cumulative, so a step's gain can differ from Check-in's standalone estimate", () => {
    // QA: the plan showed xUnit "+7" while its Check-in card said "+5 overall".
    expect(render(metrics(66, plan()))).toContain("Steps build on each other");
  });

  it("says so when the resume is already past the target", () => {
    const html = render(metrics(90, plan()));
    expect(html).toContain("already at the 85% target");
    expect(html).not.toContain("The plan, biggest lift first");
    expect(html).toContain("Terraform");
  });
});

describe("Add evidence steps", () => {
  const evidence = plan({ steps: [step("Kafka", 9, 75, { action: "add_evidence", action_label: "Add evidence under a role" })] });

  it("open the builder's Experience step when the audit has a saved resume", () => {
    const html = renderToStaticMarkup(
      <StaticRouter location="/audits/1">
        <LiftPlan m={metrics(66, evidence)} resumeId={4} onShowEvidence={() => undefined} />
      </StaticRouter>,
    );
    expect(html).toContain('href="/resumes/4/edit?step=2"');
    expect(html).toContain("Add it under a role in the resume builder");
    expect(html).not.toContain("Show in the Evidence map");
  });

  it("show the requirement in the Evidence map otherwise", () => {
    const html = render(metrics(66, evidence), { onShowEvidence: () => undefined });
    expect(html).toContain("Show in the Evidence map");
    expect(html).not.toContain("/resumes/");
  });

  it("keep the Check in button when Check-in can ask about it", () => {
    const html = render(metrics(66, evidence), { resumeId: 4, checkinIds: new Set(["Kafka"]), onCheckIn: () => undefined });
    expect(html).toContain("Check in on Kafka");
    expect(html).not.toContain("resume builder");
  });
});

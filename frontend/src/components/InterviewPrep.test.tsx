import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { InterviewPrep } from "./InterviewPrep";
import { groupByCategory, interviewTxt } from "@/lib/interview";
import type { InterviewQuestion, Metrics } from "@/lib/types";

const question = (id: string, type: InterviewQuestion["type"], extra: Partial<InterviewQuestion> = {}): InterviewQuestion => ({
  id,
  label: id,
  category: "DevOps & IaC",
  importance: "must",
  status: type === "experience" ? "met" : type === "probe" ? "equivalent" : "missing",
  type,
  question: `Question about ${id}?`,
  talking_points: [],
  star: [],
  answer: null,
  ...extra,
});

const questions = [
  question("Terraform", "experience", {
    talking_points: ["Wrote Terraform modules for 12 teams"],
    star: [
      { step: "Situation", prompt: "Where you were." },
      { step: "Result", prompt: "What changed, with the number." },
    ],
  }),
  question("Angular", "probe", { category: "Frontend", answer: "Be direct that your hands-on work is with React." }),
  question("Kubernetes", "gap", { answer: "Say plainly that you haven't used Kubernetes yet." }),
];

const metrics = (interview?: Metrics["interview"]) => ({ interview }) as Metrics;
const render = (m: Metrics) => renderToStaticMarkup(<InterviewPrep m={m} />);

describe("InterviewPrep", () => {
  it("renders nothing for versions saved before it", () => {
    expect(render(metrics())).toBe("");
  });

  it("groups by category and shows resume quotes, STAR prompts and honest answers", () => {
    const html = render(metrics({ questions, total: 3 }));
    expect(html).toContain("Interview prep");
    expect(html.indexOf("DevOps &amp; IaC")).toBeLessThan(html.indexOf("Frontend"));
    expect(html).toContain("“Wrote Terraform modules for 12 teams”");
    expect(html).toContain("Situation");
    expect(html).toContain("Your strength");
    expect(html).toContain("Likely probe");
    expect(html).toContain("Gap to address");
    expect(html).toContain("haven&#x27;t used Kubernetes");
    expect(html).toContain("Talking points come only from your resume");
  });

  it("says how many were left out", () => {
    expect(render(metrics({ questions, total: 12 }))).toContain("The 3 most important of 12 questions");
  });

  it("says so when there is nothing to prepare", () => {
    expect(render(metrics({ questions: [], total: 0 }))).toContain("No requirements to prepare for");
  });
});

describe("interview export", () => {
  it("keeps the most important category first", () => {
    expect(groupByCategory(questions).map((g) => g.category)).toEqual(["DevOps & IaC", "Frontend"]);
  });

  it("adds a TXT section only when there is prep", () => {
    const txt = interviewTxt(metrics({ questions, total: 3 })).join("\n");
    expect(txt).toContain("INTERVIEW PREP (3 of 3 likely questions)");
    expect(txt).toContain('from your resume: "Wrote Terraform modules for 12 teams"');
    expect(txt).toContain("answer: Say plainly that you haven't used Kubernetes yet.");
    expect(interviewTxt(metrics())).toEqual([]);
  });
});

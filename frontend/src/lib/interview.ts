// Interview prep (metrics.interview): grouping for the report and the plain-text export section.

import type { InterviewQuestion, Metrics } from "./types";

export const QUESTION_TYPE: Record<InterviewQuestion["type"], string> = {
  experience: "Your strength",
  probe: "Likely probe",
  gap: "Gap to address",
};

/** Questions grouped by category, categories in the order their first (most important) question appears. */
export function groupByCategory(questions: InterviewQuestion[]): { category: string; questions: InterviewQuestion[] }[] {
  const groups = new Map<string, InterviewQuestion[]>();
  for (const q of questions) {
    const name = q.category || "Other";
    groups.set(name, [...(groups.get(name) ?? []), q]);
  }
  return [...groups].map(([category, list]) => ({ category, questions: list }));
}

/** The TXT export's INTERVIEW PREP section; empty for versions without it. */
export function interviewTxt(m: Metrics): string[] {
  const questions = m.interview?.questions ?? [];
  if (!questions.length) return [];
  return [
    `INTERVIEW PREP (${questions.length} of ${m.interview!.total} likely questions)`,
    ...groupByCategory(questions).flatMap((group) => [
      `  ${group.category}`,
      ...group.questions.flatMap((q) => [
        `    ? ${q.question} [${QUESTION_TYPE[q.type]}]`,
        ...q.talking_points.map((point) => `        from your resume: "${point}"`),
        ...q.star.map((s) => `        ${s.step}: ${s.prompt}`),
        ...(q.answer ? [`        answer: ${q.answer}`] : []),
      ]),
    ]),
    "",
  ];
}

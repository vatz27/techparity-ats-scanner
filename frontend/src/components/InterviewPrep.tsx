import { MessageSquareQuote } from "lucide-react";

import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/primitives";
import { groupByCategory, QUESTION_TYPE } from "@/lib/interview";
import type { InterviewQuestion, Metrics } from "@/lib/types";

const TYPE_TONE = { experience: "good", probe: "fair", gap: "poor" } as const;

function Question({ q }: { q: InterviewQuestion }) {
  return (
    <li className="space-y-2 rounded-md border border-slate-800 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={TYPE_TONE[q.type]}>{QUESTION_TYPE[q.type]}</Badge>
        {q.importance === "must" && <Badge tone="indigo">Must-have</Badge>}
        <span className="text-xs text-slate-500">{q.label}</span>
      </div>
      <p className="text-sm font-semibold text-white">“{q.question}”</p>
      {q.talking_points.length > 0 && (
        <div className="space-y-1">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">From your resume</p>
          <ul className="space-y-1">
            {q.talking_points.map((point) => (
              <li key={point} className="border-l-2 border-emerald-700 pl-2 text-sm text-slate-300">
                “{point}”
              </li>
            ))}
          </ul>
        </div>
      )}
      {q.star.length > 0 && (
        <dl className="grid gap-x-3 gap-y-1 text-sm sm:grid-cols-[auto_1fr]">
          {q.star.map((s) => (
            <div key={s.step} className="contents">
              <dt className="font-semibold text-indigo-300">{s.step}</dt>
              <dd className="text-slate-300">{s.prompt}</dd>
            </div>
          ))}
        </dl>
      )}
      {q.answer && (
        <p className="rounded-md bg-slate-900/80 p-2 text-sm text-slate-300">
          <span className="font-semibold text-slate-200">How to answer: </span>
          {q.answer}
        </p>
      )}
    </li>
  );
}

/**
 * Interview prep: the questions this job is likely to raise, grouped by category. Talking points are only the resume's
 * own lines; a missing must-have gets an honest answer pattern and is never claimed. Hidden for versions without it.
 */
export function InterviewPrep({ m }: { m: Metrics }) {
  const prep = m.interview;
  if (!prep) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <MessageSquareQuote className="size-4 text-indigo-300" aria-hidden />
          Interview prep
        </CardTitle>
        <CardDescription>
          {prep.questions.length
            ? `The ${prep.questions.length === prep.total ? "" : `${prep.questions.length} most important of ${prep.total} `}questions this job is likely to raise. Talking points come only from your resume.`
            : "No requirements to prepare for in this job description."}
        </CardDescription>
      </CardHeader>
      {prep.questions.length > 0 && (
        <CardContent className="space-y-5">
          {groupByCategory(prep.questions).map((group) => (
            <section key={group.category} aria-label={group.category} className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">{group.category}</h3>
              <ol className="space-y-2">
                {group.questions.map((q) => (
                  <Question key={q.id} q={q} />
                ))}
              </ol>
            </section>
          ))}
        </CardContent>
      )}
    </Card>
  );
}

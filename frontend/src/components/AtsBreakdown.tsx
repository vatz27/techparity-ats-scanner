import { ScanSearch } from "lucide-react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle, Progress } from "@/components/ui/primitives";
import type { AtsBreakdown as Breakdown } from "@/lib/types";
import { cn, scoreTone, toneHex, toneText } from "@/lib/utils";

/** What the Keyword ATS view is made of: each parameter an ATS checks, its weight, score and why. */
export function AtsBreakdown({ ats }: { ats?: Breakdown }) {
  if (!ats?.parts.length) return null;
  const total = ats.parts.reduce((n, p) => n + p.weight, 0) || 1;
  // The part costing the most points: weight times what it is missing.
  const worst = [...ats.parts].sort((a, b) => b.weight * (100 - b.score) - a.weight * (100 - a.score))[0];
  return (
    <Card>
      <CardHeader className="flex-row flex-wrap items-end justify-between gap-3">
        <div className="space-y-1">
          <CardTitle className="flex items-center gap-2">
            <ScanSearch className="size-4 text-indigo-300" aria-hidden />
            ATS score breakdown
          </CardTitle>
          <CardDescription>
            What an applicant tracking system checks, weighted. Your Keyword ATS view is{" "}
            <span className={cn("font-semibold", toneText[scoreTone(ats.score)])}>{ats.score}%</span>.
          </CardDescription>
        </div>
        {worst && worst.score < 100 && (
          <p className="rounded-md border border-amber-800/70 bg-amber-950/30 px-3 py-1.5 text-xs text-amber-100">
            Most to gain: <span className="font-semibold">{worst.label}</span>
          </p>
        )}
      </CardHeader>
      <CardContent>
        <ul className="grid gap-x-8 gap-y-4 md:grid-cols-2">
          {ats.parts.map((part) => {
            const tone = scoreTone(part.score);
            return (
              <li key={part.id} className="space-y-1.5">
                <div className="flex items-baseline justify-between gap-3 text-sm">
                  <span className="font-medium text-slate-100">
                    {part.label}
                    <span className="ml-2 text-xs font-normal text-slate-500">{Math.round((100 * part.weight) / total)}% of score</span>
                  </span>
                  <span className={cn("font-semibold tabular-nums", toneText[tone])}>{part.score}%</span>
                </div>
                <Progress value={part.score} color={toneHex[tone]} label={`${part.label} ${part.score}%`} />
                <p className="text-xs text-slate-400">{part.detail}</p>
              </li>
            );
          })}
        </ul>
      </CardContent>
    </Card>
  );
}

import { EyeOff } from "lucide-react";

import { ScoreGauge } from "@/components/charts";
import { Badge, Card } from "@/components/ui/primitives";
import { viewsOf } from "@/lib/evidence";
import type { Metrics } from "@/lib/types";
import { cn, scoreTone } from "@/lib/utils";

/** The report header: what a keyword ATS sees next to what a recruiter would credit. */
export function TwoLens({ m, riskOnly, onRiskOnlyChange }: { m: Metrics; riskOnly: boolean; onRiskOnlyChange: (on: boolean) => void }) {
  const views = viewsOf(m);
  const risk = m.wording_risk; // missing on versions scanned before the evidence map
  const mustPct = views.must_total ? Math.round((100 * views.must_met) / views.must_total) : 100;
  return (
    <Card className="space-y-5 p-5">
      <div className="grid gap-6 sm:grid-cols-2">
        <div className="space-y-2 text-center">
          <ScoreGauge value={views.ats} label="Keyword ATS view" />
          <p className="text-xs text-slate-400">What a plain keyword filter finds: the job's exact words in your resume</p>
        </div>
        <div className="space-y-2 text-center">
          <ScoreGauge value={views.recruiter} label="Recruiter view" />
          <p className="text-xs text-slate-400">Credit a recruiter would give, equivalents included</p>
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-center gap-2">
        <Badge tone={scoreTone(mustPct)}>
          Must-haves {views.must_met}/{views.must_total}
        </Badge>
        <Badge tone={scoreTone(m.seniority)}>Experience fit {m.seniority}%</Badge>
        <Badge tone="neutral">Overall match {m.overall}%</Badge>
        {risk && risk.length > 0 && (
          <button
            type="button"
            aria-pressed={riskOnly}
            onClick={() => onRiskOnlyChange(!riskOnly)}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-semibold transition-colors " +
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              riskOnly ? "border-amber-500 bg-amber-900/60 text-amber-100" : "border-amber-800 bg-amber-950/60 text-amber-300 hover:bg-amber-900/50",
            )}
          >
            <EyeOff className="size-3.5" aria-hidden />
            Wording risk: {risk.length} {risk.length === 1 ? "requirement" : "requirements"} you meet but the ATS can't see
          </button>
        )}
        {risk?.length === 0 && <Badge tone="good">No wording risk</Badge>}
      </div>
    </Card>
  );
}

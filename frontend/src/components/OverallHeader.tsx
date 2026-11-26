import { Card } from "@/components/ui/primitives";
import { viewsOf } from "@/lib/evidence";
import { signed } from "@/lib/progress";
import type { AuditVersion } from "@/lib/types";
import { cn, scoreTone, toneText } from "@/lib/utils";

/** The report's headline: the overall match, both lenses on one line, and the change since the first version. */
export function OverallHeader({ version, first }: { version: AuditVersion; first?: AuditVersion }) {
  const m = version.metrics;
  const views = viewsOf(m);
  const change = first && first.id !== version.id ? m.overall - first.metrics.overall : null;
  return (
    <Card className="flex flex-wrap items-end justify-between gap-4 p-5">
      <div>
        <p className="text-sm text-slate-400">Overall match</p>
        <p className={cn("text-5xl font-bold tabular-nums", toneText[scoreTone(m.overall)])}>{m.overall}%</p>
        <p className="mt-1 text-sm text-slate-300">
          ATS view {views.ats}% · Recruiter view {views.recruiter}%
        </p>
      </div>
      {change !== null && first && (
        <p className={cn("text-lg font-semibold", change > 0 ? "text-emerald-400" : change < 0 ? "text-rose-400" : "text-slate-400")}>
          {signed(change)} since {first.label}
        </p>
      )}
    </Card>
  );
}

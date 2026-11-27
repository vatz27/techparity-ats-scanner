import { CircleCheck, CircleDashed, CircleX, Flame } from "lucide-react";

import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, Progress } from "@/components/ui/primitives";
import { scorecardColumns, type Alignment, type GapTerm } from "@/lib/progress";
import type { CategoryScore, Metrics } from "@/lib/types";
import { cn, scoreTone, toneHex, toneText } from "@/lib/utils";

function AlignedChip({ a }: { a: Alignment }) {
  return (
    <li className="inline-flex max-w-full items-center gap-1 rounded-md border border-emerald-900 bg-emerald-950/50 px-2 py-0.5 text-xs text-emerald-200">
      <CircleCheck className="size-3 shrink-0 text-emerald-400" aria-hidden />
      <span className="truncate" title={a.label}>
        {a.label}
      </span>
      {a.via && <span className="shrink-0 text-emerald-400/70">via {a.via}</span>}
    </li>
  );
}

function GapChip({ g }: { g: GapTerm }) {
  const partial = g.kind === "partial";
  const Icon = partial ? CircleDashed : CircleX;
  return (
    <li
      className={cn(
        "inline-flex max-w-full items-center gap-1 rounded-md border px-2 py-0.5 text-xs",
        partial ? "border-amber-900 bg-amber-950/40 text-amber-200" : "border-rose-900 bg-rose-950/50 font-semibold text-rose-200",
      )}
    >
      <Icon className={cn("size-3 shrink-0", partial ? "text-amber-400" : "text-rose-400")} aria-hidden />
      <span className="truncate" title={g.label}>
        {g.label}
      </span>
      {g.must && (
        <span className="shrink-0 rounded bg-rose-900/70 px-1 text-[10px] font-bold uppercase tracking-wide text-rose-100">Must</span>
      )}
      {partial && <span className="shrink-0 text-amber-400/80">partial</span>}
    </li>
  );
}

function Row({ c, m }: { c: CategoryScore; m: Metrics }) {
  const { aligned, gaps } = scorecardColumns(c, m.bullets);
  const tone = scoreTone(c.score);
  return (
    <tr className={cn("border-t border-slate-800 align-top", c.biggest_gap && "bg-rose-950/20")}>
      <td className="py-4 pl-5 pr-3">
        <p className="font-semibold text-white">{c.name}</p>
        <p className="mt-0.5 text-xs text-slate-400">{c.weight_pct}% of the job</p>
        {c.biggest_gap && (
          <Badge tone="poor" className="mt-1.5">
            <Flame className="size-3" aria-hidden />
            Biggest hidden gap
          </Badge>
        )}
      </td>
      <td className="w-36 py-4 pr-5">
        <p className={cn("text-xl font-bold tabular-nums", toneText[tone])}>{c.score}%</p>
        <div className="mt-1.5">
          <Progress value={c.score} color={toneHex[tone]} label={`${c.name} match ${c.score}%`} />
        </div>
      </td>
      <td className="py-4 pr-5">
        {aligned.length ? (
          <ul className="flex flex-wrap gap-1.5" aria-label={`${c.name}: key alignments`}>
            {aligned.map((a) => (
              <AlignedChip key={a.label} a={a} />
            ))}
          </ul>
        ) : (
          <span className="text-sm text-slate-500">—</span>
        )}
      </td>
      <td className="py-4 pr-5">
        {gaps.length ? (
          <ul className="flex flex-wrap gap-1.5" aria-label={`${c.name}: gaps`}>
            {gaps.map((g) => (
              <GapChip key={`${g.kind}-${g.label}`} g={g} />
            ))}
          </ul>
        ) : (
          <span className="text-sm text-emerald-400">No gaps</span>
        )}
      </td>
    </tr>
  );
}

/** Score breakdown by category, heaviest first. Renders nothing for versions saved before categories. */
export function CategoryScorecard({ m }: { m: Metrics }) {
  if (!m.categories?.length) return null;
  const counts = { good: 0, fair: 0, poor: 0 };
  for (const c of m.categories) counts[scoreTone(c.score)] += 1;
  const mustGaps = m.categories.reduce((n, c) => n + c.must_missing.length, 0);
  return (
    <Card>
      <CardHeader className="flex-row flex-wrap items-end justify-between gap-3">
        <div className="space-y-1">
          <CardTitle>Score breakdown by category</CardTitle>
          <CardDescription>How much of each part of the job your resume covers, heaviest categories first.</CardDescription>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge tone="good">{counts.good} strong</Badge>
          <Badge tone="fair">{counts.fair} partial</Badge>
          <Badge tone="poor">{counts.poor} weak</Badge>
          {mustGaps > 0 && <Badge tone="poor">
              {mustGaps} must-have {mustGaps === 1 ? "gap" : "gaps"}
            </Badge>}
        </div>
      </CardHeader>
      <CardContent className="px-0 pb-2">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-sm">
            <thead>
              <tr className="text-left text-xs uppercase tracking-wide text-slate-400">
                <th scope="col" className="w-52 py-2 pl-5 pr-3 font-semibold">
                  Category
                </th>
                <th scope="col" className="py-2 pr-5 font-semibold">
                  Est. match
                </th>
                <th scope="col" className="py-2 pr-5 font-semibold">
                  Key alignments
                </th>
                <th scope="col" className="py-2 pr-5 font-semibold">
                  Gaps / low-match terms
                </th>
              </tr>
            </thead>
            <tbody>
              {m.categories.map((c) => (
                <Row key={c.name} c={c} m={m} />
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

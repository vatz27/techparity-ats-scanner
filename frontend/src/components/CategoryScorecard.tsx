import { CircleCheck, CircleDashed, CircleX, Flame, LayoutGrid } from "lucide-react";
import type { ReactNode } from "react";

import { SectionHeader } from "@/components/ReportCard";
import { Badge, Card, Progress } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { scorecardColumns, type Alignment, type GapTerm } from "@/lib/progress";
import { pastelAt, pastelChip, toneFill, toneInk } from "@/lib/reportTone";
import type { CategoryScore, Metrics } from "@/lib/types";
import { cn, scoreTone } from "@/lib/utils";

const chip = "inline-flex max-w-full items-center gap-1 rounded-md px-2 py-0.5 text-xs";

function AlignedChip({ a }: { a: Alignment }) {
  return (
    <li className={cn(chip, "bg-subtle text-body")}>
      <CircleCheck className="size-3 shrink-0 text-success-fg" aria-hidden />
      <span className="truncate" title={a.label}>
        {a.label}
      </span>
      {a.via && <span className="shrink-0 text-muted">via {a.via}</span>}
    </li>
  );
}

function GapChip({ g }: { g: GapTerm }) {
  const partial = g.kind === "partial";
  const Icon = partial ? CircleDashed : CircleX;
  return (
    <li className={cn(chip, partial ? "bg-warning-soft text-warning-fg" : "bg-danger-soft font-semibold text-danger-fg")}>
      <Icon className="size-3 shrink-0" aria-hidden />
      <span className="truncate" title={g.label}>
        {g.label}
      </span>
      {g.must && <span className="shrink-0 rounded bg-surface px-1 text-[10px] font-bold uppercase tracking-wide text-danger-fg">Must</span>}
      {partial && <span className="shrink-0 opacity-80">partial</span>}
    </li>
  );
}

function Row({ c, m, index }: { c: CategoryScore; m: Metrics; index: number }) {
  const { aligned, gaps } = scorecardColumns(c, m.bullets);
  const tone = scoreTone(c.score);
  return (
    <TR className={cn("align-top", c.biggest_gap && "bg-danger-soft/50 hover:bg-danger-soft/70")}>
      <TD className="align-top">
        <span className={cn("inline-flex rounded-md px-2 py-0.5 text-sm font-semibold", pastelChip[pastelAt(index)])}>{c.name}</span>
        <p className="mt-1 text-xs text-muted">{c.weight_pct}% of the job</p>
        {c.biggest_gap && (
          <Badge tone="poor" className="mt-1.5">
            <Flame className="size-3" aria-hidden />
            Biggest hidden gap
          </Badge>
        )}
      </TD>
      <TD className="align-top">
        <p className={cn("text-lg font-bold", toneInk[tone])}>{c.score}%</p>
        <div className="mt-1.5">
          <Progress value={c.score} color={toneFill[tone]} label={`${c.name} match ${c.score}%`} />
        </div>
      </TD>
      <TD className="align-top">
        {aligned.length ? (
          <ul className="flex flex-wrap gap-1.5" aria-label={`${c.name}: key alignments`}>
            {aligned.map((a) => (
              <AlignedChip key={a.label} a={a} />
            ))}
          </ul>
        ) : (
          <span className="text-sm text-muted">—</span>
        )}
      </TD>
      <TD className="align-top">
        {gaps.length ? (
          <ul className="flex flex-wrap gap-1.5" aria-label={`${c.name}: gaps`}>
            {gaps.map((g) => (
              <GapChip key={`${g.kind}-${g.label}`} g={g} />
            ))}
          </ul>
        ) : (
          <span className="text-sm font-medium text-success-fg">No gaps</span>
        )}
      </TD>
    </TR>
  );
}

/** Score breakdown by category, heaviest first. Renders nothing for versions saved before categories.
 * `actions` sit in the header (the report's By category / By skill switch). */
export function CategoryScorecard({ m, actions }: { m: Metrics; actions?: ReactNode }) {
  if (!m.categories?.length) return null;
  const counts = { good: 0, fair: 0, poor: 0 };
  for (const c of m.categories) counts[scoreTone(c.score)] += 1;
  const mustGaps = m.categories.reduce((n, c) => n + c.must_missing.length, 0);
  return (
    <Card className="overflow-hidden">
      <SectionHeader
        icon={<LayoutGrid />}
        tone="mint"
        title="Score breakdown by category"
        description="How much of each part of the job your resume covers, heaviest categories first."
        actions={actions}
      />
      <div className="flex flex-wrap gap-2 px-5 pb-4">
        <Badge tone="good">{counts.good} strong</Badge>
        <Badge tone="fair">{counts.fair} partial</Badge>
        <Badge tone="poor">{counts.poor} weak</Badge>
        {mustGaps > 0 && (
          <Badge tone="poor">
            {mustGaps} must-have {mustGaps === 1 ? "gap" : "gaps"}
          </Badge>
        )}
      </div>
      <div className="border-t border-line">
        <Table className="min-w-[680px] table-fixed">
          <THead>
            <tr>
              <TH className="w-44">Category</TH>
              <TH className="w-28">Est. match</TH>
              <TH>Key alignments</TH>
              <TH className="w-[32%] whitespace-normal">Gaps / low-match terms</TH>
            </tr>
          </THead>
          <TBody>
            {m.categories.map((c, i) => (
              <Row key={c.name} c={c} m={m} index={i} />
            ))}
          </TBody>
        </Table>
      </div>
    </Card>
  );
}

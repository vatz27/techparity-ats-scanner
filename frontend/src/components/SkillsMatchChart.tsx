import { ChartPie, CircleCheck, CircleDashed, CircleX } from "lucide-react";
import { useState, type ReactNode } from "react";

import { SectionHeader } from "@/components/ReportCard";
import { Card, CardContent } from "@/components/ui/primitives";
import { pct, skillsMatch, type SkillGroup, type SkillStatus } from "@/lib/skills";
import type { Metrics } from "@/lib/types";
import { cn } from "@/lib/utils";

// Status fills from the solid status tokens (the same in both themes, 3:1 or more on the card surface). Text never
// relies on them alone: every segment also has an icon and a label in the legend and tooltip.
const STATUS: Record<SkillStatus, { label: string; fill: string; stroke: string; icon: typeof CircleCheck; iconClass: string }> = {
  matched: { label: "Matched", fill: "bg-success", stroke: "stroke-success", icon: CircleCheck, iconClass: "text-success-fg" },
  partial: { label: "Partial / equivalent", fill: "bg-warning", stroke: "stroke-warning", icon: CircleDashed, iconClass: "text-warning-fg" },
  missing: { label: "Missing", fill: "bg-danger", stroke: "stroke-danger", icon: CircleX, iconClass: "text-danger-fg" },
};
const ORDER: SkillStatus[] = ["matched", "partial", "missing"];
const TOOLTIP_TERMS = 8;

const RADIUS = 70;
const STROKE = 20;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;
const GAP = 3; // px of surface between segments

/**
 * The headline: matched / partial / missing as a donut, the matched share in the centre. Hovering a segment or a
 * legend row puts that status in the centre instead; the legend carries the counts, so colour is never alone.
 */
function Donut({ totals }: { totals: Record<SkillStatus, number> & { all: number; mustMissing: number } }) {
  const [active, setActive] = useState<SkillStatus | null>(null);
  const shown = ORDER.filter((s) => totals[s] > 0);
  let offset = 0;
  const segments = shown.map((s) => {
    const length = (CIRCUMFERENCE * totals[s]) / totals.all;
    const segment = { status: s, dash: Math.max(length - (shown.length > 1 ? GAP : 0), 1), offset };
    offset += length;
    return segment;
  });
  const focus = active ?? "matched";
  const size = 2 * (RADIUS + STROKE / 2) + 4;
  return (
    <div className="flex flex-col items-center gap-5">
      <div className="relative" style={{ width: size, height: size }}>
        <svg
          viewBox={`0 0 ${size} ${size}`}
          width={size}
          height={size}
          role="img"
          aria-label={ORDER.map((s) => `${STATUS[s].label} ${totals[s]}`).join(", ")}
          className="-rotate-90"
        >
          <circle cx={size / 2} cy={size / 2} r={RADIUS} fill="none" className="stroke-line" strokeWidth={STROKE} />
          {segments.map((seg) => (
            <circle
              key={seg.status}
              cx={size / 2}
              cy={size / 2}
              r={RADIUS}
              fill="none"
              strokeWidth={active === seg.status ? STROKE + 4 : STROKE}
              strokeDasharray={`${seg.dash} ${CIRCUMFERENCE}`}
              strokeDashoffset={-seg.offset}
              className={cn("cursor-pointer transition-all", STATUS[seg.status].stroke, active && active !== seg.status && "opacity-40")}
              onMouseEnter={() => setActive(seg.status)}
              onMouseLeave={() => setActive(null)}
            />
          ))}
        </svg>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className="text-4xl font-bold tabular-nums text-fg">{pct(totals[focus], totals.all)}%</span>
          <span className="text-xs text-muted">{STATUS[focus].label.toLowerCase()}</span>
          <span className="text-xs tabular-nums text-muted">
            {totals[focus]} of {totals.all}
          </span>
        </div>
      </div>
      <ul className="w-full space-y-1" aria-label="Skills by status">
        {ORDER.map((s) => {
          const Icon = STATUS[s].icon;
          return (
            <li key={s}>
              <button
                type="button"
                onMouseEnter={() => setActive(s)}
                onMouseLeave={() => setActive(null)}
                onFocus={() => setActive(s)}
                onBlur={() => setActive(null)}
                className={cn(
                  "flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-sm transition-colors hover:bg-subtle " +
                    "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
                  active === s && "bg-subtle",
                )}
              >
                <span className={cn("size-3 shrink-0 rounded-sm", STATUS[s].fill)} aria-hidden />
                <Icon className={cn("size-4 shrink-0", STATUS[s].iconClass)} aria-hidden />
                <span className="flex-1 text-left text-body">{STATUS[s].label}</span>
                <span className="font-semibold tabular-nums text-fg">{totals[s]}</span>
                <span className="w-10 text-right text-xs tabular-nums text-muted">{pct(totals[s], totals.all)}%</span>
              </button>
            </li>
          );
        })}
      </ul>
      {totals.mustMissing > 0 && (
        <p className="w-full rounded-md bg-danger-soft px-3 py-2 text-center text-xs font-semibold text-danger-fg">
          {totals.mustMissing} missing {totals.mustMissing === 1 ? "skill is a" : "skills are"} must-have
        </p>
      )}
    </div>
  );
}

/** One 100% stacked bar: a segment per status, 2px gaps, a tooltip listing that segment's terms on hover or focus. */
function StackedBar({ group, tall = false }: { group: SkillGroup; tall?: boolean }) {
  const [active, setActive] = useState<SkillStatus | null>(null);
  const all = group.matched.length + group.partial.length + group.missing.length;
  const terms: Record<SkillStatus, string[]> = { matched: group.matched, partial: group.partial, missing: group.missing };
  const must = new Set(group.mustMissing);
  // Where the hovered segment starts, so the tooltip sits over it; past the middle it is anchored on its right.
  const start = active ? ORDER.slice(0, ORDER.indexOf(active)).reduce((n, s) => n + terms[s].length, 0) / all : 0;
  const end = active ? start + terms[active].length / all : 0;
  const anchor = start > 0.5 ? { right: `${100 - 100 * end}%` } : { left: `${100 * start}%` };
  return (
    <div className="relative" onMouseLeave={() => setActive(null)}>
      <div className={cn("flex w-full gap-[2px]", tall ? "h-4" : "h-3")}>
        {ORDER.filter((s) => terms[s].length).map((s) => (
          <button
            key={s}
            type="button"
            aria-label={`${group.name}: ${terms[s].length} ${STATUS[s].label.toLowerCase()}`}
            onMouseEnter={() => setActive(s)}
            onFocus={() => setActive(s)}
            onBlur={() => setActive(null)}
            className={cn(
              "h-full rounded-[4px] transition-opacity focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
              STATUS[s].fill,
              active && active !== s && "opacity-40",
            )}
            style={{ width: `${(100 * terms[s].length) / all}%` }}
          />
        ))}
      </div>
      {active && (
        <div
          role="tooltip"
          style={anchor}
          className="absolute bottom-full z-20 mb-2 w-max max-w-xs rounded-md border border-line bg-surface px-3 py-2 text-xs shadow-pop"
        >
          <p className="flex items-center gap-1.5 font-semibold text-fg">
            {(() => {
              const Icon = STATUS[active].icon;
              return <Icon className={cn("size-3.5", STATUS[active].iconClass)} aria-hidden />;
            })()}
            {STATUS[active].label}: {terms[active].length} of {all} ({pct(terms[active].length, all)}%)
          </p>
          <ul className="mt-1 space-y-0.5 text-body">
            {terms[active].slice(0, TOOLTIP_TERMS).map((t) => (
              <li key={t} className="truncate">
                {t}
                {active === "missing" && must.has(t) && <span className="ml-1 font-semibold text-danger-fg">(must-have)</span>}
              </li>
            ))}
            {terms[active].length > TOOLTIP_TERMS && <li className="text-muted">+{terms[active].length - TOOLTIP_TERMS} more</li>}
          </ul>
        </div>
      )}
    </div>
  );
}

/** How many of the JD's skills the resume matches, in total and per category. */
export function SkillsMatchChart({ m, actions }: { m: Metrics; actions?: ReactNode }) {
  const { groups, totals } = skillsMatch(m);
  if (!totals.all) return null;
  const overall: SkillGroup = {
    name: "All JD skills",
    matched: groups.flatMap((g) => g.matched),
    partial: groups.flatMap((g) => g.partial),
    missing: groups.flatMap((g) => g.missing),
    mustMissing: groups.flatMap((g) => g.mustMissing),
  };
  return (
    <Card>
      <SectionHeader
        icon={<ChartPie />}
        tone="mint"
        title="Skills match with the JD"
        description={`${totals.matched} of ${totals.all} skills and requirements the job asks for are matched. Hover the chart or a bar to see which.`}
        actions={actions}
      />
      <CardContent className="grid gap-8 lg:grid-cols-[17rem_1fr]">
        <Donut totals={totals} />
        <div className="space-y-4">
          <div className="space-y-1.5">
            <p className="flex items-baseline justify-between text-xs font-semibold uppercase tracking-wide text-muted">
              <span>All JD skills</span>
              <span className="normal-case tracking-normal">{totals.all} total</span>
            </p>
            <StackedBar group={overall} tall />
          </div>
          <ul className="space-y-2.5" aria-label="Skills match per category">
            {groups.map((g) => {
              const all = g.matched.length + g.partial.length + g.missing.length;
              const share = pct(g.matched.length, all);
              return (
                <li key={g.name} className="grid grid-cols-[minmax(0,9rem)_1fr_3rem] items-center gap-3 sm:grid-cols-[minmax(0,12rem)_1fr_5.5rem]">
                  <span className="truncate text-sm text-body" title={g.name}>
                    {g.name}
                  </span>
                  <StackedBar group={g} />
                  <span className="text-right text-xs tabular-nums text-muted">
                    <span className="font-semibold text-fg">{g.matched.length}</span>/{all}
                    <span className="hidden sm:inline"> · {share}%</span>
                  </span>
                </li>
              );
            })}
          </ul>
        </div>
      </CardContent>
    </Card>
  );
}

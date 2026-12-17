import { ArrowRight, Check, EyeOff, Gauge, Lock, TrendingDown, TrendingUp } from "lucide-react";

import { ScoreMeter, SectionHeader } from "@/components/ReportCard";
import { Badge, Card, CardContent, Progress, StatusChip } from "@/components/ui/primitives";
import { viewsOf } from "@/lib/evidence";
import { signed } from "@/lib/progress";
import { pastelCallout, toneFill, toneInk } from "@/lib/reportTone";
import type { AuditVersion, Metrics } from "@/lib/types";
import { cn, scoreTone, toneLabel, type Tone } from "@/lib/utils";

/** Status chip tone for a score tone. */
export const chipTone: Record<Tone, "success" | "warning" | "danger"> = { good: "success", fair: "warning", poor: "danger" };

/** Why the overall score is held down by a cap, in plain words; null when no cap applies. */
export function capReason(m: Metrics): string | null {
  if (m.evidence_cap != null) return `Capped at ${m.evidence_cap}%: no dated roles back up the skills`;
  if (m.years_cap != null && m.overall <= m.years_cap) return `Held at ${m.years_cap}% at most: less than half the required years are shown`;
  const d = m.domain;
  if (d && d.fit !== "same" && m.overall <= d.cap) return `Capped at ${d.cap}%: ${d.fit} field (${d.resume_domain} vs ${d.jd_domain})`;
  return null;
}

/** A compact metric tile: label, value in the score's colour, a bar. */
function Metric({ label, value, pct }: { label: string; value: string; pct: number }) {
  const tone = scoreTone(pct);
  return (
    <div className="space-y-2 rounded-lg border border-line bg-canvas/60 p-3.5">
      <p className="text-sm font-medium text-body">{label}</p>
      <p className={cn("text-2xl font-semibold leading-none tabular-nums", toneInk[tone])}>{value}</p>
      <Progress value={pct} color={toneFill[tone]} label={`${label} ${value}`} />
    </div>
  );
}

/** The change since the first version, as a small chip. */
function Delta({ change, since }: { change: number; since: string }) {
  const Icon = change > 0 ? TrendingUp : change < 0 ? TrendingDown : null;
  return (
    <Badge tone={change > 0 ? "success" : change < 0 ? "danger" : "neutral"} className="rounded-full px-2.5 py-1 font-semibold">
      {Icon && <Icon className="size-3.5" aria-hidden />}
      {signed(change)} since {since}
    </Badge>
  );
}

/**
 * The report's headline: the overall match and its verdict, the change since the first version, what a keyword ATS
 * sees next to what a recruiter would credit, the must-have and experience fit, and the wording risk.
 */
export function ScoreSummary({
  version,
  first,
  riskOnly = false,
  onRiskOnlyChange,
}: {
  version: AuditVersion;
  first?: AuditVersion;
  riskOnly?: boolean;
  onRiskOnlyChange?: (on: boolean) => void;
}) {
  const m = version.metrics;
  const views = viewsOf(m);
  const tone = scoreTone(m.overall);
  const change = first && first.id !== version.id ? m.overall - first.metrics.overall : null;
  const mustPct = views.must_total ? Math.round((100 * views.must_met) / views.must_total) : 100;
  const cap = capReason(m);
  const risk = m.wording_risk; // missing on versions scanned before the evidence map
  return (
    <Card>
      <SectionHeader
        icon={<Gauge />}
        tone="lavender"
        title="Match summary"
        description="How this resume reads to a keyword ATS and to a recruiter, for this job."
      />
      <CardContent className="space-y-6">
        <div className="grid gap-6 md:grid-cols-[minmax(0,15rem)_minmax(0,1fr)] md:gap-10">
          <div className="space-y-3">
            <p className="text-sm font-medium text-body">Overall match</p>
            <p className={cn("text-6xl font-bold leading-none tracking-tight tabular-nums", toneInk[tone])}>{m.overall}%</p>
            <div className="flex flex-wrap items-center gap-2">
              <StatusChip tone={chipTone[tone]}>{toneLabel[tone]}</StatusChip>
              {change !== null && first && <Delta change={change} since={first.label} />}
            </div>
            {cap && (
              <Badge tone="warning" className="whitespace-normal" title={m.domain?.explanation ?? "The overall score can't go above this until the cause is fixed"}>
                <Lock className="size-3 shrink-0" aria-hidden />
                {cap}
              </Badge>
            )}
            <p className="sr-only">
              ATS view {views.ats}% · Recruiter view {views.recruiter}%
            </p>
          </div>
          <div className="space-y-5 md:border-l md:border-line md:pl-10">
            <ScoreMeter label="ATS view" value={views.ats} hint="Keywords, title, experience and format, as an ATS checks them." />
            <ScoreMeter label="Recruiter view" value={views.recruiter} hint="Credit a recruiter would give, equivalents included." />
          </div>
        </div>
        <div className="grid gap-3 border-t border-line pt-5 sm:grid-cols-3">
          <Metric label="Must-haves met" value={`${views.must_met} / ${views.must_total}`} pct={mustPct} />
          <Metric label="Experience fit" value={`${m.seniority}%`} pct={m.seniority} />
          {risk && risk.length > 0 && onRiskOnlyChange && (
            <button
              type="button"
              aria-pressed={riskOnly}
              onClick={() => onRiskOnlyChange(!riskOnly)}
              className={cn(
                "flex flex-col items-start gap-1.5 rounded-lg border p-3.5 text-left text-sm transition-shadow",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-surface",
                pastelCallout.butter,
                riskOnly ? "ring-2 ring-pastel-butter-ink/50" : "hover:shadow-card",
              )}
            >
              <span className="flex items-center gap-1.5 font-semibold">
                <EyeOff className="size-4 shrink-0" aria-hidden />
                Wording risk
              </span>
              <span className="text-fg">
                {risk.length} {risk.length === 1 ? "requirement" : "requirements"} you meet but the ATS can't see
              </span>
              <span className="mt-auto inline-flex items-center gap-1 text-xs font-semibold">
                {riskOnly ? "Shown in the evidence map" : "Show in the evidence map"}
                <ArrowRight className="size-3.5" aria-hidden />
              </span>
            </button>
          )}
          {risk?.length === 0 && (
            <div className={cn("flex flex-col gap-1.5 rounded-lg border p-3.5 text-sm", pastelCallout.mint)}>
              <span className="flex items-center gap-1.5 font-semibold">
                <Check className="size-4" aria-hidden />
                No wording risk
              </span>
              <span className="text-fg">Every requirement you meet uses words an ATS finds.</span>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

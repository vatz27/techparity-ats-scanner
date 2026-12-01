import { EyeOff, Lock, TrendingDown, TrendingUp } from "lucide-react";

import { ScoreGauge } from "@/components/ScoreGauge";
import { Badge, Card, Progress } from "@/components/ui/primitives";
import { viewsOf } from "@/lib/evidence";
import { signed } from "@/lib/progress";
import type { AuditVersion, Metrics } from "@/lib/types";
import { cn, scoreTone, toneHex, toneLabel, toneText } from "@/lib/utils";

function Stat({ label, value, pct }: { label: string; value: string; pct: number }) {
  const tone = scoreTone(pct);
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <span className="text-slate-300">{label}</span>
        <span className={cn("font-semibold tabular-nums", toneText[tone])}>{value}</span>
      </div>
      <Progress value={pct} color={toneHex[tone]} label={`${label} ${value}`} />
    </div>
  );
}

/** Why the overall score is held down by a cap, in plain words; null when no cap applies. */
export function capReason(m: Metrics): string | null {
  if (m.evidence_cap != null) return `Capped at ${m.evidence_cap}%: no dated roles back up the skills`;
  const d = m.domain;
  if (d && d.fit !== "same" && m.overall <= d.cap) return `Capped at ${d.cap}%: ${d.fit} field (${d.resume_domain} vs ${d.jd_domain})`;
  return null;
}

/**
 * The report's headline in one card: the overall match and its verdict, the change since the first version,
 * what a keyword ATS sees next to what a recruiter would credit, and the must-have and experience fit.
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
    <Card className="grid gap-8 p-6 md:grid-cols-2 xl:grid-cols-[1fr_auto_auto_1.2fr] xl:items-center">
      <div className="space-y-2">
        <p className="text-sm font-medium text-slate-400">Overall match</p>
        <p className={cn("text-6xl font-extrabold leading-none tracking-tight tabular-nums", toneText[tone])}>{m.overall}%</p>
        <div className="flex flex-wrap gap-2">
          <Badge tone={tone}>{toneLabel[tone]}</Badge>
          {cap && (
            <Badge tone="fair" title={m.domain?.explanation ?? "The overall score can't go above this until the cause is fixed"}>
              <Lock className="size-3" aria-hidden />
              {cap}
            </Badge>
          )}
        </div>
        <p className="text-sm text-slate-300">
          ATS view {views.ats}% · Recruiter view {views.recruiter}%
        </p>
        {change !== null && first && (
          <p
            className={cn(
              "flex items-center gap-1 text-sm font-semibold",
              change > 0 ? "text-emerald-400" : change < 0 ? "text-rose-400" : "text-slate-400",
            )}
          >
            {change > 0 ? <TrendingUp className="size-4" aria-hidden /> : change < 0 ? <TrendingDown className="size-4" aria-hidden /> : null}
            {signed(change)} since {first.label}
          </p>
        )}
      </div>
      <div className="space-y-2 text-center md:col-span-1">
        <ScoreGauge value={views.ats} label="Keyword ATS" size={144} />
        <p className="mx-auto max-w-[11rem] text-xs text-slate-400">Keywords, title, experience and format, as an ATS checks them</p>
      </div>
      <div className="space-y-2 text-center">
        <ScoreGauge value={views.recruiter} label="Recruiter" size={144} />
        <p className="mx-auto max-w-[11rem] text-xs text-slate-400">Credit a recruiter would give, equivalents included</p>
      </div>
      <div className="space-y-4">
        <Stat label="Must-haves met" value={`${views.must_met} / ${views.must_total}`} pct={mustPct} />
        <Stat label="Experience fit" value={`${m.seniority}%`} pct={m.seniority} />
        {risk && risk.length > 0 && onRiskOnlyChange && (
          <button
            type="button"
            aria-pressed={riskOnly}
            onClick={() => onRiskOnlyChange(!riskOnly)}
            className={cn(
              "flex w-full items-start gap-2 rounded-md border px-3 py-2 text-left text-xs font-semibold transition-colors " +
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              riskOnly ? "border-amber-500 bg-amber-900/60 text-amber-100" : "border-amber-800 bg-amber-950/60 text-amber-300 hover:bg-amber-900/50",
            )}
          >
            <EyeOff className="mt-0.5 size-3.5 shrink-0" aria-hidden />
            Wording risk: {risk.length} {risk.length === 1 ? "requirement" : "requirements"} you meet but the ATS can't see
          </button>
        )}
        {risk?.length === 0 && <Badge tone="good">No wording risk</Badge>}
      </div>
    </Card>
  );
}

import { CircleCheck, ClipboardCheck, FilePlus2, GraduationCap, Info, Target, Type } from "lucide-react";
import { Link } from "react-router-dom";

import { Button, buttonVariants } from "@/components/ui/button";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, Progress } from "@/components/ui/primitives";
import { BUILDER_STEPS } from "@/lib/resumeData";
import type { LiftStep, Metrics } from "@/lib/types";
import { cn, scoreTone, toneHex, toneText } from "@/lib/utils";

const ACTION_ICON: Record<LiftStep["action"], typeof Type> = {
  checkin: ClipboardCheck,
  exact_word: Type,
  add_evidence: FilePlus2,
  qualification: GraduationCap,
};

export interface LiftView {
  now: number;
  target: number;
  /** The plan's steps still worth doing, each with the overall it projects once it and every step before it are done. */
  steps: (LiftStep & { projected: number })[];
  projected: number;
  reached: boolean;
  already: boolean;
  /** Steps left out because the user answered No to them in Skill Check-in. */
  skipped: number;
}

/**
 * The plan as the report shows it. The server's scores come from the requirements alone, before Resume health adds
 * the title and format parts, so the plan is anchored on the overall shown at the top and each step adds its gain
 * (each gain was measured on top of the steps before it). Steps the user said No to are left out: the plan never
 * asks for something they don't have. Null for versions without a plan (rule engine, older scans).
 */
export function liftView(m: Metrics, saidNo: ReadonlySet<string> = new Set()): LiftView | null {
  const lift = m.lift;
  if (!lift) return null;
  const now = m.overall;
  const already = now >= lift.target;
  const steps: LiftView["steps"] = [];
  let running = now;
  for (const step of already ? [] : lift.steps) {
    if (saidNo.has(step.id)) continue;
    running = Math.min(lift.ceiling, running + step.gain);
    steps.push({ ...step, projected: running });
    if (running >= lift.target) break;
  }
  return {
    now,
    target: lift.target,
    steps,
    projected: running,
    reached: running >= lift.target,
    already,
    skipped: lift.steps.filter((s) => saidNo.has(s.id)).length,
  };
}

function headline(view: LiftView): string {
  const fixes = view.steps.length === 1 ? "This fix takes" : `These ${view.steps.length} fixes take`;
  if (view.already) return `You're at ${view.now}%, already at the ${view.target}% target. Keep what's working front and centre.`;
  if (!view.steps.length) return `You're at ${view.now}%. There's no wording fix left that moves the score for this job.`;
  if (view.reached) return `You're at ${view.now}%. ${fixes} you to ~${view.projected}%.`;
  return `You're at ${view.now}%. ${fixes} you to ~${view.projected}%, part of the way to ${view.target}%.`;
}

function Meter({ label, value }: { label: string; value: number }) {
  const tone = scoreTone(value);
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <span className="text-slate-300">{label}</span>
        <span className={cn("font-semibold tabular-nums", toneText[tone])}>{value}%</span>
      </div>
      <Progress value={value} color={toneHex[tone]} label={`${label} ${value}%`} />
    </div>
  );
}

/**
 * Path to 85%: what already works (with the resume line that proves it), then the fewest fixes that lift the overall
 * match to the target, each with its projected score. A lower target is explained, never hidden.
 */
export function LiftPlan({
  m,
  saidNo,
  checkinIds,
  onCheckIn,
  resumeId,
  onShowEvidence,
}: {
  m: Metrics;
  saidNo?: ReadonlySet<string>;
  /** Requirements Skill Check-in can ask about now; their steps get a Check in button. */
  checkinIds?: ReadonlySet<string>;
  onCheckIn?: (requirementId: string) => void;
  /** The builder resume the audit scans: "Add evidence" steps open its Experience step. */
  resumeId?: number | null;
  /** Without a builder resume, "Add evidence" steps show the requirement's row in the Evidence map. */
  onShowEvidence?: (requirementId: string) => void;
}) {
  const view = liftView(m, saidNo);
  if (!view || !m.lift) return null;
  const { note, strengths } = m.lift;
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Target className="size-4 text-indigo-300" aria-hidden />
          Path to {view.target}%
        </CardTitle>
        <CardDescription>{headline(view)}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        {!view.already && view.steps.length > 0 && (
          <div className="grid gap-3 sm:grid-cols-2" aria-label="Lift meter">
            <Meter label="Now" value={view.now} />
            <Meter label={`After ${view.steps.length === 1 ? "this fix" : "these fixes"} (estimate)`} value={view.projected} />
          </div>
        )}
        {note && (
          <p className="flex gap-2 rounded-md border border-amber-800/70 bg-amber-950/30 p-3 text-sm text-amber-100">
            <Info className="mt-0.5 size-4 shrink-0 text-amber-300" aria-hidden />
            {note}
          </p>
        )}
        {strengths.length > 0 && (
          <div className="space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">What's already working</h3>
            <ul className="space-y-2">
              {strengths.map((s) => (
                <li key={s.id} className="flex gap-2 text-sm">
                  <CircleCheck className="mt-0.5 size-4 shrink-0 text-emerald-400" aria-hidden />
                  <span className="min-w-0">
                    <span className="font-medium text-slate-100">{s.label}</span>
                    {s.importance === "must" && (
                      <Badge tone="good" className="ml-2">
                        Must-have
                      </Badge>
                    )}
                    {s.proof && <span className="block text-slate-400">“{s.proof}”</span>}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}
        {view.steps.length > 0 && (
          <div className="space-y-2">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">The plan, biggest lift first</h3>
            <p className="text-xs text-slate-500">
              Steps build on each other: each gain is measured with the steps above it done, so it can differ from the
              estimate Skill Check-in shows for that skill on its own.
            </p>
            <ol className="space-y-2">
              {view.steps.map((step, index) => {
                const Icon = ACTION_ICON[step.action];
                const canCheckIn = onCheckIn && checkinIds?.has(step.id);
                return (
                  <li key={step.id} className="rounded-md border border-slate-800 p-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <p className="flex flex-wrap items-center gap-2 text-sm">
                        <span className="flex size-6 items-center justify-center rounded-full bg-indigo-950 text-xs font-bold text-indigo-300">
                          {index + 1}
                        </span>
                        <span className="font-semibold text-white">{step.label}</span>
                        <Badge>{step.category}</Badge>
                        <Badge tone={step.importance === "must" ? "indigo" : "neutral"}>
                          {step.importance === "must" ? "Must-have" : "Nice to have"}
                        </Badge>
                      </p>
                      <p className="text-sm tabular-nums">
                        <span className="text-emerald-400">+{step.gain}</span>{" "}
                        <span className="text-slate-400">→ ~{step.projected}%</span>
                      </p>
                    </div>
                    <p className="mt-2 flex items-center gap-1.5 text-sm font-medium text-indigo-300">
                      <Icon className="size-4 shrink-0" aria-hidden />
                      {step.action_label}
                    </p>
                    <p className="mt-1 text-sm text-slate-300">{step.detail}</p>
                    {canCheckIn && (
                      <Button variant="secondary" size="sm" className="mt-2" onClick={() => onCheckIn(step.id)}>
                        <ClipboardCheck aria-hidden />
                        Check in on {step.label}
                      </Button>
                    )}
                    {!canCheckIn && step.action === "add_evidence" && resumeId && (
                      <Link to={`/resumes/${resumeId}/edit?step=${BUILDER_STEPS.indexOf("Experience")}`} className={buttonVariants({ variant: "secondary", size: "sm", className: "mt-2" })}>
                        <FilePlus2 aria-hidden />
                        Add it under a role in the resume builder
                      </Link>
                    )}
                    {!canCheckIn && step.action === "add_evidence" && !resumeId && onShowEvidence && (
                      <Button variant="secondary" size="sm" className="mt-2" onClick={() => onShowEvidence(step.id)}>
                        <FilePlus2 aria-hidden />
                        Show in the Evidence map
                      </Button>
                    )}
                  </li>
                );
              })}
            </ol>
          </div>
        )}
        {view.skipped > 0 && (
          <p className="text-xs text-slate-500">
            {view.skipped === 1 ? "1 fix is" : `${view.skipped} fixes are`} left out because you told Skill Check-in you
            haven't done {view.skipped === 1 ? "it" : "them"}.
          </p>
        )}
        {!view.already && view.steps.length > 0 && (
          <p className="text-xs text-slate-500">
            Estimates use the same scoring as a real scan. Only make a change that is true; a rescan shows the real score.
          </p>
        )}
      </CardContent>
    </Card>
  );
}

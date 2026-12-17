import { ArrowRight, ClipboardCheck, GitMerge, Sparkles } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { CheckinCard } from "@/lib/checkin";
import { cn } from "@/lib/utils";

export interface NextAction {
  /** "Check in on Kafka" */
  title: string;
  /** "+6 overall" when the engine estimated it */
  gain: string | null;
  detail: string;
  kind: "checkin" | "merge";
  /** The Check-in card to open first */
  id?: string;
}

/** The single best next step: the Check-in gap with the largest estimated gain (cards come ranked from
 * checkinCards), else adding missing keywords, else null. */
export function nextAction(cards: CheckinCard[], mergeableCount: number): NextAction | null {
  const top = cards[0];
  if (top) {
    const g = top.gain;
    return {
      kind: "checkin",
      id: top.id,
      title: `Check in on ${top.label}`,
      gain: g && g.gain_overall > 0 ? `+${g.gain_overall} overall` : null,
      detail: g
        ? `If you have done it, one bullet in your own words lifts ${g.category} ${g.category_before} → ${g.category_after} (estimate, the rescan confirms).`
        : top.importance === "must"
          ? "A must-have the resume doesn't show yet. If you have done it, add one bullet in your own words."
          : "If you have done it, add one bullet in your own words.",
    };
  }
  if (mergeableCount > 0) {
    return {
      kind: "merge",
      title: `Add ${mergeableCount} missing ${mergeableCount === 1 ? "keyword" : "keywords"}`,
      gain: null,
      detail: "Lists the job's missing keywords for ATS filters and rescans. Recruiters credit them once a role shows them, so remove any you haven't used.",
    };
  }
  return null;
}

/**
 * One ranked next step on a lavender card, with Auto-Merge as the secondary action. `compact` stacks it for the
 * report's narrow right rail.
 */
export function NextActionCard({
  cards,
  mergeableCount,
  onCheckin,
  onMerge,
  busy,
  compact = false,
  className,
}: {
  cards: CheckinCard[];
  mergeableCount: number;
  onCheckin: (id: string) => void;
  onMerge: () => void;
  busy?: boolean;
  compact?: boolean;
  className?: string;
}) {
  const action = nextAction(cards, mergeableCount);
  if (!action) return null;
  return (
    <section
      aria-label="Your best next step"
      className={cn(
        "no-print flex flex-col rounded-lg border border-pastel-lavender-ink/15 bg-pastel-lavender p-4",
        compact ? "gap-3" : "gap-4 sm:flex-row sm:items-center sm:justify-between sm:p-5",
        className,
      )}
    >
      <div className="min-w-0 space-y-1.5">
        <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-pastel-lavender-ink">
          <Sparkles className="size-3.5" aria-hidden />
          Your best next step
        </p>
        <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-base font-semibold text-fg">
          {action.title}
          {action.gain && <span className="rounded-full bg-surface px-2 py-0.5 text-xs font-semibold text-success-fg">{action.gain}</span>}
        </p>
        <p className={cn("text-sm text-body", compact && "line-clamp-3")} title={compact ? action.detail : undefined}>
          {action.detail}
        </p>
      </div>
      <div className={cn("flex shrink-0 flex-wrap gap-2", compact && "flex-col gap-1 [&>button]:w-full")}>
        {action.kind === "checkin" ? (
          <Button onClick={() => onCheckin(action.id!)} disabled={busy} title="Skill Check-in">
            <ClipboardCheck aria-hidden />
            Start
            <ArrowRight aria-hidden />
          </Button>
        ) : (
          <Button onClick={onMerge} disabled={busy} title="Auto-Merge">
            <GitMerge aria-hidden />
            Add keywords
          </Button>
        )}
        {action.kind === "checkin" && mergeableCount > 0 && (
          <Button variant="ghost" className="rounded-full text-pastel-lavender-ink hover:bg-surface/70 hover:text-pastel-lavender-ink" onClick={onMerge} disabled={busy} title="Auto-Merge">
            <GitMerge aria-hidden />
            Add missing keywords
          </Button>
        )}
      </div>
    </section>
  );
}

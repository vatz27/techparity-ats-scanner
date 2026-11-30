import { ArrowRight, ClipboardCheck, GitMerge } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/primitives";
import type { CheckinCard } from "@/lib/checkin";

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
      detail: "Appends the job's missing keywords and rescans. Remove any you haven't used before you send it.",
    };
  }
  return null;
}

/** One ranked next step under the score, with Auto-Merge as the secondary action. */
export function NextActionCard({
  cards,
  mergeableCount,
  onCheckin,
  onMerge,
  busy,
}: {
  cards: CheckinCard[];
  mergeableCount: number;
  onCheckin: (id: string) => void;
  onMerge: () => void;
  busy?: boolean;
}) {
  const action = nextAction(cards, mergeableCount);
  if (!action) return null;
  return (
    <Card className="no-print flex flex-col gap-3 border-indigo-800/70 bg-indigo-950/20 p-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0 space-y-1">
        <p className="text-xs font-semibold uppercase tracking-wide text-indigo-300">Your best next step</p>
        <p className="flex flex-wrap items-baseline gap-x-2 text-base font-semibold text-white">
          {action.title}
          {action.gain && <span className="text-emerald-400">· {action.gain}</span>}
        </p>
        <p className="text-sm text-slate-300">{action.detail}</p>
      </div>
      <div className="flex shrink-0 flex-wrap gap-2">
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
          <Button variant="ghost" onClick={onMerge} disabled={busy} title="Auto-Merge">
            <GitMerge aria-hidden />
            Add missing keywords
          </Button>
        )}
      </div>
    </Card>
  );
}

import { EyeOff, ShieldAlert } from "lucide-react";

import { Badge, StatusChip } from "@/components/ui/primitives";
import { formatYears } from "@/lib/experience";
import { CANDIDATE_STATUS_TONE } from "@/lib/hiring";
import { LABEL_TONE, STATUS_LABEL, candidateName, employerLabel, isRevealed, yearsAsked } from "@/lib/talent";
import type { MatchCandidate } from "@/lib/talentTypes";
import { cn } from "@/lib/utils";

import { FitRing } from "./FitRing";
import { SkillChips } from "./SkillChips";

/** One ranked candidate. The whole card opens the drawer (the name button stretches over it); the checkbox sits above. */
export function CandidateRow({
  candidate: c,
  rank,
  blind,
  selected,
  selectDisabled,
  onToggleSelect,
  onOpen,
}: {
  candidate: MatchCandidate;
  rank: number;
  blind: boolean;
  selected: boolean;
  /** compare already holds 3 */
  selectDisabled: boolean;
  onToggleSelect: () => void;
  onOpen: () => void;
}) {
  const name = candidateName(c, blind);
  const label = employerLabel(c.verdict, c.overall);
  const hidden = !isRevealed(c.status, blind);
  return (
    <li
      className={cn(
        "relative flex items-start gap-3 rounded-lg border bg-surface p-4 shadow-card transition-colors hover:bg-subtle/50",
        selected ? "border-primary ring-1 ring-primary" : "border-line",
      )}
    >
      <input
        type="checkbox"
        className="relative z-10 mt-4 size-4 shrink-0 cursor-pointer rounded border-line-strong accent-[rgb(var(--tp-primary))]"
        checked={selected}
        disabled={selectDisabled && !selected}
        onChange={onToggleSelect}
        aria-label={`Compare ${name}`}
      />
      <div className="flex shrink-0 flex-col items-center gap-1 sm:flex-row sm:gap-3">
        <span className="text-sm font-semibold tabular-nums text-muted sm:w-7" aria-label={`Rank ${rank}`}>
          #{rank}
        </span>
        <FitRing value={c.overall} />
      </div>
      <div className="min-w-0 flex-1 space-y-1.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={onOpen}
            aria-label={`Open ${name}, fit ${c.overall}%, ${label}`}
            className={
              "text-left font-semibold text-fg hover:text-link focus-visible:outline-none " +
              "after:absolute after:inset-0 after:rounded-lg after:content-[''] focus-visible:after:ring-2 focus-visible:after:ring-primary"
            }
          >
            {name}
          </button>
          {hidden && <EyeOff className="size-3.5 text-faint" role="img" aria-label="Name hidden (blind mode)" />}
          <Badge tone={LABEL_TONE[label]}>{label}</Badge>
          {c.status !== "new" && <StatusChip tone={CANDIDATE_STATUS_TONE[c.status]}>{STATUS_LABEL[c.status]}</StatusChip>}
          {c.flags.length > 0 && (
            <Badge tone="warning" className="relative z-10" title={c.flags.join("\n")}>
              <ShieldAlert className="size-3" aria-hidden />
              {c.flags.length} to verify
            </Badge>
          )}
          <span className="text-xs text-muted">{c.origin}</span>
        </div>
        <p className="text-sm text-muted">{c.why}</p>
        <p className="text-xs text-body">
          Total / relevant / asked: {formatYears(c.years.total)} / {formatYears(c.years.relevant)} / {yearsAsked(c.years)}
        </p>
        <SkillChips matched={c.matched} equivalent={c.equivalent} missing={c.missing_must} max={Number.POSITIVE_INFINITY} />
      </div>
    </li>
  );
}

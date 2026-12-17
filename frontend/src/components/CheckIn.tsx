import { TriangleAlert } from "lucide-react";
import { useId, useState } from "react";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Badge, FieldError, Input, Label, Textarea } from "@/components/ui/primitives";
import {
  BULLET_MAX,
  NUMBER_NUDGE,
  WHAT_MAX,
  bulletCount,
  bulletMarker,
  bulletOf,
  checkinSubmission,
  draftProblem,
  emptyDraft,
  gainLine,
  hasNumber,
  namesTerm,
  verbsFor,
  withVerb,
  type CheckinCard,
  type CheckinDraft,
} from "@/lib/checkin";
import { importanceLabel } from "@/lib/evidence";
import type { ResumeEdit, ResumeMap, SkillAnswer } from "@/lib/types";
import { cn } from "@/lib/utils";

const ANSWERS: { value: SkillAnswer["answer"]; label: string }[] = [
  { value: "yes", label: "Yes" },
  { value: "some", label: "Some" },
  { value: "no", label: "No" },
];

const select =
  "h-10 w-full rounded-lg border border-line-strong bg-surface px-3 text-sm text-fg focus-visible:border-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/25";

function GapCard({
  card,
  draft,
  roles,
  marker,
  onChange,
}: {
  card: CheckinCard;
  draft: CheckinDraft | undefined;
  roles: ResumeMap["roles"];
  /** The resume's own bullet marker, which the new bullet uses too. */
  marker: string;
  onChange: (draft: CheckinDraft) => void;
}) {
  const id = useId();
  const current = draft ?? emptyDraft;
  const bullet = bulletOf(card, current, marker);
  const problem = draftProblem(card, draft, roles, marker);
  const said = current.answer === "yes" || current.answer === "some";
  const gain = gainLine(card);
  // Changing the answer's content rebuilds the bullet from the template; editing the bullet keeps the user's words.
  const update = (patch: Partial<CheckinDraft>) => onChange({ ...current, bullet: undefined, ...patch });

  return (
    <div className="space-y-4">
      <div className="space-y-1.5">
        {card.category && <p className="text-xs font-semibold uppercase tracking-wide text-muted">{card.category}</p>}
        <p className="flex flex-wrap items-center gap-1.5">
          <span className="text-base font-semibold text-fg">{card.label}</span>
          {card.importance && <Badge tone={card.importance === "must" ? "indigo" : "neutral"}>{importanceLabel(card.importance)}</Badge>}
          {card.unsupported && <Badge tone="fair">Listed, not shown in a role</Badge>}
        </p>
        <p className="border-l-2 border-line-strong pl-3 text-sm text-body">{card.text}</p>
        {gain && <p className="text-xs font-medium text-success-fg">{gain}</p>}
      </div>
      <fieldset className="space-y-2">
        <legend className="text-sm font-semibold text-fg">Have you done this?</legend>
        <div className="flex gap-2">
          {ANSWERS.map((option) => (
            <button
              key={option.value}
              type="button"
              aria-pressed={current.answer === option.value}
              onClick={() => onChange({ ...current, answer: current.answer === option.value ? undefined : option.value })}
              className={cn(
                "rounded-full border px-4 py-1.5 text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
                current.answer === option.value ? "border-primary/40 bg-primary-soft text-primary-soft-fg" : "border-line-strong text-body hover:bg-subtle",
              )}
            >
              {option.label}
            </button>
          ))}
        </div>
      </fieldset>
      {current.answer === "no" && (
        <p className="rounded-lg border border-line bg-subtle p-3 text-sm text-body">
          Marked as a genuine gap. Nothing is added to your resume, and this audit won't ask about it again.
          {card.unsupported && " Your resume still lists it, so after you save, the report offers to remove it from that line."}
        </p>
      )}
      {said && (
        <div className="space-y-3">
          <div className="space-y-1.5">
            <Label htmlFor={`${id}-role`}>Role</Label>
            <select id={`${id}-role`} className={select} value={current.role} onChange={(e) => update({ role: Number(e.target.value) })}>
              {roles.map((role, index) => (
                <option key={role.line} value={index}>
                  {role.title}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor={`${id}-what`}>What did you do?</Label>
            <div className="flex flex-wrap gap-1.5" aria-label="Start with a verb">
              {verbsFor(card.kind, card.term).map((verb) => (
                <button
                  key={verb}
                  type="button"
                  onClick={() => update({ what: withVerb(current.what, verb) })}
                  className="rounded-full border border-line-strong px-2.5 py-0.5 text-xs text-body hover:bg-subtle focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                >
                  {verb}
                </button>
              ))}
            </div>
            <Input
              id={`${id}-what`}
              value={current.what}
              maxLength={WHAT_MAX}
              placeholder={`e.g. Deployed 40 services on ${card.term}`}
              onChange={(e) => update({ what: e.target.value })}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor={`${id}-result`}>Result or number (optional)</Label>
            <Input id={`${id}-result`} value={current.result} maxLength={WHAT_MAX} placeholder="e.g. cutting release time 30%" onChange={(e) => update({ result: e.target.value })} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor={`${id}-bullet`}>Bullet added under {roles[current.role]?.title ?? "the role"}</Label>
            <Textarea
              id={`${id}-bullet`}
              className="min-h-[64px]"
              value={bullet}
              maxLength={BULLET_MAX}
              // One resume line: a pasted line break becomes a space.
              onChange={(e) => onChange({ ...current, bullet: e.target.value.replace(/\s*[\r\n]+\s*/g, " ") })}
            />
            {current.what.trim() && !hasNumber(bullet) && <p className="text-xs text-muted">{NUMBER_NUDGE}</p>}
            {current.what.trim() && !namesTerm(bullet, card.term) && (
              <p className="flex items-start gap-1.5 text-xs text-warning-fg">
                <TriangleAlert className="mt-0.5 size-3.5 shrink-0" aria-hidden />
                The bullet no longer names {card.term}, so a keyword ATS won't find it here.
              </p>
            )}
          </div>
          <label className="flex items-center gap-2 text-sm text-body">
            <input type="checkbox" checked={current.skills !== false} onChange={(e) => onChange({ ...current, skills: e.target.checked })} />
            Also add {card.term} to your skills line
          </label>
          <FieldError message={problem ?? undefined} />
        </div>
      )}
    </div>
  );
}

/** One card per gap: "Have you done this?" Yes or Some adds one bullet of the user's own words under the chosen role;
 * No marks a genuine gap. Unanswered cards are skipped. Mount it only while open, so every session starts unanswered
 * with the cards it opened with. */
export function CheckIn({
  cards: initialCards,
  roles,
  lines,
  skillsLines = [],
  onApply,
  onClose,
  busy,
}: {
  cards: CheckinCard[];
  roles: ResumeMap["roles"];
  lines: string[];
  skillsLines?: number[];
  onApply: (answers: SkillAnswer[], edits: ResumeEdit[]) => void;
  onClose: () => void;
  busy: boolean;
}) {
  const [cards] = useState(initialCards);
  const [drafts, setDrafts] = useState<Record<string, CheckinDraft>>({});
  const [index, setIndex] = useState(0);
  const card = cards[index];
  const { answers, edits } = checkinSubmission(cards, drafts, lines, roles, skillsLines);
  const bullets = bulletCount(edits);
  const marker = bulletMarker(lines);
  const blocked = cards.some((c) => draftProblem(c, drafts[c.id], roles, marker));
  const last = index === cards.length - 1;

  return (
    <Dialog
      open
      onClose={onClose}
      title={`Check in on ${cards.length} ${cards.length === 1 ? "gap" : "gaps"}`}
      description="Tell us what you've really done, biggest gains first. A Yes or Some adds one bullet in your words under that role; nothing is added without it."
      footer={
        <>
          <span className="mr-auto self-center text-xs text-muted">
            {index + 1} of {cards.length} · {answers.length} answered
          </span>
          <Button variant="ghost" onClick={() => setIndex(index - 1)} disabled={index === 0}>
            Back
          </Button>
          {!last && (
            <Button variant="secondary" onClick={() => setIndex(index + 1)}>
              {drafts[card?.id ?? ""]?.answer ? "Next" : "Skip"}
            </Button>
          )}
          <Button onClick={() => onApply(answers, edits)} disabled={answers.length === 0 || blocked} loading={busy}>
            {bullets ? `Add ${bullets} ${bullets === 1 ? "bullet" : "bullets"} and rescan` : "Save answers"}
          </Button>
        </>
      }
    >
      {card && (
        <GapCard key={card.id} card={card} draft={drafts[card.id]} roles={roles} marker={marker} onChange={(draft) => setDrafts({ ...drafts, [card.id]: draft })} />
      )}
    </Dialog>
  );
}

import { Eye, EyeOff, ShieldAlert, X } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { toast } from "sonner";

import { ExperienceBar } from "@/components/ExperienceBar";
import { SkillYearsTable } from "@/components/SkillYearsTable";
import { Button } from "@/components/ui/button";
import { Badge, Label, Progress, Skeleton, Textarea } from "@/components/ui/primitives";
import { errorMessage } from "@/lib/api";
import { LABEL_TONE, STATUSES, STATUS_LABEL, candidateName, displayName, employerLabel, fitBand, isRevealed } from "@/lib/talent";
import type { CandidateDetail, CandidateStatus, MatchCandidate, PoolResume } from "@/lib/talentTypes";

import { FitRing } from "./FitRing";
import { SkillChips } from "./SkillChips";

const DOMAIN_TEXT: Record<MatchCandidate["domain_fit"], string> = {
  same: "Same field",
  adjacent: "Adjacent field",
  different: "Different field",
};

function ScoreLine({ label, value }: { label: string; value: number }) {
  const v = Math.round(value);
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs">
        <span className="text-slate-400">{label}</span>
        <span className="font-semibold tabular-nums text-slate-200">{v}%</span>
      </div>
      <Progress value={v} color={fitBand(v).hex} label={`${label} ${v}%`} />
    </div>
  );
}

/** Right-side sheet (full screen on phones) built on the native <dialog>, like ui/dialog.
 * With `resume` and no `candidate` (the candidate pool, no match run), it shows only status and notes. */
export function CandidateDrawer({
  candidate: c,
  resume = null,
  detail,
  error,
  blind,
  onClose,
  onUpdate,
}: {
  candidate: MatchCandidate | null;
  resume?: PoolResume | null;
  detail: CandidateDetail | null;
  error: string | null;
  blind: boolean;
  onClose: () => void;
  onUpdate: (id: number, patch: { status?: CandidateStatus; notes?: string }) => Promise<unknown>;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const notesId = useId();
  const statusId = useId();
  const [notes, setNotes] = useState("");
  const [savingNotes, setSavingNotes] = useState(false);
  const [savingStatus, setSavingStatus] = useState(false);
  const [showText, setShowText] = useState(false);
  const pr = c ? null : resume;
  const open = c !== null || pr !== null;

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  const saved = detail?.resume ?? pr;
  useEffect(() => {
    setNotes(saved?.notes ?? "");
  }, [saved?.id, saved?.notes]);

  useEffect(() => setShowText(false), [c?.resume_id]);

  const id = c?.resume_id ?? pr?.id;
  const status = c?.status ?? pr?.status ?? "new";
  const name = c ? candidateName(c, blind) : pr ? displayName(pr, blind) : "";
  const label = c ? employerLabel(c.verdict, c.overall) : "Low";
  const hidden = c || pr ? !isRevealed(status, blind) : false;
  const email = c?.email ?? pr?.email;
  const exp = detail?.metrics.experience;
  const notesDirty = saved ? notes !== (saved.notes ?? "") : false;

  const saveStatus = async (status: CandidateStatus) => {
    if (id === undefined) return;
    setSavingStatus(true);
    try {
      await onUpdate(id, { status });
      toast.success(`Status set to ${STATUS_LABEL[status]}`);
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setSavingStatus(false);
    }
  };

  const saveNotes = async () => {
    if (id === undefined) return;
    setSavingNotes(true);
    try {
      await onUpdate(id, { notes });
      toast.success("Notes saved");
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setSavingNotes(false);
    }
  };

  const statusAndNotes = () => (
            <section className="grid gap-4 sm:grid-cols-2" aria-label="Status and notes">
              <div className="space-y-1.5">
                <Label htmlFor={statusId}>Status</Label>
                <select
                  id={statusId}
                  className="h-10 w-full rounded-md border border-input bg-slate-950/70 px-3 text-sm text-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  value={status}
                  disabled={savingStatus}
                  onChange={(e) => void saveStatus(e.target.value as CandidateStatus)}
                >
                  {STATUSES.map((s) => (
                    <option key={s} value={s}>
                      {STATUS_LABEL[s]}
                    </option>
                  ))}
                </select>
                {blind && <p className="text-[11px] text-slate-500">Shortlisting reveals the name in blind mode.</p>}
              </div>
              <div className="space-y-1.5">
                <Label htmlFor={notesId}>Private notes</Label>
                <Textarea
                  id={notesId}
                  rows={3}
                  className="min-h-[80px] font-sans text-sm"
                  maxLength={5000}
                  placeholder={saved ? "Only you can see these notes" : "Loading…"}
                  disabled={!saved}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
                <Button size="sm" variant="secondary" disabled={!notesDirty} loading={savingNotes} onClick={() => void saveNotes()}>
                  Save notes
                </Button>
              </div>
            </section>
  );

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={onClose}
      onClick={(event) => event.target === ref.current && onClose()}
      className={
        "fixed inset-y-0 left-auto right-0 m-0 h-dvh max-h-none w-full max-w-none border-0 border-l border-border bg-slate-900 p-0 " +
        "text-slate-100 shadow-2xl backdrop:bg-black/60 backdrop:backdrop-blur-sm sm:w-[min(600px,100vw)]"
      }
    >
      {pr && (
        <div className="flex h-full flex-col">
          <header className="flex items-start gap-3 border-b border-border p-4 sm:p-5">
            <div className="min-w-0 flex-1 space-y-1">
              <h2 id={titleId} className="flex items-center gap-2 truncate text-lg font-semibold text-white">
                {name}
                {hidden && <EyeOff className="size-4 text-slate-500" aria-label="Name hidden (blind mode)" />}
              </h2>
              <div className="flex flex-wrap items-center gap-1.5">
                <Badge>{pr.origin}</Badge>
                {pr.job_role && <Badge>{pr.job_role}</Badge>}
              </div>
              {!hidden && email && <p className="text-xs text-slate-400">{email}</p>}
              <p className="text-xs text-slate-500">Run Talent Match against a job description to see this person's fit.</p>
            </div>
            <Button variant="ghost" size="icon" aria-label="Close" onClick={onClose}>
              <X />
            </Button>
          </header>
          <div className="flex-1 space-y-6 overflow-y-auto p-4 sm:p-5">{statusAndNotes()}</div>
        </div>
      )}
      {c && (
        <div className="flex h-full flex-col">
          <header className="flex items-start gap-3 border-b border-border p-4 sm:p-5">
            <FitRing value={c.overall} size={64} />
            <div className="min-w-0 flex-1 space-y-1">
              <h2 id={titleId} className="flex items-center gap-2 truncate text-lg font-semibold text-white">
                {name}
                {hidden && <EyeOff className="size-4 text-slate-500" aria-label="Name hidden (blind mode)" />}
              </h2>
              <div className="flex flex-wrap items-center gap-1.5">
                <Badge tone={LABEL_TONE[label]}>{label} match</Badge>
                <Badge>{c.origin}</Badge>
                <Badge>{DOMAIN_TEXT[c.domain_fit]}</Badge>
              </div>
              <p className="text-sm text-slate-300">{c.why}</p>
              {!hidden && email && <p className="text-xs text-slate-400">{email}</p>}
            </div>
            <Button variant="ghost" size="icon" aria-label="Close" onClick={onClose}>
              <X />
            </Button>
          </header>

          <div className="flex-1 space-y-6 overflow-y-auto p-4 sm:p-5">
            {statusAndNotes()}

            <section className="space-y-3" aria-labelledby={`${titleId}-score`}>
              <h3 id={`${titleId}-score`} className="text-sm font-semibold text-white">
                Score breakdown
              </h3>
              <div className="grid gap-3 sm:grid-cols-2">
                <ScoreLine label="Overall fit" value={c.overall} />
                <ScoreLine label="Recruiter view" value={c.recruiter} />
                <ScoreLine label="Keyword ATS view" value={c.ats} />
                <ScoreLine
                  label={`Must-haves (${c.must_met}/${c.must_total})`}
                  value={c.must_total ? (c.must_met / c.must_total) * 100 : 0}
                />
                {detail && (
                  <>
                    <ScoreLine label="Stack parity" value={detail.metrics.stack_parity} />
                    <ScoreLine label="Seniority" value={detail.metrics.seniority} />
                  </>
                )}
              </div>
            </section>

            <section className="space-y-3" aria-labelledby={`${titleId}-years`}>
              <h3 id={`${titleId}-years`} className="text-sm font-semibold text-white">
                Years that count
              </h3>
              <ExperienceBar
                total={exp?.total_years ?? c.years.total}
                relevant={exp?.relevant_years ?? c.years.relevant}
                required={exp ? exp.required_years : c.years.required}
                verdict={exp ? exp.verdict : c.years.verdict}
                shortBy={exp?.short_by ?? c.years.short_by}
                estimated={exp?.source === "stated"}
              />
              {detail === null && !error && <Skeleton className="h-24 w-full" />}
              {exp && exp.lines.length > 0 && <SkillYearsTable lines={exp.lines} />}
              {exp && exp.gaps.length > 0 && (
                <p className="text-xs text-slate-400">
                  Career breaks: {exp.gaps.map((g) => `${g.from} to ${g.to}`).join(", ")}. Shown for context, never scored.
                </p>
              )}
            </section>

            <section className="space-y-2" aria-labelledby={`${titleId}-skills`}>
              <h3 id={`${titleId}-skills`} className="text-sm font-semibold text-white">
                Skills
              </h3>
              <SkillChips matched={c.matched} equivalent={c.equivalent} missing={c.missing_must} max={60} />
              {c.equivalent.length > 0 && (
                <p className="text-[11px] text-slate-500">≈ Equivalent tools are credited only when the Tech KB backs them.</p>
              )}
            </section>

            {c.flags.length > 0 && (
              <section className="space-y-2" aria-labelledby={`${titleId}-flags`}>
                <h3 id={`${titleId}-flags`} className="text-sm font-semibold text-white">
                  Truth Guard: verify in interview
                </h3>
                <ul className="flex flex-wrap gap-1.5">
                  {c.flags.map((f) => (
                    <li key={f}>
                      <Badge tone="fair">
                        <ShieldAlert className="size-3" aria-hidden /> verify: {f}
                      </Badge>
                    </li>
                  ))}
                </ul>
                <p className="text-[11px] text-slate-500">Flags are questions to ask, not a penalty on the score.</p>
              </section>
            )}

            <section className="space-y-2" aria-labelledby={`${titleId}-text`}>
              <div className="flex items-center justify-between gap-2">
                <h3 id={`${titleId}-text`} className="text-sm font-semibold text-white">
                  Resume text
                </h3>
                {detail && (
                  <Button size="sm" variant="ghost" aria-expanded={showText} onClick={() => setShowText((v) => !v)}>
                    {showText ? <EyeOff aria-hidden /> : <Eye aria-hidden />}
                    {showText ? "Hide" : "Show"}
                  </Button>
                )}
              </div>
              {error && (
                <p role="alert" className="text-sm text-rose-400">
                  {error}
                </p>
              )}
              {!detail && !error && <Skeleton className="h-40 w-full" />}
              {detail && !showText && (
                <p className="text-xs text-slate-500">
                  {hidden ? "Hidden in blind mode because it may reveal the name. " : ""}
                  {detail.resume.file_name}, {detail.resume_text.length.toLocaleString()} characters.
                </p>
              )}
              {detail && showText && (
                <pre className="max-h-96 overflow-auto whitespace-pre-wrap rounded-md border border-slate-800 bg-slate-950/70 p-3 font-mono text-xs leading-relaxed text-slate-300">
                  {detail.resume_text}
                </pre>
              )}
            </section>
          </div>
        </div>
      )}
    </dialog>
  );
}

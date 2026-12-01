import {
  ArrowLeft,
  ChevronDown,
  CircleCheck,
  CircleDashed,
  CircleX,
  ClipboardCheck,
  Download,
  FileDown,
  FileText,
  GitMerge,
  Lightbulb,
  Info,
  Mail,
  Printer,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Trash2,
  TriangleAlert,
  X,
} from "lucide-react";
import { lazy, Suspense, useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { AtsBreakdown } from "@/components/AtsBreakdown";
import { CategoryScorecard } from "@/components/CategoryScorecard";
import { CheckIn } from "@/components/CheckIn";
import { CoverLetterDialog } from "@/components/CoverLetter";
import { CredibilityPanel, ListedAfterNo } from "@/components/CredibilityPanel";
import { EvidenceMap, type EvidenceFocus } from "@/components/EvidenceMap";
import { ExperienceMatchPanel } from "@/components/ExperienceMatchPanel";
import { InterviewPrep } from "@/components/InterviewPrep";
import { EmptyState, PageHeader } from "@/components/Layout";
import { LiftPlan } from "@/components/LiftPlan";
import { NextActionCard } from "@/components/NextActionCard";
import { ProgressCard } from "@/components/Progress";
import { ScanLockedNote, useCanScan } from "@/components/resume/access";
import { ReportResumeSections } from "@/components/resume/ReportSections";
import { ResumeHealth } from "@/components/ResumeHealth";
import { ScoreSummary } from "@/components/ScoreSummary";
import { SkillsMatchChart } from "@/components/SkillsMatchChart";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, Progress, Skeleton } from "@/components/ui/primitives";
import { Tabs } from "@/components/ui/tabs";
import { ApiError, errorMessage } from "@/lib/api";
import { bulletCount, checkinCards, checkinDelta } from "@/lib/checkin";
import { bridgeEdit, resumeLines, viewsOf } from "@/lib/evidence";
import { exportChangesTxt, exportDoc, exportPdf, exportResumeDocx, exportResumeTxt, exportTxt } from "@/lib/export";
import type {
  Audit,
  AuditVersion,
  Bridge,
  EditSource,
  JdTerm,
  Metrics,
  Recommendation,
  ResumeEdit,
  SkillAnswer,
  TermStatus,
} from "@/lib/types";
import { cn, formatDate, scoreTone, statusLabel, toneHex, toneText } from "@/lib/utils";
import { useAudits } from "@/store/audits";
import { useAuth } from "@/store/auth";

// The charts library is most of this page's JavaScript and its charts sit below the fold, so it loads after the
// page has rendered.
const charts = () => import("@/components/charts");
const VersionTrend = lazy(() => charts().then((m) => ({ default: m.VersionTrend })));
const CompetencyRadar = lazy(() => charts().then((m) => ({ default: m.CompetencyRadar })));
const CompetencyBars = lazy(() => charts().then((m) => ({ default: m.CompetencyBars })));

const STATUS_STYLE: Record<TermStatus, { icon: typeof CircleCheck; tone: "good" | "fair" | "poor"; text: string }> = {
  exact: { icon: CircleCheck, tone: "good", text: "text-emerald-400" },
  implicit: { icon: CircleDashed, tone: "fair", text: "text-amber-400" },
  missing: { icon: CircleX, tone: "poor", text: "text-rose-400" },
};

const REC_STYLE: Record<Recommendation["kind"], string> = {
  terminology: "border-amber-800/70 bg-amber-950/30",
  modernize: "border-cyan-800/70 bg-cyan-950/30",
  missing: "border-rose-800/70 bg-rose-950/30",
  seniority: "border-indigo-800/70 bg-indigo-950/30",
  domain: "border-rose-800/70 bg-rose-950/30",
  impact: "border-indigo-800/70 bg-indigo-950/30",
};

const FIT_TONE = { same: "good", adjacent: "fair", different: "poor" } as const;

// What made a version, shown in its history row.
const CAUSE: Record<EditSource, string> = { checkin: "Check-in", bridge: "Bridge", truthguard: "Truth Guard" };

// Requirement-based engines (Claude or the local semantic engine) share one report layout.
const isAi = (m: Metrics) => m.engine === "ai" || m.engine === "semantic";

function EngineNotice({ m, isLatest, onRescan, busy, canScan }: { m: Metrics; isLatest: boolean; onRescan: () => void; busy: boolean; canScan: boolean }) {
  const rescan = isLatest && (
    <Button variant="secondary" size="sm" onClick={onRescan} loading={busy} disabled={!canScan}>
      {!busy && <RefreshCw aria-hidden />}
      Re-scan
    </Button>
  );
  if (isAi(m) && m.domain) {
    const d = m.domain;
    return (
      <Card className="flex flex-col gap-4 p-5 lg:flex-row lg:items-center lg:justify-between">
        <div className="space-y-2">
          <p className="flex flex-wrap items-center gap-2 text-sm text-slate-300">
            <Sparkles className="size-4 text-indigo-300" aria-hidden />
            {m.engine === "semantic" ? (
              <>
                Analysed locally (open-source engine, no AI cost) · {m.jd_term_count} {m.jd_term_count === 1 ? "requirement" : "requirements"} · every match shows the
                resume line it came from
              </>
            ) : (
              <>
                Analysed by Claude <span className="font-mono text-xs text-slate-400">({m.model})</span> · {m.jd_term_count}{" "}
                requirements · every match checked against a quote from the resume
              </>
            )}
            {!!m.evidence_rejected && <Badge tone="fair">{m.evidence_rejected} unverified claims discarded</Badge>}
          </p>
          {m.ai_error && (
            <p className="flex items-start gap-2 text-sm text-amber-200">
              <TriangleAlert className="mt-0.5 size-4 shrink-0 text-amber-300" aria-hidden />
              Claude was unavailable ({m.ai_error}), so the local engine was used.
            </p>
          )}
          <p className="text-sm text-slate-200">
            <span className="text-slate-400">Job field:</span> {d.jd_domain} <span className="text-slate-500">·</span>{" "}
            <span className="text-slate-400">Candidate field:</span> {d.resume_domain}{" "}
            <Badge tone={FIT_TONE[d.fit]}>Domain fit: {d.fit}</Badge>
          </p>
          <p className="text-sm text-slate-400">
            {d.reason}{" "}
            {d.explanation ?? (d.fit !== "same" && `Overall score is capped at ${d.cap}% for a ${d.fit}-field match.`)}
          </p>
        </div>
        {rescan}
      </Card>
    );
  }
  const warning = m.ai_error
    ? `The preferred scan engine failed (${m.ai_error}), so the rule engine was used. Re-scan to try again.`
    : m.low_confidence
      ? `Only ${m.jd_term_count} ${m.jd_term_count === 1 ? "technology" : "technologies"} in this job description ${m.jd_term_count === 1 ? "is" : "are"} in the tech dictionary, so this score is not reliable. Re-scan to use the requirement-based engine.`
      : null;
  return (
    <Card className={cn("flex flex-wrap items-center justify-between gap-3 p-4", warning && "border-amber-800/70 bg-amber-950/20")}>
      <p className="flex items-start gap-2 text-sm text-slate-300">
        {warning ? <TriangleAlert className="mt-0.5 size-4 shrink-0 text-amber-300" aria-hidden /> : <Info className="mt-0.5 size-4 shrink-0 text-slate-400" aria-hidden />}
        {warning ?? "Scored by the rule engine (technology dictionary, no AI)."}
      </p>
      {rescan}
    </Card>
  );
}

function TermChip({ status, children }: { status: TermStatus; children: ReactNode }) {
  const style = STATUS_STYLE[status];
  return (
    <Badge tone={style.tone}>
      <style.icon className="size-3.5" aria-hidden />
      <span className="sr-only">{statusLabel[status]}: </span>
      {children}
    </Badge>
  );
}

function TermList({ title, terms, render }: { title: string; terms: JdTerm[]; render: (t: JdTerm) => ReactNode }) {
  return (
    <div className="space-y-2">
      <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
        {title} <span className="text-slate-500">({terms.length})</span>
      </h3>
      {terms.length ? (
        <ul className="flex flex-wrap gap-2">
          {terms.map((t) => (
            <li key={t.id}>{render(t)}</li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-slate-500">None</p>
      )}
    </div>
  );
}

function KeywordGaps({ m }: { m: Metrics }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{isAi(m) ? "Requirement gap analysis" : "Keyword gap analysis"}</CardTitle>
        <CardDescription>
          {m.jd_term_count} {isAi(m) ? "requirements extracted from" : "technologies found in"} the job description
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        <TermList
          title="Matched"
          terms={m.matched}
          render={(t) => (
            <TermChip status="exact">
              {t.name}
              {t.via_alias && <span className="font-normal opacity-80">as “{t.found_as}”</span>}
            </TermChip>
          )}
        />
        <TermList
          title={isAi(m) ? "Equivalent or partial" : "Implicit: name these explicitly"}
          terms={m.implicit}
          render={(t) => (
            <TermChip status="implicit">
              {t.name} {t.via_term && <span className="font-normal opacity-80">via {t.via_term}</span>}
            </TermChip>
          )}
        />
        <TermList title="Missing" terms={m.missing} render={(t) => <TermChip status="missing">{t.name}</TermChip>} />
      </CardContent>
    </Card>
  );
}

function Recommendations({ m }: { m: Metrics }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Lightbulb className="size-4 text-amber-300" aria-hidden />
          Recommendations
        </CardTitle>
      </CardHeader>
      <CardContent>
        {m.recommendations.length === 0 ? (
          <p className="text-sm text-slate-400">Nothing to fix. This resume covers the job description.</p>
        ) : (
          <ul className="space-y-3">
            {m.recommendations.map((rec, index) => (
              <li key={index} className={cn("rounded-md border p-3", REC_STYLE[rec.kind])}>
                <p className="text-sm font-semibold text-white">{rec.title}</p>
                <p className="mt-1 text-sm text-slate-300">{rec.detail}</p>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function Seniority({ m }: { m: Metrics }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Leadership and scope signals</CardTitle>
        <CardDescription>Leadership verbs, scale, team size and ownership counted in the resume, against a target for each.</CardDescription>
      </CardHeader>
      <CardContent>
        <ul className="space-y-3">
          {m.seniority_signals.map((signal) => {
            const pct = Math.round((Math.min(signal.count, signal.target) / signal.target) * 100);
            return (
              <li key={signal.label} className="space-y-1.5">
                <div className="flex justify-between gap-2 text-sm">
                  <span className="text-slate-200">{signal.label}</span>
                  <span className="text-slate-400">
                    {signal.count} / {signal.target}
                  </span>
                </div>
                <Progress value={pct} color={toneHex[scoreTone(pct)]} label={`${signal.label} ${signal.count} of ${signal.target}`} />
              </li>
            );
          })}
        </ul>
      </CardContent>
    </Card>
  );
}

function History({ audit, current, onSelect }: { audit: Audit; current: AuditVersion; onSelect: (label: string) => void }) {
  const trend = audit.versions.map((v) => ({ label: v.label, overall: v.metrics.overall, ...viewsOf(v.metrics) }));
  return (
    <Card>
      <CardHeader>
        <CardTitle>Version history</CardTitle>
        <CardDescription>Every version is kept as it was scanned. Earlier versions never change.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {audit.versions.length > 1 && (
          <Suspense fallback={<Skeleton className="h-56" />}>
            <VersionTrend data={trend} />
          </Suspense>
        )}
        <ol className="space-y-2">
          {[...audit.versions].reverse().map((v, i, list) => {
            const previous = list[i + 1];
            const delta = previous ? v.metrics.overall - previous.metrics.overall : 0;
            const selected = v.id === current.id;
            return (
              <li key={v.id}>
                <button
                  type="button"
                  onClick={() => onSelect(v.label)}
                  aria-current={selected || undefined}
                  className={cn(
                    "flex w-full flex-wrap items-center justify-between gap-2 rounded-md border px-3 py-2 text-left text-sm transition-colors " +
                      "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                    selected ? "border-indigo-600 bg-indigo-950/40" : "border-slate-800 hover:bg-slate-800/50",
                  )}
                >
                  <span className="flex min-w-0 items-center gap-3">
                    <span className="font-mono font-semibold text-white">{v.label}</span>
                    {v.changes?.[0] && <Badge tone="indigo">{CAUSE[v.changes[0].source]}</Badge>}
                    <span className="truncate text-slate-400">{v.note}</span>
                  </span>
                  <span className="flex items-center gap-3">
                    {delta !== 0 && (
                      <span className={delta > 0 ? "text-emerald-400" : "text-rose-400"}>
                        {delta > 0 ? "+" : ""}
                        {delta}
                      </span>
                    )}
                    <span className={cn("font-semibold", toneText[scoreTone(v.metrics.overall)])}>{v.metrics.overall}%</span>
                    <span className="hidden text-xs text-slate-500 sm:inline">{formatDate(v.created_at, true)}</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
      </CardContent>
    </Card>
  );
}

/** The report and resume downloads behind one button, so the header stays readable. */
function ExportMenu({ items }: { items: { label: string; icon: typeof Download; run: () => void }[] }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !ref.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);
  return (
    <div ref={ref} className="relative">
      <Button variant="secondary" size="sm" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Download aria-hidden />
        Export
        <ChevronDown aria-hidden />
      </Button>
      {open && (
        <div role="menu" className="absolute right-0 z-30 mt-1 w-64 overflow-hidden rounded-md border border-slate-700 bg-slate-900 py-1 shadow-xl">
          {items.map((item) => (
            <button
              key={item.label}
              type="button"
              role="menuitem"
              className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm text-slate-200 hover:bg-slate-800 focus-visible:bg-slate-800 focus-visible:outline-none"
              onClick={() => {
                setOpen(false);
                item.run();
              }}
            >
              <item.icon className="size-4 text-slate-400" aria-hidden />
              {item.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

/** Jump links to the report's sections; stays just under the site's sticky navbar (h-16) while scrolling. */
function SectionNav({ sections }: { sections: { id: string; label: string }[] }) {
  return (
    <nav
      aria-label="Report sections"
      className="no-print sticky top-[4.5rem] z-20 -mx-1 flex gap-1 overflow-x-auto rounded-lg border border-slate-800 bg-slate-950/90 p-1 backdrop-blur"
    >
      {sections.map((s) => (
        <a
          key={s.id}
          href={`#${s.id}`}
          onClick={(e) => {
            e.preventDefault();
            document.getElementById(s.id)?.scrollIntoView({ behavior: "smooth", block: "start" });
          }}
          className="shrink-0 rounded-md px-3 py-1.5 text-sm font-medium text-slate-300 hover:bg-slate-800 hover:text-white"
        >
          {s.label}
        </a>
      ))}
    </nav>
  );
}

function MergeDialog({
  open,
  onClose,
  onConfirm,
  missing,
  busy,
  nextLabel,
}: {
  open: boolean;
  onClose: () => void;
  onConfirm: () => void;
  missing: JdTerm[];
  busy: boolean;
  nextLabel: string;
}) {
  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={`Add missing keywords into ${nextLabel}`}
      description="Appends the missing technologies to your resume, rescans it, and saves the result as a new version."
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={onConfirm} loading={busy}>
            <GitMerge aria-hidden />
            Merge and rescan
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <ul className="flex flex-wrap gap-2" aria-label="Keywords to add">
          {missing.map((t) => (
            <li key={t.id}>
              <TermChip status="missing">{t.merge_term ?? t.name}</TermChip>
            </li>
          ))}
        </ul>
        <p className="flex gap-2 rounded-md border border-amber-800/70 bg-amber-950/30 p-3 text-sm text-amber-100">
          <TriangleAlert className="mt-0.5 size-4 shrink-0 text-amber-300" aria-hidden />
          Recruiters and interviewers will ask about every skill listed. Before you send the resume, remove anything you
          haven't actually used.
        </p>
      </div>
    </Dialog>
  );
}

export default function Report() {
  const { id } = useParams();
  const auditId = Number(id);
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const user = useAuth((s) => s.user);
  const canScan = useCanScan();
  const { byId, loadAudit, autoMerge, rescan, applyEdits, saveAnswers, deleteAudit } = useAudits();
  const audit = byId[auditId];
  const [notFound, setNotFound] = useState(false);
  const [mergeOpen, setMergeOpen] = useState(false);
  // Open with the requirement to ask about first ("" for the usual order), or null when closed.
  const [checkinFirst, setCheckinFirst] = useState<string | null>(null);
  // The latest Check-in's score change, shown on the version it made.
  const [checkinResult, setCheckinResult] = useState<{ label: string; text: string } | null>(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [letterOpen, setLetterOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [riskOnly, setRiskOnly] = useState(false);
  const [focus, setFocus] = useState<EvidenceFocus | null>(null);
  const [categoryView, setCategoryView] = useState<"category" | "skill">("category");

  useEffect(() => {
    if (!Number.isInteger(auditId)) {
      setNotFound(true);
      return;
    }
    loadAudit(auditId).catch((error) => {
      if (error instanceof ApiError && error.status === 404) setNotFound(true);
      else toast.error(errorMessage(error));
    });
  }, [auditId, loadAudit]);

  // A link like /audits/7#evidence-map lands on that section once the report has rendered.
  const loaded = !!audit;
  useEffect(() => {
    const hash = window.location.hash.slice(1);
    if (loaded && hash) requestAnimationFrame(() => document.getElementById(hash)?.scrollIntoView({ block: "start" }));
  }, [loaded]);

  if (notFound) {
    return (
      <EmptyState
        icon={<FileText />}
        title="Audit not found"
        body="It may have been deleted, or it belongs to another account."
        action={
          <Link to="/dashboard" className={buttonVariants()}>
            Back to Application Hub
          </Link>
        }
      />
    );
  }

  if (!audit) {
    return (
      <div className="space-y-4" aria-busy="true" aria-label="Loading report">
        <Skeleton className="h-12 w-2/3" />
        <div className="grid gap-4 md:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-40" />
          ))}
        </div>
        <Skeleton className="h-80" />
      </div>
    );
  }

  const latest = audit.versions[audit.versions.length - 1]!;
  const version = audit.versions.find((v) => v.label === params.get("v")) ?? latest;
  const previous = audit.versions[audit.versions.indexOf(version) - 1];
  const m = version.metrics;
  // Set when the audit was scanned from a resume built in the resume builder.
  const resumeId = audit.resume_id ?? null;
  const isLatest = version.id === latest.id;
  const genuineGaps = new Set(audit.answers.filter((a) => a.answer === "no").map((a) => a.requirement_id));
  // Auto-Merge never lists a skill the user told Check-in they haven't done (the API skips them too).
  const mergeable = m.missing.filter((t) => t.mergeable !== false && !genuineGaps.has(t.id));
  const roles = m.resume_map?.roles ?? [];
  const cards = isLatest && roles.length ? checkinCards(m, audit.answers, checkinFirst || undefined) : [];
  const versionLines = resumeLines(version.resume_text);
  // The owner, or an admin (admins have full access to every user's audits).
  const isOwner = user?.id === audit.owner_id;
  const canDelete = isOwner || user?.role === "admin";
  const nextLabel = `v1.${audit.versions.length}`;
  const selectVersion = (label: string) => setParams(label === latest.label ? {} : { v: label }, { replace: true });

  // A report edit is also made to the linked saved resume; the API says when part of it couldn't be placed there.
  const warnIfResumeNotUpdated = (updated: Audit) => {
    if (updated.resume_updated === false)
      toast.warning("Your saved resume in the resume builder wasn't updated for this change. Make it there too before you send that resume.", {
        id: "resume-not-updated",
      });
  };

  const runMerge = async () => {
    setBusy(true);
    try {
      const { audit: updated, added } = await autoMerge(audit.id);
      const newest = updated.versions[updated.versions.length - 1]!;
      const keywords = added.length === 1 ? "1 keyword" : `${added.length} keywords`;
      toast.success(`${newest.label} saved: added ${keywords}, ${m.overall}% → ${newest.metrics.overall}%`);
      warnIfResumeNotUpdated(updated);
      setMergeOpen(false);
      setParams({}, { replace: true });
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const runRescan = async () => {
    setBusy(true);
    try {
      const updated = await rescan(audit.id);
      const newest = updated.versions[updated.versions.length - 1]!;
      // Nothing changed since the latest version: the API says so and makes no new version.
      if (updated.notice) toast.info(updated.notice);
      else toast.success(`${newest.label} saved: ${m.overall}% → ${newest.metrics.overall}%`);
      setParams({}, { replace: true });
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const runBridges = async (bridges: Bridge[]) => {
    setBusy(true);
    try {
      const updated = await applyEdits(audit.id, bridges.map(bridgeEdit), "bridge");
      const newest = updated.versions[updated.versions.length - 1]!;
      const lines = bridges.length === 1 ? "1 line" : `${bridges.length} lines`;
      toast.success(`${newest.label} saved: reworded ${lines}, ATS ${viewsOf(m).ats} → ${viewsOf(newest.metrics).ats}`);
      warnIfResumeNotUpdated(updated);
      setParams({}, { replace: true });
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const runRemove = async (edit: ResumeEdit) => {
    setBusy(true);
    try {
      const updated = await applyEdits(audit.id, [edit], "truthguard");
      const newest = updated.versions[updated.versions.length - 1]!;
      toast.success(`${newest.label} saved: ${edit.text ? `removed the skill from line ${edit.line + 1}` : `deleted line ${edit.line + 1}`}`);
      warnIfResumeNotUpdated(updated);
      setParams({}, { replace: true });
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const runCheckin = async (answers: SkillAnswer[], edits: ResumeEdit[]) => {
    setBusy(true);
    try {
      await saveAnswers(audit.id, answers);
      if (edits.length) {
        const updated = await applyEdits(audit.id, edits, "checkin");
        const newest = updated.versions[updated.versions.length - 1]!;
        const text = checkinDelta(m, newest.metrics, edits.map((e) => e.requirement_id!));
        setCheckinResult({ label: newest.label, text });
        const added = bulletCount(edits);
        toast.success(`${newest.label} saved: added ${added === 1 ? "1 bullet" : `${added} bullets`}`);
        warnIfResumeNotUpdated(updated);
        setParams({}, { replace: true });
      } else {
        toast.success(answers.length === 1 ? "Answer saved" : `${answers.length} answers saved`);
      }
      setCheckinFirst(null);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const runDelete = async () => {
    setBusy(true);
    try {
      await deleteAudit(audit.id);
      toast.success("Audit deleted");
      navigate(isOwner ? "/dashboard" : `/admin/users/${audit.owner_id}`);
    } catch (error) {
      toast.error(errorMessage(error));
      setBusy(false);
    }
  };

  const showInMap = (target: EvidenceFocus) => {
    setFocus(target);
    document.getElementById("evidence-map")?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const pdf = () => {
    if (!exportPdf(audit, version)) toast.error("Allow pop-ups for this site to open the print view");
  };

  return (
    <div className="space-y-6">
      <Link
        to={isOwner ? "/dashboard" : `/admin/users/${audit.owner_id}`}
        className="no-print inline-flex items-center gap-1 text-sm text-slate-400 hover:text-white"
      >
        <ArrowLeft className="size-4" aria-hidden />
        {isOwner ? "Application Hub" : `${audit.owner_name}'s dashboard`}
      </Link>
      {!isOwner && (
        <p role="note" className="no-print flex items-center gap-2 rounded-md border border-indigo-800 bg-indigo-950/40 px-3 py-2 text-sm text-indigo-100">
          <ShieldCheck className="size-4 shrink-0 text-indigo-300" aria-hidden />
          You are viewing {audit.owner_name}'s audit as an administrator. Changes you make here are saved to their account.
        </p>
      )}
      <PageHeader
        title={`Audit report: ${audit.title}`}
        description={`${audit.owner_name} · ${version.label}, ${version.note} · ${formatDate(version.created_at, true)} · scanned in ${m.duration_ms} ms`}
        actions={
          <>
            <ExportMenu
              items={[
                { label: "Report as PDF", icon: Printer, run: pdf },
                { label: "Report as Word", icon: FileText, run: () => exportDoc(audit, version) },
                { label: "Report as text", icon: FileDown, run: () => exportTxt(audit, version) },
                {
                  label: isLatest ? "Tailored resume (ATS-safe .docx)" : `Resume ${version.label} (ATS-safe .docx)`,
                  icon: Download,
                  run: () => exportResumeDocx(audit, version),
                },
                { label: `Resume ${version.label} as text`, icon: Download, run: () => exportResumeTxt(audit, version) },
                ...(version.id !== audit.versions[0]!.id
                  ? [{ label: "Changes vs original (.txt)", icon: FileDown, run: () => exportChangesTxt(audit, version) }]
                  : []),
                { label: "Cover letter draft", icon: Mail, run: () => setLetterOpen(true) },
              ]}
            />
            {canDelete && (
              <Button variant="ghost" size="sm" aria-label="Delete audit" onClick={() => setDeleteOpen(true)}>
                <Trash2 aria-hidden />
              </Button>
            )}
          </>
        }
      />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs
          label="Version"
          value={version.label}
          onChange={selectVersion}
          items={audit.versions.map((v) => ({ value: v.label, label: v.label }))}
        />
        {isLatest ? (
          <div className="flex flex-wrap gap-2">
            <Button
              onClick={() => setCheckinFirst("")}
              disabled={cards.length === 0 || !canScan}
              title={
                roles.length
                  ? "Skill Check-in: answer \"Have you done this?\" and add a bullet in your own words"
                  : "Skill Check-in adds each bullet under a dated role, and this scan found none"
              }
            >
              <ClipboardCheck aria-hidden />
              {cards.length ? `Add proof for ${cards.length} ${cards.length === 1 ? "gap" : "gaps"}` : "No gaps to add proof for"}
            </Button>
            <Button
              variant="secondary"
              onClick={() => setMergeOpen(true)}
              disabled={mergeable.length === 0 || !canScan}
              title={mergeable.length ? "Auto-Merge: append the missing keywords and rescan" : "Auto-Merge: nothing a keyword can fix"}
            >
              <GitMerge aria-hidden />
              {mergeable.length
                ? `Add ${mergeable.length} missing ${mergeable.length === 1 ? "keyword" : "keywords"}`
                : "No missing keywords"}
            </Button>
            {!canScan && <ScanLockedNote className="basis-full text-right text-sm text-slate-400 [&_a]:font-semibold [&_a]:text-indigo-300" />}
          </div>
        ) : (
          <p className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-300">
            Viewing {version.label}.{" "}
            <button type="button" className="font-semibold text-indigo-300 hover:underline" onClick={() => selectVersion(latest.label)}>
              Go to latest ({latest.label})
            </button>
          </p>
        )}
      </div>

      <SectionNav
        sections={[
          { id: "summary", label: "Summary" },
          ...(m.experience ? [{ id: "years", label: "Years" }] : []),
          { id: "categories", label: "Categories" },
          { id: "evidence-map", label: "Evidence map" },
          { id: "insights", label: m.credibility ? "Recommendations & credibility" : "Recommendations" },
          { id: "health", label: "Resume health" },
          ...(m.interview ? [{ id: "interview", label: "Interview prep" }] : []),
          { id: "history", label: "History" },
          ...(resumeId ? [{ id: "review", label: "Resume review" }, { id: "template", label: "Template & PDF" }] : []),
        ]}
      />

      {checkinResult?.label === version.label && (
        <Card className="flex items-center justify-between gap-3 border-emerald-800/70 bg-emerald-950/20 p-4" role="status">
          <p className="flex items-center gap-2 text-sm text-emerald-100">
            <ClipboardCheck className="size-4 shrink-0 text-emerald-300" aria-hidden />
            Check-in saved {checkinResult.label}: {checkinResult.text}
          </p>
          <Button variant="ghost" size="icon" aria-label="Dismiss" onClick={() => setCheckinResult(null)}>
            <X aria-hidden />
          </Button>
        </Card>
      )}

      <section id="summary" aria-label="Summary" className="space-y-4">
        <ScoreSummary
          version={version}
          first={audit.versions[0]}
          riskOnly={riskOnly}
          onRiskOnlyChange={(on) => {
            setRiskOnly(on);
            if (on) document.getElementById("evidence-map")?.scrollIntoView({ behavior: "smooth", block: "start" });
          }}
        />
        {isLatest && (
          <NextActionCard
            cards={cards}
            mergeableCount={mergeable.length}
            onCheckin={(first) => setCheckinFirst(first)}
            onMerge={() => setMergeOpen(true)}
            busy={busy || !canScan}
          />
        )}
        {m.experience && (
          <div id="years" className="scroll-mt-32">
            <ExperienceMatchPanel experience={m.experience} />
          </div>
        )}
        <AtsBreakdown ats={m.ats} />
        <EngineNotice m={m} isLatest={isLatest} onRescan={runRescan} busy={busy} canScan={canScan} />
      </section>

      {m.lift && (
        <section id="lift" aria-label="Path to 85%">
          <LiftPlan
            m={m}
            saidNo={genuineGaps}
            checkinIds={new Set(cards.map((c) => c.id))}
            onCheckIn={cards.length && canScan ? setCheckinFirst : undefined}
            resumeId={resumeId}
            onShowEvidence={(requirement) => showInMap({ requirement })}
          />
        </section>
      )}

      {isLatest && m.credibility && (
        <ListedAfterNo credibility={m.credibility} saidNo={genuineGaps} lines={versionLines} onRemove={runRemove} busy={busy} />
      )}

      {previous && <ProgressCard key={version.id} version={version} earlier={audit.versions.slice(0, audit.versions.indexOf(version))} />}

      <section id="categories" aria-label="Categories" className="space-y-6">
        {/* The scorecard already lists matched and missing terms per category, so the separate gap card is
            shown only for versions saved before it, next to the old competency profile. */}
        {m.categories?.length ? (
          <div className="space-y-3">
            <Tabs
              label="Match view"
              value={categoryView}
              onChange={setCategoryView}
              items={[
                { value: "category", label: <span title="Category Scorecard">By category</span> },
                { value: "skill", label: <span title="Skills match chart">By skill</span> },
              ]}
            />
            <div role="tabpanel">{categoryView === "category" ? <CategoryScorecard m={m} /> : <SkillsMatchChart m={m} />}</div>
          </div>
        ) : (
          <>
            <SkillsMatchChart m={m} />
            <div className="grid gap-6 lg:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Competency profile</CardTitle>
                  <CardDescription>Score per technology area the job description asks for</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  {m.competencies.length === 0 ? (
                    <p className="text-sm text-slate-400">The job description doesn't name any technology the engine knows.</p>
                  ) : (
                    <Suspense fallback={<Skeleton className="h-72" />}>
                      <CompetencyRadar data={m.competencies} />
                      <CompetencyBars data={m.competencies} />
                    </Suspense>
                  )}
                </CardContent>
              </Card>
              <KeywordGaps m={m} />
            </div>
          </>
        )}
      </section>

      <EvidenceMap
        version={version}
        previous={previous}
        riskOnly={riskOnly}
        onRiskOnlyChange={setRiskOnly}
        focus={focus}
        onBridge={isLatest ? runBridges : undefined}
        bridgeBusy={busy}
        genuineGaps={genuineGaps}
      />

      <section id="insights" aria-label="Recommendations" className="grid gap-6 lg:grid-cols-2">
        <Recommendations m={m} />
        {m.credibility ? (
          <CredibilityPanel
            credibility={m.credibility}
            onShow={showInMap}
            onBackUp={cards.length ? setCheckinFirst : undefined}
            onRemove={isLatest ? runRemove : undefined}
            lines={versionLines}
            busy={busy}
          />
        ) : (
          <Seniority m={m} />
        )}
      </section>

      <section id="health" aria-label="Resume health">
        <ResumeHealth m={m} />
      </section>

      {m.interview && (
        <section id="interview" aria-label="Interview prep">
          <InterviewPrep m={m} />
        </section>
      )}

      {/* min-w-0: a grid item is as wide as its content by default, which pushed this row 12px past a phone screen. */}
      <section
        id="history"
        aria-label="History"
        className={cn("grid grid-cols-1 gap-6 [&>*]:min-w-0", m.credibility && "lg:grid-cols-[2fr_3fr]")}
      >
        {m.credibility && <Seniority m={m} />}
        <History audit={audit} current={version} onSelect={selectVersion} />
      </section>

      {resumeId && <ReportResumeSections resumeId={resumeId} jdText={version.jd_text} jdTitle={audit.title} />}

      {checkinFirst !== null && cards.length > 0 && (
        <CheckIn
          cards={cards}
          roles={roles}
          lines={resumeLines(latest.resume_text)}
          skillsLines={latest.metrics.resume_map?.skills_lines}
          onApply={runCheckin}
          onClose={() => setCheckinFirst(null)}
          busy={busy}
        />
      )}
      {letterOpen && <CoverLetterDialog audit={audit} version={version} onClose={() => setLetterOpen(false)} />}
      <MergeDialog
        open={mergeOpen}
        onClose={() => setMergeOpen(false)}
        onConfirm={runMerge}
        missing={mergeable}
        busy={busy}
        nextLabel={nextLabel}
      />
      <Dialog
        open={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        title="Delete this audit?"
        description={`${audit.versions.length === 1 ? "The only version" : `All ${audit.versions.length} versions`} of "${audit.title}" will be removed. This can't be undone.`}
        footer={
          <>
            <Button variant="ghost" onClick={() => setDeleteOpen(false)}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={runDelete} loading={busy}>
              Delete audit
            </Button>
          </>
        }
      />
    </div>
  );
}

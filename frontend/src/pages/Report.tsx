import {
  ArrowLeft,
  CalendarDays,
  ChevronDown,
  CircleCheck,
  CircleDashed,
  CircleX,
  ClipboardCheck,
  Download,
  FileDown,
  FileText,
  GitMerge,
  History as HistoryIcon,
  Info,
  Lightbulb,
  ListChecks,
  Mail,
  Printer,
  Radar as RadarIcon,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Trash2,
  TriangleAlert,
  UserRound,
  UsersRound,
  X,
} from "lucide-react";
import { lazy, Suspense, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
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
import { EmptyState } from "@/components/Layout";
import { LiftPlan } from "@/components/LiftPlan";
import { NextActionCard } from "@/components/NextActionCard";
import { ProgressCard } from "@/components/Progress";
import { Eyebrow, ScoreMeter, SectionHeader } from "@/components/ReportCard";
import { JumpLinks, SectionPills, useActiveSection } from "@/components/ReportNav";
import { ScanLockedNote, useCanScan } from "@/components/resume/access";
import { ReportResumeSections } from "@/components/resume/ReportSections";
import { ResumeHealth } from "@/components/ResumeHealth";
import { ScoreGauge } from "@/components/ScoreGauge";
import { chipTone, ScoreSummary } from "@/components/ScoreSummary";
import { SkillsMatchChart } from "@/components/SkillsMatchChart";
import { Button, buttonVariants, focusRing } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { IconAction } from "@/components/ui/icon-action";
import { popoverPanel } from "@/components/ui/page";
import { Badge, Card, CardContent, Skeleton, StatusChip } from "@/components/ui/primitives";
import { Tabs } from "@/components/ui/tabs";
import { ApiError, errorMessage } from "@/lib/api";
import { bulletCount, checkinCards, checkinDelta } from "@/lib/checkin";
import { bridgeEdit, resumeLines, viewsOf } from "@/lib/evidence";
import { exportChangesTxt, exportDoc, exportPdf, exportResumeDocx, exportResumeTxt, exportTxt } from "@/lib/export";
import type { ReportSection } from "@/lib/reportNav";
import { pastelCallout, toneInk, type Pastel } from "@/lib/reportTone";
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
import { cn, formatDate, scoreTone, statusLabel, toneLabel } from "@/lib/utils";
import { useAudits } from "@/store/audits";
import { useAuth } from "@/store/auth";

// The charts library is most of this page's JavaScript and its charts sit below the fold, so it loads after the
// page has rendered.
const charts = () => import("@/components/charts");
const VersionTrend = lazy(() => charts().then((m) => ({ default: m.VersionTrend })));
const CompetencyRadar = lazy(() => charts().then((m) => ({ default: m.CompetencyRadar })));
const CompetencyBars = lazy(() => charts().then((m) => ({ default: m.CompetencyBars })));

const STATUS_STYLE: Record<TermStatus, { icon: typeof CircleCheck; tone: "good" | "fair" | "poor" }> = {
  exact: { icon: CircleCheck, tone: "good" },
  implicit: { icon: CircleDashed, tone: "fair" },
  missing: { icon: CircleX, tone: "poor" },
};

const REC_TONE: Record<Recommendation["kind"], Pastel> = {
  terminology: "butter",
  modernize: "sky",
  missing: "rose",
  seniority: "lavender",
  domain: "rose",
  impact: "lavender",
};

const FIT_TONE = { same: "good", adjacent: "fair", different: "poor" } as const;

// What made a version, shown in its history row.
const CAUSE: Record<EditSource, string> = { checkin: "Check-in", bridge: "Bridge", truthguard: "Truth Guard" };

// Requirement-based engines (Claude or the local semantic engine) share one report layout.
const isAi = (m: Metrics) => m.engine === "ai" || m.engine === "semantic";

/** The report's sections in page order, as the rail's jump links and the phone pills list them. */
function reportSections(m: Metrics, resumeId: number | null): ReportSection[] {
  return [
    { id: "summary", label: "Summary" },
    ...(m.lift ? [{ id: "lift", label: `Path to ${m.lift.target}%` }] : []),
    ...(m.experience ? [{ id: "years", label: "Years" }] : []),
    ...(m.ats?.parts.length ? [{ id: "ats", label: "ATS breakdown" }] : []),
    { id: "categories", label: "Categories" },
    { id: "evidence-map", label: "Evidence map" },
    { id: "insights", label: m.credibility ? "Recommendations & credibility" : "Recommendations" },
    ...(m.health ? [{ id: "health", label: "Resume health" }] : []),
    ...(m.interview ? [{ id: "interview", label: "Interview prep" }] : []),
    { id: "history", label: "History" },
    ...(resumeId ? [{ id: "review", label: "Resume review" }, { id: "template", label: "Template & PDF" }] : []),
  ];
}

/** How the scan was made, and anything that weakens it; a quiet strip under the score. */
function EngineNotice({ m }: { m: Metrics }) {
  if (isAi(m) && m.domain) {
    const d = m.domain;
    return (
      <div className={cn("space-y-2 rounded-lg border p-4 text-sm", pastelCallout.sky)}>
        <p className="flex flex-wrap items-center gap-2 text-fg">
          <Sparkles className="size-4 text-pastel-sky-ink" aria-hidden />
          {m.engine === "semantic" ? (
            <>
              Analysed locally (open-source engine) · {m.jd_term_count} {m.jd_term_count === 1 ? "requirement" : "requirements"} · every match shows the resume
              line it came from
              {!!m.second_look?.checked && ` · Claude took a second look at ${m.second_look.checked} unclear ${m.second_look.checked === 1 ? "line" : "lines"}`}
            </>
          ) : (
            <>
              Analysed by Claude <span className="font-mono text-xs text-muted">({m.model})</span> · {m.jd_term_count} requirements · every match checked
              against a quote from the resume
            </>
          )}
          {!!m.evidence_rejected && <Badge tone="fair">{m.evidence_rejected} unverified claims discarded</Badge>}
        </p>
        {m.ai_error && (
          <p className="flex items-start gap-2 text-warning-fg">
            <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
            Claude was unavailable ({m.ai_error}), so the local engine was used.
          </p>
        )}
        <p className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-body">
          <span className="text-muted">Job field:</span> {d.jd_domain} <span className="text-muted">·</span>
          <span className="text-muted">Candidate field:</span> {d.resume_domain} <Badge tone={FIT_TONE[d.fit]}>Domain fit: {d.fit}</Badge>
        </p>
        <p className="text-muted">
          {d.reason} {d.explanation ?? (d.fit !== "same" && `Overall score is capped at ${d.cap}% for a ${d.fit}-field match.`)}
        </p>
      </div>
    );
  }
  const warning = m.ai_error
    ? `The preferred scan engine failed (${m.ai_error}), so the rule engine was used. Re-scan to try again.`
    : m.low_confidence
      ? `Only ${m.jd_term_count} ${m.jd_term_count === 1 ? "technology" : "technologies"} in this job description ${m.jd_term_count === 1 ? "is" : "are"} in the tech dictionary, so this score is not reliable. Re-scan to use the requirement-based engine.`
      : null;
  return (
    <p className={cn("flex items-start gap-2 rounded-lg border p-4 text-sm", warning ? pastelCallout.butter : "border-line bg-surface text-body")}>
      {warning ? <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden /> : <Info className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden />}
      <span className={warning ? "text-fg" : undefined}>{warning ?? "Scored by the rule engine (technology dictionary, no AI)."}</span>
    </p>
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
      <Eyebrow>
        {title} <span className="font-normal">({terms.length})</span>
      </Eyebrow>
      {terms.length ? (
        <ul className="flex flex-wrap gap-2">
          {terms.map((t) => (
            <li key={t.id}>{render(t)}</li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted">None</p>
      )}
    </div>
  );
}

function KeywordGaps({ m }: { m: Metrics }) {
  return (
    <Card>
      <SectionHeader
        icon={<ListChecks />}
        tone="sky"
        title={isAi(m) ? "Requirement gap analysis" : "Keyword gap analysis"}
        description={`${m.jd_term_count} ${isAi(m) ? "requirements extracted from" : "technologies found in"} the job description`}
      />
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
        <TermList title="Missing" terms={m.missing.filter((t) => !t.listed)} render={(t) => <TermChip status="missing">{t.name}</TermChip>} />
        {m.missing.some((t) => t.listed) && (
          <TermList
            title="Listed, no proof in a role"
            terms={m.missing.filter((t) => t.listed)}
            render={(t) => <TermChip status="missing">{t.name}</TermChip>}
          />
        )}
      </CardContent>
    </Card>
  );
}

function Recommendations({ m }: { m: Metrics }) {
  return (
    <Card>
      <SectionHeader icon={<Lightbulb />} tone="butter" title="Recommendations" description="What to change first, from this scan." />
      <CardContent>
        {m.recommendations.length === 0 ? (
          <p className="text-sm text-muted">Nothing to fix. This resume covers the job description.</p>
        ) : (
          <ul className="space-y-2.5">
            {m.recommendations.map((rec, index) => (
              <li key={index} className={cn("rounded-lg border p-3.5", pastelCallout[REC_TONE[rec.kind]])}>
                <p className="text-sm font-semibold">{rec.title}</p>
                <p className="mt-1 text-sm text-fg">{rec.detail}</p>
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
      <SectionHeader
        icon={<UsersRound />}
        tone="lavender"
        title="Leadership and scope signals"
        description="Leadership verbs, scale, team size and ownership counted in the resume, against a target for each."
      />
      <CardContent>
        <ul className="grid gap-x-8 gap-y-4 md:grid-cols-2">
          {m.seniority_signals.map((signal) => {
            const pct = Math.round((Math.min(signal.count, signal.target) / signal.target) * 100);
            return (
              <li key={signal.label}>
                <ScoreMeter label={signal.label} pct={pct} display={`${signal.count} / ${signal.target}`} />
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
      <SectionHeader
        icon={<HistoryIcon />}
        tone="sky"
        title="Version history"
        description="Every version is kept as it was scanned. Earlier versions never change."
      />
      <CardContent className="space-y-4">
        {audit.versions.length > 1 && (
          <Suspense fallback={<Skeleton className="h-56" />}>
            <VersionTrend data={trend} />
          </Suspense>
        )}
        <ol className="divide-y divide-line overflow-hidden rounded-lg border border-line">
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
                    "flex w-full flex-wrap items-center justify-between gap-2 px-4 py-3 text-left text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary",
                    selected ? "bg-primary-soft" : "hover:bg-subtle",
                  )}
                >
                  <span className="flex min-w-0 items-center gap-3">
                    <span className={cn("font-mono font-semibold", selected ? "text-primary-soft-fg" : "text-fg")}>{v.label}</span>
                    {v.changes?.[0] && <Badge tone="indigo">{CAUSE[v.changes[0].source]}</Badge>}
                    <span className="truncate text-muted">{v.note}</span>
                  </span>
                  <span className="flex items-center gap-3">
                    {delta !== 0 && (
                      <Badge tone={delta > 0 ? "success" : "danger"} className="rounded-full">
                        {delta > 0 ? "+" : ""}
                        {delta}
                      </Badge>
                    )}
                    <span className={cn("font-semibold tabular-nums", toneInk[scoreTone(v.metrics.overall)])}>{v.metrics.overall}%</span>
                    <span className="hidden text-xs text-muted sm:inline">{formatDate(v.created_at, true)}</span>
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

/** The export menu's w-72 in px, plus the page gutter. */
const MENU_WIDTH = 304;

/** The report and resume downloads behind one button, so the header stays readable. */
function ExportMenu({ items }: { items: { label: string; icon: typeof Download; run: () => void }[] }) {
  const [open, setOpen] = useState(false);
  // Where the button row wraps under the title it starts at the left edge, so the menu opens towards the page.
  const [fromLeft, setFromLeft] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const toggle = () => {
    const box = ref.current?.getBoundingClientRect();
    setFromLeft(!!box && box.left + MENU_WIDTH < window.innerWidth);
    setOpen(!open);
  };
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
      <Button variant="secondary" aria-haspopup="menu" aria-expanded={open} onClick={toggle}>
        <Download aria-hidden />
        Export
        <ChevronDown aria-hidden />
      </Button>
      {open && (
        <div role="menu" className={cn(popoverPanel, "w-72", fromLeft && "left-0 right-auto")}>
          {items.map((item) => (
            <button
              key={item.label}
              type="button"
              role="menuitem"
              className="flex w-full items-center gap-2.5 rounded-md px-2.5 py-2 text-left text-sm text-body hover:bg-subtle hover:text-fg focus-visible:bg-subtle focus-visible:outline-none"
              onClick={() => {
                setOpen(false);
                item.run();
              }}
            >
              <item.icon className="size-4 shrink-0 text-muted" aria-hidden />
              {item.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

/** "0.8 s", "1.8 s", "12 s": a scan's time to the precision a reader needs. */
const scanTime = (ms: number) => (ms < 10_000 ? `${Math.max(0.1, ms / 1000).toFixed(1)} s` : `${Math.round(ms / 1000)} s`);

/** The rail's compact score: overall ring, status chip, ATS vs recruiter. */
function RailScore({ m }: { m: Metrics }) {
  const views = viewsOf(m);
  const tone = scoreTone(m.overall);
  return (
    <Card className="shrink-0 space-y-3.5 p-4">
      <div className="flex items-center gap-4">
        <ScoreGauge value={m.overall} label="Overall match" size={68} />
        <div className="min-w-0 space-y-1.5">
          <p className="text-sm font-medium text-body">Overall match</p>
          <StatusChip tone={chipTone[tone]}>{toneLabel[tone]}</StatusChip>
        </div>
      </div>
      <div className="space-y-2.5 border-t border-line pt-3">
        <ScoreMeter label="ATS view" value={views.ats} />
        <ScoreMeter label="Recruiter view" value={views.recruiter} />
      </div>
    </Card>
  );
}

function MergeDialog({
  open,
  onClose,
  onConfirm,
  missing,
  busy,
  nextLabel,
  hasSavedResume,
}: {
  open: boolean;
  onClose: () => void;
  onConfirm: () => void;
  missing: JdTerm[];
  busy: boolean;
  nextLabel: string;
  hasSavedResume: boolean;
}) {
  return (
    <Dialog
      open={open}
      onClose={onClose}
      title={`Add missing keywords into ${nextLabel}`}
      description="Lists the missing keywords at the end of this report's copy of your resume, rescans it, and saves a new version."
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
        <p className={cn("flex gap-2 rounded-lg border p-3 text-sm", pastelCallout.butter)}>
          <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
          <span className="text-fg">
            This raises the ATS view only. A must-have counts as met, and the recruiter view rises, once a role shows you used it: Skill Check-in adds
            that. Before you send the resume, remove anything you haven't actually used.{hasSavedResume && " Your saved resume doesn't change."}
          </span>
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

  // The section list is needed before the report loads (hooks run on every render); it is empty until then.
  const shownMetrics = audit ? (audit.versions.find((v) => v.label === params.get("v")) ?? audit.versions[audit.versions.length - 1])?.metrics : undefined;
  const sections = useMemo(() => (shownMetrics ? reportSections(shownMetrics, audit?.resume_id ?? null) : []), [shownMetrics, audit?.resume_id]);
  const [activeId, setActiveId] = useActiveSection(sections);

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
      <div className="space-y-4 pt-2" aria-busy="true" aria-label="Loading report">
        <Skeleton className="h-5 w-40" />
        <Skeleton className="h-10 w-2/3" />
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_18.5rem]">
          <div className="space-y-4">
            <Skeleton className="h-72" />
            <Skeleton className="h-40" />
          </div>
          <Skeleton className="hidden h-96 xl:block" />
        </div>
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
      toast.success(`${newest.label} saved: listed ${keywords}, ATS ${viewsOf(m).ats} → ${viewsOf(newest.metrics).ats}`);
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

  const multiVersion = audit.versions.length > 1;
  const nextStep = (compact: boolean, className?: string) =>
    isLatest && (
      <NextActionCard
        cards={cards}
        mergeableCount={mergeable.length}
        onCheckin={(first) => setCheckinFirst(first)}
        onMerge={() => setMergeOpen(true)}
        busy={busy || !canScan}
        compact={compact}
        className={className}
      />
    );

  return (
    <div className="space-y-6 pt-2">
      <header className="scroll-mt-24 space-y-4">
        <Link
          to={isOwner ? "/dashboard" : `/admin/users/${audit.owner_id}`}
          className={cn("no-print inline-flex items-center gap-1.5 rounded-md text-sm font-medium text-muted hover:text-fg hover:no-underline", focusRing)}
        >
          <ArrowLeft className="size-4" aria-hidden />
          {isOwner ? "Application Hub" : `${audit.owner_name}'s dashboard`}
        </Link>
        {!isOwner && (
          <p role="note" className={cn("no-print flex items-center gap-2 rounded-lg border px-3.5 py-2.5 text-sm", pastelCallout.sky)}>
            <ShieldCheck className="size-4 shrink-0" aria-hidden />
            <span className="text-fg">You are viewing {audit.owner_name}'s audit as an administrator. Changes you make here are saved to their account.</span>
          </p>
        )}
        <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-4">
          <div className="min-w-0 space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wide text-pastel-lavender-ink">Audit report</p>
            <h1 className="text-balance text-2xl font-semibold tracking-tight text-fg">{audit.title}</h1>
            <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
              <span className="inline-flex items-center gap-1.5">
                <UserRound className="size-4" aria-hidden />
                {audit.owner_name}'s resume
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CalendarDays className="size-4" aria-hidden />
                {formatDate(version.created_at, true)}
              </span>
              {!multiVersion && (
                <span>
                  {version.label}, {version.note}
                </span>
              )}
              <span>scanned in {scanTime(m.duration_ms)}</span>
            </p>
          </div>
          <div className="no-print flex flex-wrap items-center gap-2">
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
            {isLatest && (
              <Button variant="secondary" onClick={runRescan} loading={busy} disabled={!canScan}>
                {!busy && <RefreshCw aria-hidden />}
                Re-scan
              </Button>
            )}
            {canDelete && <IconAction label="Delete audit" tone="danger" icon={<Trash2 />} onClick={() => setDeleteOpen(true)} align="end" />}
            {isLatest && (
              <>
                <span aria-hidden className="mx-1 hidden h-6 w-px bg-line sm:block" />
                <Button
                  variant="secondary"
                  className="border-line"
                  onClick={() => setMergeOpen(true)}
                  disabled={mergeable.length === 0 || !canScan}
                  title={mergeable.length ? "Auto-Merge: append the missing keywords and rescan" : "Auto-Merge: nothing a keyword can fix"}
                >
                  <GitMerge aria-hidden />
                  {mergeable.length ? `Add ${mergeable.length} missing ${mergeable.length === 1 ? "keyword" : "keywords"}` : m.missing.some((t) => t.listed) ? "Keywords listed" : "No missing keywords"}
                </Button>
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
              </>
            )}
          </div>
        </div>
        {(multiVersion || !isLatest || !canScan) && (
          <div className="no-print flex flex-wrap items-center gap-x-4 gap-y-3">
            {multiVersion && (
              <div className="flex flex-wrap items-center gap-3">
                <Tabs label="Version" value={version.label} onChange={selectVersion} items={audit.versions.map((v) => ({ value: v.label, label: v.label }))} />
                <span className="text-sm text-muted">{version.note}</span>
              </div>
            )}
            {!isLatest && (
              <p className="rounded-full border border-line bg-surface px-3.5 py-1.5 text-sm text-body">
                Viewing {version.label}.{" "}
                <button type="button" className={cn("rounded-sm font-semibold text-link hover:underline", focusRing)} onClick={() => selectVersion(latest.label)}>
                  Go to latest ({latest.label})
                </button>
              </p>
            )}
            {!canScan && <ScanLockedNote className="basis-full text-sm text-muted [&_a]:font-semibold [&_a]:text-link" />}
          </div>
        )}
      </header>

      <div className="xl:grid xl:grid-cols-[minmax(0,1fr)_18.5rem] xl:gap-6">
        <div className="min-w-0 space-y-6">
          <SectionPills sections={sections} active={activeId} onJump={setActiveId} />

          {checkinResult?.label === version.label && (
            <div className={cn("flex items-center justify-between gap-3 rounded-lg border p-3 pl-4", pastelCallout.mint)} role="status">
              <p className="flex items-center gap-2 text-sm">
                <ClipboardCheck className="size-4 shrink-0" aria-hidden />
                <span className="text-fg">
                  Check-in saved {checkinResult.label}: {checkinResult.text}
                </span>
              </p>
              <Button variant="ghost" size="icon-sm" aria-label="Dismiss" onClick={() => setCheckinResult(null)}>
                <X aria-hidden />
              </Button>
            </div>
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
            {nextStep(false, "xl:hidden")}
            <EngineNotice m={m} />
          </section>

          {isLatest && m.credibility && (
            <ListedAfterNo credibility={m.credibility} saidNo={genuineGaps} lines={versionLines} onRemove={runRemove} busy={busy} />
          )}

          {m.lift && (
            <section id="lift" aria-label={`Path to ${m.lift.target}%`}>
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

          {previous && <ProgressCard key={version.id} version={version} earlier={audit.versions.slice(0, audit.versions.indexOf(version))} />}

          {m.experience && (
            <section id="years" aria-label="Years of experience">
              <ExperienceMatchPanel experience={m.experience} />
            </section>
          )}

          {m.ats?.parts.length ? (
            <section id="ats" aria-label="ATS score breakdown">
              <AtsBreakdown ats={m.ats} />
            </section>
          ) : null}

          <section id="categories" aria-label="Categories" className="space-y-6">
            {/* The scorecard already lists matched and missing terms per category, so the separate gap card is
                shown only for versions saved before it, next to the old competency profile. */}
            {m.categories?.length ? (
              <div role="tabpanel" aria-label={categoryView === "category" ? "By category" : "By skill"}>
                {(() => {
                  const viewTabs = (
                    <Tabs
                      label="Match view"
                      value={categoryView}
                      onChange={setCategoryView}
                      items={[
                        { value: "category", label: <span title="Category Scorecard">By category</span> },
                        { value: "skill", label: <span title="Skills match chart">By skill</span> },
                      ]}
                    />
                  );
                  return categoryView === "category" ? <CategoryScorecard m={m} actions={viewTabs} /> : <SkillsMatchChart m={m} actions={viewTabs} />;
                })()}
              </div>
            ) : (
              <>
                <SkillsMatchChart m={m} />
                <Card>
                  <SectionHeader
                    icon={<RadarIcon />}
                    tone="mint"
                    title="Competency profile"
                    description="Score per technology area the job description asks for"
                  />
                  <CardContent className="space-y-4">
                    {m.competencies.length === 0 ? (
                      <p className="text-sm text-muted">The job description doesn't name any technology the engine knows.</p>
                    ) : (
                      <Suspense fallback={<Skeleton className="h-72" />}>
                        <CompetencyRadar data={m.competencies} />
                        <CompetencyBars data={m.competencies} />
                      </Suspense>
                    )}
                  </CardContent>
                </Card>
                <KeywordGaps m={m} />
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

          <section id="insights" aria-label={m.credibility ? "Recommendations and credibility" : "Recommendations"} className="space-y-6">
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

          {m.health && (
            <section id="health" aria-label="Resume health">
              <ResumeHealth m={m} />
            </section>
          )}

          {m.interview && (
            <section id="interview" aria-label="Interview prep">
              <InterviewPrep m={m} />
            </section>
          )}

          <section id="history" aria-label="History" className="space-y-6">
            {m.credibility && <Seniority m={m} />}
            <History audit={audit} current={version} onSelect={selectVersion} />
          </section>

          {resumeId && <ReportResumeSections resumeId={resumeId} jdText={version.jd_text} jdTitle={audit.title} />}
        </div>

        <aside className="no-print hidden xl:block" aria-label="Score and sections">
          <div className="sticky top-[4.5rem] flex max-h-[calc(100vh-5.5rem)] flex-col gap-4 pb-2">
            <RailScore m={m} />
            {nextStep(true, "shrink-0")}
            <JumpLinks sections={sections} active={activeId} onJump={setActiveId} className="flex-1" />
          </div>
        </aside>
      </div>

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
      <MergeDialog open={mergeOpen} onClose={() => setMergeOpen(false)} onConfirm={runMerge} missing={mergeable} busy={busy} nextLabel={nextLabel} hasSavedResume={resumeId !== null} />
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

import {
  ArrowRight,
  BriefcaseBusiness,
  CircleCheck,
  Contact,
  Copy,
  Dumbbell,
  FileSearch,
  GraduationCap,
  Linkedin,
  ListChecks,
  NotebookPen,
  Palette,
  Puzzle,
  ScanSearch,
  Sparkles,
  SpellCheck,
  Trophy,
  TrendingUp,
  TriangleAlert,
} from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { SectionHeader } from "@/components/ReportCard";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label, Progress, Textarea } from "@/components/ui/primitives";
import { Tabs } from "@/components/ui/tabs";
import { errorMessage } from "@/lib/api";
import { pastelChip, toneFill, toneInk } from "@/lib/reportTone";
import { lines, localAts, readinessGrade, uniqueMerge } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { Analysis, ImproveKind, JdMatch, ResumeOut, ResumePatch, RoleMatch, TriagePrefill } from "@/lib/resumeTypes";
import { getTemplate, hasTemplate, recommendTemplates } from "@/lib/templates";
import { cn } from "@/lib/utils";

import { AiDiffDialog, useAiImprove } from "./AiDiffDialog";
import { JobsList } from "./JobsList";
import { ScanDialog } from "./ScanDialog";
import { TemplateTile } from "./TemplateGallery";
import { insetBox, readinessBand, Ring, tone } from "./ui";

export const REVIEW_TABS = [
  { value: "ai", label: "AI suggestions" },
  { value: "picks", label: "ATS template picks" },
  { value: "roles", label: "Matched roles" },
  { value: "tailor", label: "Tailor to a job" },
  { value: "cover", label: "Cover letter" },
  { value: "jobs", label: "Suggested jobs" },
] as const;
export type ReviewTab = (typeof REVIEW_TABS)[number]["value"];
export const isReviewTab = (v: string | null): v is ReviewTab => REVIEW_TABS.some((t) => t.value === v);

/** On the audit report, the report's own job match and evidence-based cover letter replace "Tailor to a job" and
 * "Cover letter", so the page never shows two scores or two letters for the same job. */
export const reviewTabsFor = (inReport?: boolean) => (inReport ? REVIEW_TABS.filter((t) => t.value !== "tailor" && t.value !== "cover") : REVIEW_TABS);

/** Builder step indexes that suggestions link to. */
const STEP = { personal: 0, summary: 1, experience: 2, education: 3, skills: 4 } as const;

interface Suggestion {
  icon: ReactNode;
  title: string;
  desc: string;
  action: string;
  run: () => void;
  busyKey?: string;
}

export interface ReviewContext {
  /** On the audit report: the audit's job, so "Tailor to a job" starts with it. */
  jdText?: string;
  jdTitle?: string;
  inReport?: boolean;
}

/**
 * reviewSection: ATS readiness on the left, six tabs on the right (AI suggestions, ATS template picks, Matched roles,
 * Tailor to a job, Cover letter, Suggested jobs). Used on Resume review and on the audit report.
 */
export function ReviewTabs({
  resume,
  analysis,
  tab,
  onTab,
  onSave,
  onOpenGallery,
  context = {},
}: {
  resume: ResumeOut;
  analysis: Analysis | null;
  tab: ReviewTab;
  onTab: (tab: ReviewTab) => void;
  onSave: (patch: ResumePatch) => Promise<unknown>;
  onOpenGallery?: () => void;
  context?: ReviewContext;
}) {
  const navigate = useNavigate();
  const d = resume.data;
  const report = analysis?.ats ?? localAts(d);
  const sc = report.score;
  const ai = useAiImprove();
  const [saving, setSaving] = useState(false);
  const savedNote = context.inReport ? "Saved to your resume. Scan again to add it to this report." : "Saved to your resume";

  const save = async (patch: ResumePatch, message = savedNote) => {
    setSaving(true);
    try {
      await onSave(patch);
      toast.success(message);
      return true;
    } catch (error) {
      toast.error(errorMessage(error));
      return false;
    } finally {
      setSaving(false);
    }
  };

  const edit = (step: number) => navigate(`/resumes/${resume.id}/edit?step=${step}`);

  const suggestions = (() => {
    const failing = new Set(report.checks.filter((c) => !c.ok).map((c) => c.id));
    const s = report.stats;
    const improve = (kind: ImproveKind) => () => void ai.run(kind, d);
    const typos = [...new Set(s.typos)];
    const out: Suggestion[] = [];
    if (failing.has("spelling"))
      out.push({
        icon: <SpellCheck aria-hidden />,
        title: `Fix ${typos.length} spelling issue${typos.length === 1 ? "" : "s"}`,
        desc: `Found: ${typos.map((t) => `"${t}"`).join(", ")}. Typos are a top reason recruiters reject resumes.`,
        action: "Fix with AI",
        run: improve("fix_all"),
        busyKey: "fix_all",
      });
    if (failing.has("verbs"))
      out.push({
        icon: <Dumbbell aria-hidden />,
        title: `${s.bullets - s.strong} bullet${s.bullets - s.strong === 1 ? "" : "s"} start weakly`,
        desc: 'Phrases like "Worked on", "Responsible for", "Helped with". Lead with an action verb such as Led, Built, Automated.',
        action: "Rewrite with AI",
        run: improve("fix_all"),
        busyKey: "fix_all",
      });
    if (failing.has("quantified"))
      out.push({
        icon: <TrendingUp aria-hidden />,
        title: `${s.bullets - s.quantified} bullet${s.bullets - s.quantified === 1 ? "" : "s"} lack measurable impact`,
        desc: "Add numbers — %, users, time saved. AI adds [placeholders] for you to fill.",
        action: "Add impact",
        run: improve("fix_all"),
        busyKey: "fix_all",
      });
    if (failing.has("summary"))
      out.push({ icon: <NotebookPen aria-hidden />, title: "Summary length is not ideal", desc: `Currently ${s.summary_words} words. Recruiters skim — 35–110 works best.`, action: "Rewrite summary", run: improve("summary"), busyKey: "summary" });
    if (failing.has("skills"))
      out.push({ icon: <Puzzle aria-hidden />, title: "Add more relevant skills", desc: `You list ${s.skills}. Aim for 8+ that match your target roles.`, action: "Suggest skills", run: improve("skills"), busyKey: "skills" });
    if (failing.has("bullets_count")) out.push({ icon: <ListChecks aria-hidden />, title: "Give every role 3+ bullet points", desc: "Short roles look thin to ATS ranking.", action: "Open experience", run: () => edit(STEP.experience) });
    if (failing.has("experience")) out.push({ icon: <BriefcaseBusiness aria-hidden />, title: "Add your work experience", desc: "Freshers can list projects instead.", action: "Open experience", run: () => edit(STEP.experience) });
    if (failing.has("contact")) out.push({ icon: <Contact aria-hidden />, title: "Complete your contact details", desc: "Name, email, phone and location are expected by every ATS.", action: "Add details", run: () => edit(STEP.personal) });
    if (failing.has("linkedin")) out.push({ icon: <Linkedin aria-hidden />, title: "Add your LinkedIn URL", desc: "Most recruiters check LinkedIn before calling.", action: "Add LinkedIn", run: () => edit(STEP.personal) });
    if (failing.has("education")) out.push({ icon: <GraduationCap aria-hidden />, title: "Add your education", desc: "Even experienced profiles should list their highest qualification.", action: "Add education", run: () => edit(STEP.education) });
    const tpl = hasTemplate(resume.template_id) ? getTemplate(resume.template_id) : null;
    if (tpl && tpl.ats < 80)
      out.push({
        icon: <Palette aria-hidden />,
        title: `Your template "${tpl.name}" is design-forward (ATS ${tpl.ats})`,
        desc: "Great for emailing directly; for online job portals use an ATS pick.",
        action: "See ATS picks",
        run: () => onTab("picks"),
      });
    return out;
  })();
  const tabs = reviewTabsFor(context.inReport);
  const shownTab = tabs.some((t) => t.value === tab) ? tab : "ai";

  let body: ReactNode;
  if (shownTab === "ai") {
    body =
      sc === 100 || suggestions.length === 0 ? (
        <div className="flex flex-col items-center gap-2 px-4 py-8 text-center">
          <span className={cn("flex size-11 items-center justify-center rounded-full", pastelChip.mint)}>
            <Trophy className="size-5" aria-hidden />
          </span>
          <p className="font-semibold text-fg">Excellent — no critical issues found.</p>
          <p className="text-sm text-muted">Run the audit again against another job, or pick a template below.</p>
        </div>
      ) : (
        <ul className="divide-y divide-line">
          {suggestions.map((s) => (
            <li key={s.title} className="grid grid-cols-[36px_minmax(0,1fr)] items-start gap-3 py-3.5 sm:grid-cols-[36px_minmax(0,1fr)_auto] sm:items-center">
              <span className={cn("flex size-9 items-center justify-center rounded-lg [&_svg]:size-[18px]", pastelChip.lavender)}>{s.icon}</span>
              <div className="min-w-0">
                <p className="font-semibold text-fg">{s.title}</p>
                <p className="text-sm text-muted">{s.desc}</p>
              </div>
              <Button variant="secondary" size="sm" className="col-start-2 justify-self-start sm:col-start-auto" disabled={!!ai.busy} onClick={s.run}>
                {s.busyKey && ai.busy === s.busyKey ? "Working…" : s.action}
              </Button>
            </li>
          ))}
        </ul>
      );
  } else if (shownTab === "picks") {
    body = <PicksTab resume={resume} analysis={analysis} score={sc} onSave={save} onOpenGallery={onOpenGallery} />;
  } else if (shownTab === "roles") {
    body = <RolesTab resume={resume} analysis={analysis} />;
  } else if (shownTab === "tailor") {
    body = <TailorTab resume={resume} context={context} onSave={save} saving={saving} />;
  } else if (shownTab === "cover") {
    body = <CoverTab resume={resume} analysis={analysis} context={context} />;
  } else {
    body = <JobsList resume={resume} defaultRole={context.jdTitle || analysis?.roles[0]?.title || d.personal.headline} level={analysis?.level || d.level} />;
  }

  const grade = readinessBand(sc);
  const title = "Resume review";
  const description = `ATS readiness of the resume itself (no job description needed), AI fixes, matched roles and a cover letter.${
    context.inReport ? " Accepted fixes save to your resume; scan again to add them to this report as a new version." : ""
  }`;

  return (
    <section id="review">
      <Card>
        {context.inReport ? (
          <SectionHeader icon={<FileSearch />} tone="sky" title={title} description={description} />
        ) : (
          <CardHeader>
            <CardTitle>{title}</CardTitle>
            <CardDescription>{description}</CardDescription>
          </CardHeader>
        )}
        <CardContent className="grid grid-cols-1 gap-6 lg:grid-cols-[260px_minmax(0,1fr)]">
          <div>
            <Ring score={sc} />
            <p className={cn("text-center text-sm font-semibold", toneInk[grade])}>{report.grade || readinessGrade(sc)}</p>
            <ul className="mt-3 space-y-2 text-sm">
              {report.checks.map((c) => (
                <li key={c.id} className="grid grid-cols-[18px_minmax(0,1fr)_auto] items-start gap-2">
                  <span role="img" aria-label={c.ok ? "Passed" : "Needs a fix"} className={cn("mt-0.5 inline-flex", c.ok ? "text-success-fg" : "text-warning-fg")}>
                    {c.ok ? <CircleCheck aria-hidden className="size-4" /> : <TriangleAlert aria-hidden className="size-4" />}
                  </span>
                  <span className={c.ok ? "text-muted" : "text-fg"}>{c.label}</span>
                  <span className="text-xs tabular-nums text-muted">{c.weight}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="min-w-0">
            <Tabs label="Resume review" items={[...tabs]} value={shownTab} onChange={onTab} className="mb-4" />
            <div role="tabpanel" aria-label={tabs.find((t) => t.value === shownTab)?.label}>
              {body}
            </div>
          </div>
        </CardContent>
      </Card>
      <AiDiffDialog
        diff={ai.diff}
        onClose={() => ai.setDiff(null)}
        busy={saving}
        note={context.inReport ? "Accepting saves the change to your resume. Scan again to add it to this report as a new version." : undefined}
        onAccept={async (next) => {
          if (await save({ data: next })) ai.setDiff(null);
        }}
      />
    </section>
  );
}

function PicksTab({
  resume,
  analysis,
  score,
  onSave,
  onOpenGallery,
}: {
  resume: ResumeOut;
  analysis: Analysis | null;
  score: number;
  onSave: (patch: ResumePatch, message?: string) => Promise<boolean>;
  onOpenGallery?: () => void;
}) {
  const recs = useMemo(() => recommendTemplates(resume.data, analysis), [resume.data, analysis]);
  const level = resume.data.level || analysis?.level || "";
  return (
    <>
      <p className="mb-3 text-sm text-muted">
        Ranked from your ATS readiness ({score}){level ? `, career level (${level})` : ""} and domain ({resume.data.domain}).
        {score < 70 && " Because your score is below 70, ATS-safe single-column designs are ranked higher."}
      </p>
      <div className="grid grid-cols-[repeat(auto-fill,minmax(170px,1fr))] gap-3.5">
        {recs.slice(0, 6).map((r) => (
          <TemplateTile
            key={r.id}
            rec={r}
            data={resume.data}
            applied={resume.template_id === r.id}
            showReasons
            onApply={() => void onSave({ template_id: r.id, accent: null }, `${r.template.name} applied`)}
          />
        ))}
      </div>
      {onOpenGallery && (
        <Button variant="link" className="mt-3 h-auto px-0" onClick={onOpenGallery}>
          Browse all 28 templates
          <ArrowRight aria-hidden />
        </Button>
      )}
    </>
  );
}

function RolesTab({ resume, analysis }: { resume: ResumeOut; analysis: Analysis | null }) {
  const navigate = useNavigate();
  const [busy, setBusy] = useState("");
  const roles = analysis?.roles ?? [];

  const tailor = async (role: RoleMatch) => {
    setBusy(role.title);
    try {
      const copy = await resumeApi.duplicate(resume.id);
      await resumeApi.update(copy.id, {
        title: `${resume.data.personal.name || resume.title} – ${role.title}`,
        data: { ...copy.data, personal: { ...copy.data.personal, headline: role.title } },
      });
      toast.success(`Created a copy for "${role.title}" with a role-specific headline`);
      navigate(`/resumes/${copy.id}/edit`);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy("");
    }
  };

  if (!roles.length) return <p className="text-sm text-muted">Matched roles appear once your resume has a headline, skills and experience.</p>;
  return (
    <>
      <p className="mb-3 text-sm text-muted">
        Based on your skills, experience text, headline and career level ({analysis?.level || "not set"}
        {analysis?.years ? `, ~${analysis.years} yrs` : ""}).
      </p>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {roles.map((r) => {
          const band = tone(r.pct);
          return (
            <div key={r.title} className={cn(insetBox, "space-y-2.5")}>
              <div className="flex items-start justify-between gap-2">
                <p className="font-semibold text-fg">{r.title}</p>
                <span className={cn("font-semibold tabular-nums", toneInk[band])}>{r.pct}%</span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                <Badge>{r.domain}</Badge>
                <Badge>{r.level}</Badge>
              </div>
              <Progress value={r.pct} color={toneFill[band]} label={`${r.title} match ${r.pct}%`} />
              <div className="space-y-0.5 text-xs">
                <p>
                  <span className="font-semibold text-fg">You have:</span> <span className="text-muted">{r.matched.join(", ") || "—"}</span>
                </p>
                <p>
                  <span className="font-semibold text-fg">Gaps:</span> <span className="text-muted">{r.missing.join(", ") || "None"}</span>
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" size="sm" disabled={!!busy} onClick={() => tailor(r)}>
                  {busy === r.title ? "Creating…" : "Tailor a copy for this role"}
                </Button>
                <Button variant="ghost" size="sm" onClick={() => navigate("/triage", { state: { resumeId: resume.id, role: r.title } satisfies TriagePrefill })}>
                  Triage jobs for this role
                </Button>
              </div>
            </div>
          );
        })}
      </div>
    </>
  );
}

function TailorTab({
  resume,
  context,
  onSave,
  saving,
}: {
  resume: ResumeOut;
  context: ReviewContext;
  onSave: (patch: ResumePatch, message?: string) => Promise<boolean>;
  saving: boolean;
}) {
  const [jd, setJd] = useState(context.jdText ?? "");
  const [busy, setBusy] = useState(false);
  const [out, setOut] = useState<JdMatch | null>(null);
  const [scan, setScan] = useState<{ title: string; jd: string } | null>(null);

  const analyse = async () => {
    if (jd.trim().length < 40) return void toast.error("Paste at least a few sentences.");
    setBusy(true);
    try {
      setOut(await resumeApi.jdMatch(resume.data, jd));
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const scanJob = () => setScan({ title: context.jdTitle ?? "", jd });

  return (
    <>
      <p className="mb-3 text-sm text-muted">
        {context.jdText
          ? "This audit's job description is already loaded. See which keywords it asks for, add the missing ones you really have, or paste a different job and scan this resume against it."
          : "Paste a job post to see which keywords it asks for, add the missing ones you really have, or scan this resume against it for a full report."}
      </p>
      <div className="space-y-1.5">
        <Label htmlFor="tjd" className="block">
          Paste a job description
        </Label>
        <Textarea id="tjd" rows={7} placeholder="Paste the full job post here…" value={jd} onChange={(e) => setJd(e.target.value)} />
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2.5">
        <Button disabled={busy} onClick={analyse}>
          {!busy && <Sparkles aria-hidden />}
          {busy ? "Analysing…" : "Analyse keywords"}
        </Button>
        <Button variant="secondary" onClick={scanJob}>
          <ScanSearch aria-hidden />
          Scan against this job
        </Button>
        <span className="text-sm text-muted">Paste at least a few sentences.</span>
      </div>
      {out && (
        <div className={cn(insetBox, "mt-4")}>
          <div className="flex flex-wrap items-center gap-5">
            <div>
              <p className={cn("text-4xl font-semibold tabular-nums", out.pct >= 70 ? "text-success-fg" : "text-warning-fg")}>{out.pct}%</p>
              <p className="text-xs text-muted">
                keyword match · {out.found.length}/{out.total} keywords found
              </p>
            </div>
            <div className="min-w-[min(240px,100%)] flex-1 space-y-2">
              <Progress value={out.pct} color={out.pct >= 70 ? toneFill.good : toneFill.fair} label={`Keyword match ${out.pct}%`} />
              <KeywordRow label="Found">
                {out.found.map((k) => (
                  <Badge key={k} tone={k.includes("≈") ? "warning" : "success"}>
                    {k}
                  </Badge>
                ))}
              </KeywordRow>
              <KeywordRow label="Missing">
                {out.missing.length ? (
                  out.missing.map((k) => (
                    <Badge key={k} tone="danger">
                      {k}
                    </Badge>
                  ))
                ) : (
                  <span className="text-sm text-muted">None</span>
                )}
              </KeywordRow>
            </div>
          </div>
          {out.missing.length > 0 && (
            <Button
              variant="secondary"
              size="sm"
              className="mt-3 h-auto min-h-8 whitespace-normal py-1.5 text-left"
              disabled={saving}
              onClick={async () => {
                if (await onSave({ data: { ...resume.data, skills: uniqueMerge(lines(resume.data.skills), out.missing) } }, "Keywords added to your skills. Keep only those you've really used."))
                  setOut(null);
              }}
            >
              Add missing keywords (keep only those you've used)
            </Button>
          )}
        </div>
      )}
      {scan && (
        <ScanDialog
          open
          onClose={() => setScan(null)}
          title={resume.title}
          data={resume.data}
          templateId={resume.template_id}
          accent={resume.accent}
          font={resume.font}
          rescan={!!resume.last_audit}
          prefill={scan}
          prefillNote="The job you pasted is filled in. Add its title and run the scan."
          ensureId={async () => resume.id}
        />
      )}
    </>
  );
}

function KeywordRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <span className="text-sm font-semibold text-fg">{label}:</span>
      {children}
    </div>
  );
}

/** One cover letter for the whole app: once the resume has been scanned, the API gives its scan's evidence-based draft
 * (the same one the audit report gives); before that, a writing-help draft from the company and role. */
function CoverTab({ resume, analysis, context }: { resume: ResumeOut; analysis: Analysis | null; context: ReviewContext }) {
  const last = resume.last_audit;
  const [company, setCompany] = useState("");
  const [role, setRole] = useState(context.jdTitle || analysis?.roles[0]?.title || resume.data.personal.headline || "");
  const [busy, setBusy] = useState(false);
  const [text, setText] = useState("");

  const generate = async () => {
    setBusy(true);
    try {
      setText((await resumeApi.coverLetter(resume.data, company.trim(), role.trim(), resume.id)).text);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      {last ? (
        <p className="text-sm text-muted">
          Built from the evidence in your last scan, <span className="font-semibold text-fg">{last.title}</span> ({last.version_label}): every claim quotes a
          line of your resume. <Link to={`/audits/${last.id}`}>Open the report</Link> to see the evidence used, or scan against another job for a letter for that
          job.
        </p>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="clc" className="block">
              Company
            </Label>
            <Input id="clc" placeholder="Acme Corp" value={company} onChange={(e) => setCompany(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="clr" className="block">
              Role
            </Label>
            <Input id="clr" value={role} onChange={(e) => setRole(e.target.value)} />
          </div>
        </div>
      )}
      <Button className="mt-3" disabled={busy} onClick={generate}>
        {!busy && <Sparkles aria-hidden />}
        {busy ? "Writing…" : "Generate cover letter"}
      </Button>
      {text && (
        <>
          <Textarea rows={12} className="mt-3 font-sans text-sm" aria-label="Cover letter" value={text} onChange={(e) => setText(e.target.value)} />
          <Button
            variant="secondary"
            size="sm"
            className="mt-2"
            onClick={() =>
              navigator.clipboard?.writeText(text).then(
                () => toast.success("Copied"),
                () => toast.error("Select the text and copy it"),
              )
            }
          >
            <Copy aria-hidden />
            Copy
          </Button>
        </>
      )}
    </>
  );
}

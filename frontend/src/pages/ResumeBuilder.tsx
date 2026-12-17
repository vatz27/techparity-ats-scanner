import {
  ArrowLeft,
  ArrowRight,
  ChartColumn,
  Check,
  CircleCheck,
  ClipboardPaste,
  FileQuestion,
  FileUp,
  FolderOpen,
  Linkedin,
  Loader2,
  NotebookPen,
  PencilLine,
  Plus,
  Replace,
  ScanSearch,
  Sparkles,
  Trash2,
  TriangleAlert,
  Upload,
  Zap,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { EmptyState, PageHeader } from "@/components/Layout";
import { useCanScan } from "@/components/resume/access";
import { AiDiffDialog, useAiImprove } from "@/components/resume/AiDiffDialog";
import { usePdfDownload } from "@/components/resume/usePdfDownload";
import { Thumb } from "@/components/resume/ResumeView";
import { ScanDialog } from "@/components/resume/ScanDialog";
import { TemplateCard, type TemplateChoice } from "@/components/resume/TemplateCard";
import { TemplateGallery } from "@/components/resume/TemplateGallery";
import { Chip, FitRing, insetBox } from "@/components/resume/ui";
import { useResumeAnalysis } from "@/components/resume/useResumeAnalysis";
import { Button, buttonVariants, focusRing } from "@/components/ui/button";
import { CurrentBox, MonthInput, MultiSelect, RichList, TagInput, TagSuggestions } from "@/components/resume/fields";
import { RichTextEditor } from "@/components/RichTextEditor";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label, Select, Skeleton, Switch, Textarea } from "@/components/ui/primitives";
import { api, ApiError, errorMessage } from "@/lib/api";
import {
  blankCertification,
  blankData,
  blankEducation,
  blankExperience,
  blankProject,
  BUILDER_STEPS,
  defaultTitle,
  DOMAINS,
  LEVELS,
  levelsOf,
  MAX_SKILLS,
  namedFor,
  normalize,
  readinessGrade,
  sampleData,
  stepDone,
  textToResumeData,
  toPlainText,
  uniqueMerge,
  unlinkedAudits,
  wordCount,
} from "@/lib/resumeData";
import { RESUME_UPLOAD_ACCEPT, RESUME_UPLOAD_MAX_BYTES, resumeApi } from "@/lib/resumeApi";
import { downloadResumeDocx } from "@/lib/resumeExport";
import type { AuditPrefill, LastAudit, ResumeData, ResumePatch, ResumeSource, ResumeSummary } from "@/lib/resumeTypes";
import type { AuditSummary } from "@/lib/types";
import { pastelCallout, pastelChip } from "@/lib/reportTone";
import { getTemplate, recommendTemplates } from "@/lib/templates";
import { cn } from "@/lib/utils";
import { useAuth } from "@/store/auth";

type Src = "upload" | "paste" | "form" | "linkedin" | "saved";
const SRCS: [Src, string, ReactNode][] = [
  ["upload", "Upload file", <Upload key="upload" aria-hidden />],
  ["paste", "Paste text", <ClipboardPaste key="paste" aria-hidden />],
  ["form", "Build with form", <NotebookPen key="form" aria-hidden />],
  ["linkedin", "LinkedIn", <Linkedin key="linkedin" aria-hidden />],
  ["saved", "Saved resume", <FolderOpen key="saved" aria-hidden />],
];
const LAST = BUILDER_STEPS.length - 1;
const SKILLS_STEP = BUILDER_STEPS.indexOf("Skills");
/** Review & done: the builder step where a failed readiness check is fixed. */
const CHECK_STEP: Record<string, number> = {
  contact: 0,
  linkedin: 0,
  summary: 1,
  experience: 2,
  bullets_count: 2,
  quantified: 2,
  verbs: 2,
  education: 3,
  skills: 4,
};

/* ---------- field helpers ---------- */

/** A label above its control. */
function Field({ id, label, children, className }: { id?: string; label: string; children: ReactNode; className?: string }) {
  return (
    <div className={cn("flex min-w-0 flex-col gap-1.5", className)}>
      <Label htmlFor={id}>{label}</Label>
      {children}
    </div>
  );
}

function F({ id, label, value, onChange, placeholder }: { id: string; label: string; value: string; onChange: (v: string) => void; placeholder?: string }) {
  return (
    <Field id={id} label={label}>
      <Input id={id} value={value} placeholder={placeholder} onChange={(e) => onChange(e.target.value)} />
    </Field>
  );
}

interface SkillSuggestions {
  items: string[];
  reasons: Record<string, string>;
  related: string[];
  role: string;
  busy: boolean;
  asked: boolean;
}

/** A step's title and description, with an optional AI action on the right. */
function StepHead({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return (
    <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
      <div className="min-w-0">
        <h2 className="text-base font-semibold text-fg">{title}</h2>
        {description && <p className="mt-1 text-sm text-muted">{description}</p>}
      </div>
      {action && <div className="flex shrink-0 flex-wrap gap-2">{action}</div>}
    </div>
  );
}

const grid2 = "grid grid-cols-1 gap-4 sm:grid-cols-2";

/* ---------- page ---------- */

/** V.builder: /resumes/new and /resumes/:id/edit. */
export default function ResumeBuilder() {
  const { id: idParam } = useParams();
  const editing = idParam !== undefined;
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const location = useLocation();
  const fromNewAudit = (location.state as { from?: string } | null)?.from === "/audits/new";
  const canScan = useCanScan();
  const user = useAuth((s) => s.user);
  const profilePhone = [user?.phone_country_code, user?.phone].filter(Boolean).join(" ");
  const profileBlank = useCallback(
    () => blankData({ name: user?.name ?? "", email: user?.email ?? "", headline: user?.target_role ?? "", phone: profilePhone }),
    [user?.name, user?.email, user?.target_role, profilePhone],
  );

  const [title, setTitle] = useState("");
  const [data, setData] = useState<ResumeData>(profileBlank);
  const [choice, setChoice] = useState<TemplateChoice>({ templateId: null, accent: null, font: null });
  const [open, setOpen] = useState(false);
  const [lastAudit, setLastAudit] = useState<LastAudit | null>(null);
  const [loaded, setLoaded] = useState(!editing);
  const [notFound, setNotFound] = useState(false);
  const [src, setSrc] = useState<Src>("form");
  const [source, setSource] = useState<ResumeSource>("form");
  const [replace, setReplace] = useState(false);
  const [saved, setSaved] = useState("");
  const [gallery, setGallery] = useState(false);
  const [scan, setScan] = useState<{ prefill: { title: string; jd: string } | null } | null>(null);
  const [busy, setBusy] = useState("");

  const stepParam = Number(params.get("step"));
  const step = Number.isInteger(stepParam) && stepParam >= 0 && stepParam <= LAST ? stepParam : 0;
  const setStep = (n: number) => setParams({ step: String(n) }, { replace: true });

  const dirty = useRef(false);
  const idRef = useRef<number | null>(null);
  const creating = useRef<Promise<number> | null>(null);
  const latest = useRef({ data, title, choice, source });
  latest.current = { data, title, choice, source };

  useEffect(() => {
    if (!editing) return;
    const rid = Number(idParam);
    if (!Number.isInteger(rid)) return void setNotFound(true);
    // Just created here (new mode moved to this URL): the page already holds it, and reloading would drop typing.
    if (idRef.current === rid) return;
    resumeApi
      .get(rid)
      .then((r) => {
        idRef.current = r.id;
        const loadedData = normalize(r.data);
        setTitle(namedFor(r.title, null, loadedData, user?.name));
        setData(loadedData);
        setChoice({ templateId: r.template_id, accent: r.accent, font: r.font });
        setOpen(r.open_to_employers);
        setLastAudit(r.last_audit);
        setLoaded(true);
      })
      .catch((error) => {
        if (error instanceof ApiError && (error.status === 404 || error.status === 403)) setNotFound(true);
        else toast.error(errorMessage(error));
      });
  }, [editing, idParam]);

  /** Creates the resume on its first save (new mode) and returns its id. */
  const ensureId = useCallback(async (): Promise<number> => {
    if (idRef.current) return idRef.current;
    if (!creating.current) {
      const cur = latest.current;
      creating.current = resumeApi
        .create({ title: cur.title || defaultTitle(cur.data, user?.name), source: cur.source, data: cur.data, template_id: cur.choice.templateId })
        .then(async (r) => {
          idRef.current = r.id;
          setTitle(r.title);
          if (cur.choice.accent || cur.choice.font) await resumeApi.update(r.id, { accent: cur.choice.accent, font: cur.choice.font });
          // From now on the URL is the saved resume's, so a refresh reopens it instead of starting another.
          navigate({ pathname: `/resumes/${r.id}/edit`, search: window.location.search }, { replace: true });
          return r.id;
        })
        .finally(() => {
          creating.current = null;
        });
    }
    return creating.current;
  }, [user?.name, navigate]);

  const patch = useCallback(
    async (p: ResumePatch) => {
      setSaved("Saving…");
      try {
        const r = await resumeApi.update(await ensureId(), p);
        setLastAudit(r.last_audit);
        setSaved("All changes saved");
        return r;
      } catch (error) {
        setSaved("Not saved");
        throw error;
      }
    },
    [ensureId],
  );

  // Autosave 600 ms after the last edit.
  useEffect(() => {
    if (!loaded || !dirty.current) return;
    const timer = window.setTimeout(() => {
      patch({ data: latest.current.data, ...(latest.current.title ? { title: latest.current.title } : {}) }).catch((error) => toast.error(`Couldn't save: ${errorMessage(error)}`, { id: "autosave" }));
    }, 600);
    return () => window.clearTimeout(timer);
  }, [data, loaded, patch]);

  const update = (fn: (d: ResumeData) => ResumeData) => {
    dirty.current = true;
    setData(fn);
  };
  const setP = (k: keyof ResumeData["personal"]) => (v: string) => update((d) => ({ ...d, personal: { ...d.personal, [k]: v } }));

  const { analysis } = useResumeAnalysis(loaded ? data : null);
  const recs = useMemo(() => recommendTemplates(data, analysis), [data, analysis]);
  const sc = analysis?.ats.score ?? 0;
  const t = getTemplate(choice.templateId);
  const ai = useAiImprove();

  // Skills step: suggestions read from the resume, fetched once when the step opens and again on request.
  const [skillSugs, setSkillSugs] = useState<SkillSuggestions>({ items: [], reasons: {}, related: [], role: "", busy: false, asked: false });
  const suggestSkills = useCallback(async () => {
    setSkillSugs((x) => ({ ...x, busy: true, asked: true }));
    try {
      const out = await resumeApi.improve("skills", latest.current.data);
      const items = Array.isArray(out.after) ? out.after.map(String) : [];
      const related = out.related ?? [];
      setSkillSugs({ items, reasons: out.reasons ?? {}, related, role: out.role ?? "", busy: false, asked: true });
      if (!items.length && !related.length) toast.info("No new skills found in your resume. Add the ones you use.");
    } catch (error) {
      setSkillSugs((x) => ({ ...x, busy: false }));
      toast.error(errorMessage(error));
    }
  }, []);
  useEffect(() => {
    if (loaded && step === SKILLS_STEP && !skillSugs.asked) void suggestSkills();
  }, [loaded, step, skillSugs.asked, suggestSkills]);

  const skillsFull = data.skills.length >= MAX_SKILLS;
  const unlisted = (items: string[]) => items.filter((s) => !data.skills.some((x) => x.toLowerCase() === s.toLowerCase()));
  // A skill taken off the list stays one click away, so trimming never loses anything.
  const setSkills = (next: string[]) =>
    update((x) => ({ ...x, skills: next, moreSkills: uniqueMerge(x.moreSkills ?? [], x.skills).filter((s) => !next.includes(s)) }));
  const addSkill = (s: string) => setSkills([...data.skills, s]);
  const trimSkills = async () => {
    try {
      setSkills(await resumeApi.bestSkills(latest.current.data));
    } catch (error) {
      toast.error(errorMessage(error));
    }
  };

  const changeTemplate = (p: Pick<ResumePatch, "template_id" | "accent" | "font">) => {
    setChoice((c) => ({
      templateId: p.template_id !== undefined ? p.template_id : c.templateId,
      accent: p.accent !== undefined ? p.accent : c.accent,
      font: p.font !== undefined ? p.font : c.font,
    }));
    patch(p).catch((error) => toast.error(errorMessage(error)));
  };

  const fill = (next: Partial<ResumeData>, message: string, from: ResumeSource) => {
    const n = normalize(next);
    // What the import didn't find comes from the form and the profile, so the contact details stay filled in.
    const keep = { ...profileBlank().personal, ...Object.fromEntries(Object.entries(data.personal).filter(([, v]) => v.trim())) };
    n.personal = Object.fromEntries(Object.entries(n.personal).map(([k, v]) => [k, v.trim() ? v : (keep[k as keyof typeof keep] ?? "")])) as ResumeData["personal"];
    setSource(from);
    dirty.current = true;
    setTitle(namedFor(title, data, n, user?.name));
    setData(n);
    setReplace(false);
    setStep(0);
    toast.success(message);
  };

  const run = async (key: string, fn: () => Promise<void>) => {
    setBusy(key);
    try {
      await fn();
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy("");
    }
  };

  const openScan = async () => {
    let prefill: { title: string; jd: string } | null = null;
    if (lastAudit) {
      const audit = await api.getAudit(lastAudit.id).catch(() => null);
      const v = audit?.versions[audit.versions.length - 1];
      if (audit && v) prefill = { title: audit.title, jd: v.jd_text };
    }
    setScan({ prefill });
  };

  const [downloadPdf, pdfDialog] = usePdfDownload();
  const pdf = () => downloadPdf({ data, templateId: choice.templateId, accent: choice.accent, font: choice.font, title: `${data.personal.name || "Resume"} - Resume` });

  if (notFound)
    return (
      <EmptyState
        heading="h1"
        icon={<FileQuestion />}
        title="Resume not found"
        body="This resume doesn't exist or belongs to another account."
        action={
          <Link className={buttonVariants()} to="/dashboard">
            <ArrowLeft aria-hidden />
            Application Hub
          </Link>
        }
      />
    );
  if (!loaded)
    return (
      <div className="space-y-4" aria-busy="true" aria-label="Loading resume">
        <Skeleton className="h-9 w-72" />
        <Skeleton className="h-40" />
        <Skeleton className="h-96" />
      </div>
    );

  const d = data;
  const p = d.personal;
  const aiBtn = (kind: "summary" | "fix_all" | "skills", label: string, index?: number) => {
    const key = `${kind === "fix_all" && index !== undefined ? "bullets" : kind}${index ?? ""}`;
    return (
      <Button variant="secondary" size="sm" disabled={!!ai.busy} onClick={() => (index !== undefined ? ai.run("bullets", d, index) : ai.run(kind, d))}>
        {ai.busy === key ? <Loader2 className="animate-spin" aria-hidden /> : <Sparkles aria-hidden />}
        {ai.busy === key ? "Working…" : label}
      </Button>
    );
  };

  const removeBtn = (onClick: () => void, label: string) => (
    <Button variant="ghost" size="sm" className="text-muted hover:text-danger-fg" aria-label={label} onClick={onClick}>
      <Trash2 aria-hidden />
      Remove
    </Button>
  );
  const addBtn = (label: string, onClick: () => void, size?: "sm") => (
    <Button variant="outline" size={size} className="self-start" onClick={onClick}>
      <Plus aria-hidden />
      {label}
    </Button>
  );

  const setLevels = (picked: string[]) => update((x) => ({ ...x, level: LEVELS.filter((l) => picked.includes(l)).join(", ") }));
  const levels = levelsOf(d.level);

  const bodies: ReactNode[] = [
    <>
      <StepHead title="Personal information" description="How recruiters will contact you. Include a country code in your phone number." />
      <div className={grid2}>
        <F id="b1" label="Full name" value={p.name} onChange={setP("name")} />
        <F id="b2" label="Headline / target title" value={p.headline} onChange={setP("headline")} />
        <F id="b3" label="Email" value={p.email} onChange={setP("email")} />
        <F id="b4" label="Phone" value={p.phone} onChange={setP("phone")} placeholder="+91 98765 43210" />
        <F id="b5" label="Location" value={p.location} onChange={setP("location")} placeholder="Chennai, India" />
        <F id="b6" label="LinkedIn" value={p.linkedin} onChange={setP("linkedin")} placeholder="linkedin.com/in/your-name" />
        <F id="b9" label="GitHub" value={p.github} onChange={setP("github")} placeholder="github.com/your-name" />
        <F id="b10" label="Website / portfolio" value={p.website} onChange={setP("website")} placeholder="your-name.dev" />
        <Field id="b7" label="Domain / department">
          <Input
            id="b7"
            list="b7-options"
            value={d.domain}
            placeholder="Pick one or type your own"
            onChange={(e) => update((x) => ({ ...x, domain: e.target.value }))}
          />
          <datalist id="b7-options">
            {DOMAINS.map((x) => (
              <option key={x} value={x} />
            ))}
          </datalist>
        </Field>
        <Field id="b8" label="Career level">
          <MultiSelect id="b8" label="Career level" options={LEVELS} value={levels} onChange={setLevels} placeholder="Detect automatically" />
        </Field>
      </div>
    </>,
    <>
      <StepHead
        title="Professional summary"
        description="One paragraph of 3–4 sentences: who you are, years of experience, top skills, and one standout result."
      />
      <RichTextEditor
        size="sm"
        label="Professional summary"
        placeholder="Senior DevOps Engineer with 8+ years of experience…"
        value={d.summary}
        onChange={(html) => update((x) => ({ ...x, summary: html }))}
        toolbarEnd={aiBtn("summary", "Improve my summary")}
      />
      <p className="mt-1.5 text-xs text-muted">{wordCount(d.summary)} words · ideal 35–110</p>
    </>,
    <>
      <StepHead
        title="Work experience"
        description="Most recent first. One achievement per line: start with an action verb and include a number."
        action={aiBtn("fix_all", "Improve all bullets")}
      />
      <div className="flex flex-col gap-4">
        {d.experience.map((e, i) => {
          const set = (x: Partial<typeof e>) => update((y) => ({ ...y, experience: y.experience.map((z, j) => (j === i ? { ...z, ...x } : z)) }));
          const name = [e.role, e.company].filter(Boolean).join(" · ") || `Role ${i + 1}`;
          return (
            <div key={i} className={cn(insetBox, "space-y-3")}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="min-w-0 font-semibold text-fg">{name}</h3>
                <div className="flex flex-wrap gap-1">
                  {aiBtn("fix_all", "Improve", i)}
                  {removeBtn(() => update((y) => ({ ...y, experience: y.experience.filter((_, j) => j !== i) })), `Remove ${name}`)}
                </div>
              </div>
              <div className={grid2}>
                <F id={`e${i}a`} label="Job title" value={e.role} onChange={(v) => set({ role: v })} />
                <F id={`e${i}b`} label="Company" value={e.company} onChange={(v) => set({ company: v })} />
                <F id={`e${i}l`} label="Location" value={e.location} onChange={(v) => set({ location: v })} placeholder="Bengaluru, India" />
                <span aria-hidden className="hidden sm:block" />
                <Field id={`e${i}c`} label="Start">
                  <MonthInput id={`e${i}c`} value={e.start} onChange={(v) => set({ start: v })} />
                </Field>
                <Field id={`e${i}d`} label="End">
                  <MonthInput id={`e${i}d`} value={e.end} disabled={e.current} onChange={(v) => set({ end: v })} />
                  <CurrentBox checked={e.current} onChange={(on) => set({ current: on, end: on ? "" : e.end })} label="I currently work here" />
                </Field>
              </div>
              <Field label="Achievements & responsibilities">
                <RichList label={`Achievements at ${name}`} value={e.bullets} onChange={(v) => set({ bullets: v })} />
              </Field>
            </div>
          );
        })}
        {addBtn("Add experience", () => update((y) => ({ ...y, experience: [...y.experience, blankExperience()] })))}
      </div>
    </>,
    <>
      <StepHead title="Education" />
      <div className="flex flex-col gap-4">
        {d.education.map((e, i) => {
          const set = (x: Partial<typeof e>) => update((y) => ({ ...y, education: y.education.map((z, j) => (j === i ? { ...z, ...x } : z)) }));
          return (
            <div key={i} className={cn(insetBox, "space-y-2")}>
              <div className={grid2}>
                <F id={`ed${i}1`} label="Degree / course" value={e.degree} onChange={(v) => set({ degree: v })} />
                <F id={`ed${i}2`} label="School / university" value={e.school} onChange={(v) => set({ school: v })} />
                <Field id={`ed${i}3`} label="Start">
                  <MonthInput id={`ed${i}3`} value={e.start} onChange={(v) => set({ start: v })} />
                </Field>
                <Field id={`ed${i}4`} label="End (or expected)">
                  <MonthInput id={`ed${i}4`} value={e.end} onChange={(v) => set({ end: v })} />
                </Field>
                <F id={`ed${i}5`} label="Score / grade (optional)" value={e.score} onChange={(v) => set({ score: v })} placeholder="8.4 CGPA" />
              </div>
              {d.education.length > 1 &&
                removeBtn(() => update((y) => ({ ...y, education: y.education.filter((_, j) => j !== i) })), `Remove ${e.degree || `education ${i + 1}`}`)}
            </div>
          );
        })}
        {addBtn("Add education", () => update((y) => ({ ...y, education: [...y.education, blankEducation()] })))}
      </div>
    </>,
    <>
      <StepHead
        title="Skills"
        description={`Type a skill and press Enter. Keep the ${MAX_SKILLS} that matter most for your target role.`}
        action={
          <Button variant="secondary" size="sm" disabled={skillSugs.busy} onClick={() => void suggestSkills()}>
            {skillSugs.busy ? <Loader2 className="animate-spin" aria-hidden /> : <Sparkles aria-hidden />}
            {skillSugs.busy ? "Reading your resume…" : "Suggest from my resume"}
          </Button>
        }
      />
      <TagInput label="Skills" value={d.skills} onChange={setSkills} placeholder="Python, Kubernetes, Terraform" max={MAX_SKILLS} />
      <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
        <span className="tabular-nums" role="status">
          {d.skills.length} of {MAX_SKILLS} skills
        </span>
        {d.skills.length > MAX_SKILLS && (
          <Button variant="link" size="sm" className="h-auto px-0 py-0" onClick={() => void trimSkills()}>
            Keep the best {MAX_SKILLS}
          </Button>
        )}
        {d.skills.length === MAX_SKILLS && <span>Your list is full. Remove one to add another.</span>}
      </div>
      <TagSuggestions title="In your resume but not in this list" items={unlisted(skillSugs.items)} reasons={skillSugs.reasons} disabled={skillsFull} onAdd={addSkill} />
      <TagSuggestions title={`Left out to stay within ${MAX_SKILLS}`} items={unlisted(d.moreSkills ?? [])} disabled={skillsFull} onAdd={addSkill} />
      <TagSuggestions
        title={`Often asked for in ${skillSugs.role} jobs. Add one only if you have used it`}
        items={unlisted(skillSugs.related)}
        disabled={skillsFull}
        onAdd={addSkill}
      />
    </>,
    <>
      <StepHead title="Projects" description="Only the name is required. The organisation or client, dates, your role, responsibilities and skills are optional." />
      <div className="flex flex-col gap-4">
        {d.projects.map((x, i) => {
          const set = (v: Partial<typeof x>) => update((y) => ({ ...y, projects: y.projects.map((z, j) => (j === i ? { ...z, ...v } : z)) }));
          return (
            <div key={i} className={cn(insetBox, "space-y-3")}>
              <div className={grid2}>
                <F id={`p${i}a`} label="Project name" value={x.name} onChange={(v) => set({ name: v })} />
                <F id={`p${i}o`} label="Organisation / client" value={x.org} onChange={(v) => set({ org: v })} placeholder="Standard Chartered" />
                <F id={`p${i}b`} label="Your role" value={x.role} onChange={(v) => set({ role: v })} />
                <span aria-hidden className="hidden sm:block" />
                <Field id={`p${i}c`} label="Start">
                  <MonthInput id={`p${i}c`} value={x.start} onChange={(v) => set({ start: v })} />
                </Field>
                <Field id={`p${i}d`} label="End">
                  <MonthInput id={`p${i}d`} value={x.end} disabled={x.current} onChange={(v) => set({ end: v })} />
                  <CurrentBox checked={x.current} onChange={(on) => set({ current: on, end: on ? "" : x.end })} label="Ongoing project" />
                </Field>
              </div>
              <Field label="Responsibilities">
                <RichList label={`Responsibilities on ${x.name || `project ${i + 1}`}`} value={x.responsibilities} onChange={(v) => set({ responsibilities: v })} placeholder="One responsibility per line" />
              </Field>
              <Field id={`p${i}f`} label="Skills used">
                <TagInput id={`p${i}f`} label="Skills used" value={x.skills} onChange={(v) => set({ skills: v })} placeholder="Type a skill and press Enter" />
                <TagSuggestions
                  title="From your skills"
                  items={d.skills.filter((s) => !x.skills.some((k) => k.toLowerCase() === s.toLowerCase())).slice(0, 12)}
                  onAdd={(s) => set({ skills: [...x.skills, s] })}
                />
              </Field>
              {removeBtn(() => update((y) => ({ ...y, projects: y.projects.filter((_, j) => j !== i) })), `Remove ${x.name || `project ${i + 1}`}`)}
            </div>
          );
        })}
        {addBtn("Add project", () => update((y) => ({ ...y, projects: [...y.projects, blankProject()] })))}
      </div>
    </>,
    <>
      <StepHead title="Certifications, languages & achievements" />
      <div className="flex flex-col gap-4">
        {(d.certifications.length ? d.certifications : [blankCertification()]).map((c, i) => {
          const set = (v: Partial<typeof c>) =>
            update((y) => {
              const list = y.certifications.length ? y.certifications : [blankCertification()];
              return { ...y, certifications: list.map((z, j) => (j === i ? { ...z, ...v } : z)) };
            });
          return (
            <div key={i} className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <F id={`c${i}1`} label="Certification" value={c.name} onChange={(v) => set({ name: v })} />
              <F id={`c${i}2`} label="Issuer" value={c.issuer} onChange={(v) => set({ issuer: v })} />
              <F id={`c${i}3`} label="Year" value={c.year} onChange={(v) => set({ year: v })} />
            </div>
          );
        })}
        {addBtn("Add certification", () => update((y) => ({ ...y, certifications: [...y.certifications, blankCertification()] })), "sm")}
        <Field id="c4" label="Languages">
          <TagInput id="c4" label="Languages" value={d.languages} onChange={(v) => update((x) => ({ ...x, languages: v }))} placeholder="English, Tamil, Hindi" />
        </Field>
        <Field label="Achievements & awards">
          <RichList label="Achievements and awards" value={d.achievements} onChange={(v) => update((x) => ({ ...x, achievements: v }))} placeholder="One achievement or award per line" />
        </Field>
      </div>
    </>,
    <>
      <StepHead title="Review & done" description="Check your resume once, then scan it against a job." />
      <div className="grid grid-cols-1 items-start gap-4 2xl:grid-cols-2">
        <div className={cn(insetBox, "space-y-3")}>
          <div className="flex items-center gap-3.5">
            <FitRing score={sc} size={76} band={sc >= 80 ? "good" : "fair"} caption="ATS readiness" />
            <div className="min-w-0">
              <p className="font-semibold text-fg">{analysis?.ats.grade || readinessGrade(sc)}</p>
              <p className="text-sm text-muted">
                {d.experience.length} roles · {d.skills.length} skills · template {t.name}
              </p>
            </div>
          </div>
          <ul className="space-y-1.5 text-sm">
            {(analysis?.ats.checks ?? []).map((c) => {
              const go = CHECK_STEP[c.id];
              return (
                <li key={c.id} className="flex items-start gap-2">
                  <span role="img" aria-label={c.ok ? "Passed" : "Needs a fix"} className={cn("mt-0.5 inline-flex", c.ok ? "text-success-fg" : "text-warning-fg")}>
                    {c.ok ? <CircleCheck className="size-4" aria-hidden /> : <TriangleAlert className="size-4" aria-hidden />}
                  </span>
                  <span className={cn("min-w-0 flex-1", c.ok ? "text-muted" : "text-fg")}>
                    {c.label}
                    {!c.ok && go !== undefined && (
                      <Button variant="link" className="ml-1.5 h-auto px-0 text-xs" onClick={() => setStep(go)}>
                        {`Fix in ${BUILDER_STEPS[go]}`}
                      </Button>
                    )}
                  </span>
                </li>
              );
            })}
          </ul>
          <p className="text-xs text-muted">
            AI fixes the summary length, action verbs, spelling and numbers (it leaves [placeholders] for your real figures). Contact
            details, LinkedIn and education come from you: use the links above.
          </p>
          <Button variant="secondary" size="sm" disabled={!!ai.busy} onClick={() => ai.run("fix_all", d)}>
            {ai.busy === "fix_all" ? <Loader2 className="animate-spin" aria-hidden /> : <Sparkles aria-hidden />}
            {ai.busy === "fix_all" ? "Working…" : "Fix the flagged items"}
          </Button>
          <Switch
            className="items-start pt-1"
            checked={open}
            onChange={(e) => {
              const on = e.target.checked;
              setOpen(on);
              patch({ open_to_employers: on })
                .then(() =>
                  toast.success(
                    on
                      ? "Employers on Skora can now find this resume"
                      : "This resume is hidden from employers. Employers who already contacted you keep a copy for 180 days.",
                  ),
                )
                .catch((error) => {
                  setOpen(!on);
                  toast.error(errorMessage(error));
                });
            }}
            label="Let employers on Skora find this resume. Employers who already contacted you keep a copy for 180 days."
          />
        </div>
        <div className="space-y-3 rounded-lg border border-primary/25 bg-primary-soft p-4">
          <h3 className="flex items-center gap-2 text-base font-semibold text-fg">
            <Zap className="size-4 text-primary-soft-fg" aria-hidden />
            Done? Scan it against a job
          </h3>
          <p className="text-sm text-body">
            Your resume is selected automatically. Enter the target job title and the job description, run the ATS scan, then open the full report.
          </p>
          <Button size="lg" className="w-full" onClick={openScan}>
            <ScanSearch aria-hidden />
            {editing ? "Done · Scan again" : "Done · Scan my resume"}
          </Button>
          <p className="text-xs text-body">
            Prefer the full form?{" "}
            <Button
              variant="link"
              className="h-auto px-0 text-xs"
              onClick={() =>
                void run("audit", async () => {
                  const rid = await ensureId();
                  await resumeApi.update(rid, { data: latest.current.data });
                  const state: AuditPrefill = { resumeText: toPlainText(latest.current.data), resumeId: rid };
                  toast.success("Resume saved. It's filled into New Audit");
                  navigate("/audits/new", { state });
                })
              }
            >
              Open it in New Audit
            </Button>
          </p>
        </div>
      </div>
    </>,
  ];

  const hubLink = (to: string, label: string) => (
    <Link className={buttonVariants({ variant: "secondary" })} to={to}>
      <ArrowLeft aria-hidden />
      {label}
    </Link>
  );

  const head = editing ? (
    <PageHeader
      title={`Edit resume: ${title}`}
      description={
        lastAudit ? (
          <>
            Last scanned for <span className="font-semibold text-fg">{lastAudit.title}</span> · {lastAudit.overall}% overall · {lastAudit.version_label}. Change
            anything, then Review & done and scan again.
          </>
        ) : (
          "Not scanned yet. Change anything, then Review & done and scan it against a job."
        )
      }
      actions={
        <>
          {hubLink("/dashboard", "Application Hub")}
          {lastAudit && (
            <Link className={buttonVariants({ variant: "secondary" })} to={`/audits/${lastAudit.id}`}>
              <ChartColumn aria-hidden />
              Open last report
            </Link>
          )}
          <Button onClick={openScan}>
            <Check aria-hidden />
            Done · Scan again
          </Button>
        </>
      }
    />
  ) : (
    <PageHeader
      title="Resume builder"
      description="Build a resume step by step. It's saved to your account and can be used in any audit."
      actions={
        <>
          {hubLink(fromNewAudit ? "/audits/new" : "/dashboard", fromNewAudit ? "Back to New Audit" : "Application Hub")}
          <Button onClick={openScan}>
            <Check aria-hidden />
            Done · Scan my resume
          </Button>
        </>
      }
    />
  );

  return (
    <>
      {head}
      {pdfDialog}
      {editing && !replace ? (
        <div className={cn("mb-5 flex flex-col gap-3 rounded-lg border p-3 pl-4 text-sm sm:flex-row sm:items-center sm:justify-between", pastelCallout.lavender)}>
          <p className="flex items-start gap-2">
            <PencilLine className="mt-0.5 size-4 shrink-0" aria-hidden />
            You're editing a saved resume. Changes save automatically; the last report stays as it was until you scan again.
          </p>
          <Button variant="secondary" size="sm" className="shrink-0 self-start sm:self-auto" onClick={() => setReplace(true)}>
            <Replace aria-hidden />
            Replace content from a file or LinkedIn
          </Button>
        </div>
      ) : (
        <StartCard
          src={src}
          onSrc={setSrc}
          busy={busy}
          editing={editing}
          onUpload={(file) =>
            run("upload", async () => {
              if (file.size > RESUME_UPLOAD_MAX_BYTES) throw new Error("That file is over 5 MB");
              const out = await resumeApi.importUpload(file);
              const n = normalize(out.data);
              fill(n, `Read ${file.name}: found ${n.experience.length} roles and ${n.skills.length} skills. Check each step below.`, "upload");
            })
          }
          onPaste={(text) =>
            run("paste", async () => {
              const out = await resumeApi.importText(text);
              fill(out.data, "Sections detected and filled into the form. Check each step below.", "paste");
            })
          }
          onSample={() => fill(sampleData(), "Sample content loaded", "sample")}
          onBlank={() => fill({ ...profileBlank(), experience: [blankExperience()] }, "Blank form ready, with your name and email from your profile", "form")}
          onLinkedin={(url) =>
            run("linkedin", async () => {
              const out = await resumeApi.importLinkedin(url);
              fill(
                { ...d, ...out.data, personal: { ...d.personal, ...(out.data.personal ?? {}) } },
                out.note || "Imported name and headline from your public LinkedIn page. Add the rest below.",
                "linkedin",
              );
            })
          }
          onSaved={(kind, n) =>
            run("saved", async () => {
              if (kind === "r") {
                if (!editing) {
                  navigate(`/resumes/${n}/edit`);
                  toast.success("Saved resume opened in the builder");
                  return;
                }
                fill((await resumeApi.get(n)).data, "Saved resume opened in the builder", "copy");
              } else {
                const audit = await api.getAudit(n);
                const v = audit.versions[audit.versions.length - 1];
                if (!v) throw new Error("That audit has no resume text");
                // Reading text with AI needs a live trial; without one the text is read here instead.
                const parsed = canScan ? (await resumeApi.importText(v.resume_text)).data : textToResumeData(v.resume_text);
                fill(parsed, "Saved resume opened in the builder", "paste");
              }
            })
          }
        />
      )}
      <TemplateCard
        data={d}
        choice={choice}
        recs={recs}
        onChange={changeTemplate}
        onBrowse={() => setGallery(true)}
        onPdf={pdf}
        onWord={() => downloadResumeDocx(d)}
        collapsible={editing}
      />
      <div className="grid grid-cols-1 items-start gap-5 md:grid-cols-[180px_minmax(0,1fr)] xl:grid-cols-[200px_minmax(0,1fr)_320px]" id="bform">
        <Card className="p-2 md:sticky md:top-[90px]">
          <nav aria-label="Builder steps" className="flex gap-0.5 overflow-x-auto md:flex-col">
            {BUILDER_STEPS.map((st, i) => {
              const done = stepDone(d, i);
              return (
                <button
                  key={st}
                  type="button"
                  aria-current={i === step ? "step" : undefined}
                  onClick={() => setStep(i)}
                  className={cn(
                    "relative flex shrink-0 items-center gap-2.5 whitespace-nowrap rounded-md px-2.5 py-2 text-left text-sm transition-colors md:whitespace-normal",
                    focusRing,
                    i === step ? "bg-primary-soft font-medium text-primary-soft-fg" : "text-body hover:bg-subtle hover:text-fg",
                  )}
                >
                  <span aria-hidden className={cn("size-2 shrink-0 rounded-full", done ? "bg-success" : "bg-line-strong")} />
                  {st}
                  {done && <span className="sr-only"> (complete)</span>}
                </button>
              );
            })}
          </nav>
        </Card>
        <Card className="min-w-0 p-5">
          {bodies[step]}
          <div className="sticky bottom-0 z-10 -mx-5 -mb-5 mt-6 flex items-center justify-between gap-3 rounded-b-lg border-t border-line bg-surface/95 px-5 py-3 backdrop-blur supports-[backdrop-filter]:bg-surface/85">
            <Button variant="secondary" className="shrink-0" disabled={step === 0} onClick={() => setStep(Math.max(0, step - 1))}>
              <ArrowLeft aria-hidden />
              Back
            </Button>
            <span className="min-w-0 truncate text-xs text-muted" role="status">
              {saved}
            </span>
            {step < LAST && (
              <Button className="shrink-0" onClick={() => setStep(step + 1)}>
                <span>
                  Next<span className="hidden sm:inline">: {BUILDER_STEPS[step + 1]}</span>
                </span>
                <ArrowRight aria-hidden />
              </Button>
            )}
          </div>
        </Card>
        <div className="hidden xl:block">
          <div className="mb-1.5 flex items-center justify-between text-sm">
            <span className="text-muted">Live preview · {t.name}</span>
            <Button variant="link" className="h-auto px-0 text-sm" onClick={() => setGallery(true)}>
              Change
            </Button>
          </div>
          <Thumb data={d} templateId={t.id} accent={choice.accent} font={choice.font} label={`Live preview in ${t.name}`} />
        </div>
      </div>

      <TemplateGallery
        open={gallery}
        onClose={() => setGallery(false)}
        data={d}
        current={choice.templateId}
        recs={recs}
        readiness={sc}
        onPick={(tid) => {
          changeTemplate({ template_id: tid, accent: null });
          setGallery(false);
          toast.success(`${getTemplate(tid).name} applied`);
        }}
      />
      <AiDiffDialog
        diff={ai.diff}
        onClose={() => ai.setDiff(null)}
        onAccept={(next) => {
          dirty.current = true;
          setData(next);
          ai.setDiff(null);
          toast.success("Applied. Your resume saves automatically.");
        }}
      />
      {scan && (
        <ScanDialog
          open
          onClose={() => setScan(null)}
          title={title || defaultTitle(d, user?.name)}
          data={d}
          templateId={choice.templateId}
          accent={choice.accent}
          font={choice.font}
          rescan={!!lastAudit}
          prefill={scan.prefill}
          ensureId={async () => {
            const rid = await ensureId();
            await resumeApi.update(rid, { data: latest.current.data });
            return rid;
          }}
          onScanned={() =>
            // Each job has its own audit, so the scanned one may not be the previous last scan: ask the API.
            void resumeApi.get(idRef.current ?? 0).then(
              (r) => setLastAudit(r.last_audit),
              () => undefined,
            )
          }
        />
      )}
    </>
  );
}

/** "1. Your resume": the five sources. */
function StartCard({
  src,
  onSrc,
  busy,
  editing,
  onUpload,
  onPaste,
  onSample,
  onBlank,
  onLinkedin,
  onSaved,
}: {
  src: Src;
  onSrc: (s: Src) => void;
  busy: string;
  editing: boolean;
  onUpload: (f: File) => void;
  onPaste: (text: string) => void;
  onSample: () => void;
  onBlank: () => void;
  onLinkedin: (url: string) => void;
  onSaved: (kind: "r" | "a", id: number) => void;
}) {
  const [paste, setPaste] = useState("");
  const [url, setUrl] = useState("");
  const [resumes, setResumes] = useState<ResumeSummary[] | null>(null);
  const [audits, setAudits] = useState<AuditSummary[]>([]);
  const [pick, setPick] = useState("");

  useEffect(() => {
    if (src !== "saved" || resumes) return;
    resumeApi.list().then(setResumes, () => setResumes([]));
    api.listAudits().then((all) => setAudits(unlinkedAudits(all)), () => setAudits([]));
  }, [src, resumes]);

  let body: ReactNode = null;
  if (src === "upload")
    body = (
      <label
        className="relative flex cursor-pointer flex-col items-center gap-2 rounded-xl border-[1.5px] border-dashed border-line-strong px-6 py-8 text-center transition-colors hover:border-primary hover:bg-subtle/50 focus-within:border-primary focus-within:ring-2 focus-within:ring-primary/25"
        htmlFor="bf"
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          const f = e.dataTransfer.files[0];
          if (f) onUpload(f);
        }}
      >
        <span className={cn("flex size-11 items-center justify-center rounded-full", pastelChip.lavender)}>
          {busy === "upload" ? <Loader2 className="size-5 animate-spin" aria-hidden /> : <FileUp className="size-5" aria-hidden />}
        </span>
        <span className="font-semibold text-fg">{busy === "upload" ? "Reading your resume…" : "Drop resume here, or click to browse"}</span>
        <span className="max-w-xl text-sm text-muted">
          PDF, DOCX, TXT or MD, up to 5 MB. LinkedIn "Save to PDF" files work too. Every section is detected and filled into the form below.
        </span>
        <input
          type="file"
          id="bf"
          className="sr-only"
          accept={RESUME_UPLOAD_ACCEPT}
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) onUpload(f);
            e.target.value = "";
          }}
        />
      </label>
    );
  else if (src === "paste")
    body = (
      <div className="space-y-3">
        <Field id="bp" label="Resume text">
          <Textarea id="bp" rows={6} placeholder="Paste the full resume text here…" value={paste} onChange={(e) => setPaste(e.target.value)} />
        </Field>
        <div className="flex justify-end">
          <Button
            disabled={busy === "paste"}
            onClick={() => (paste.trim().length < 30 ? toast.error("Paste at least 30 characters of the resume") : onPaste(paste))}
          >
            {busy === "paste" ? "Reading…" : "Fill the form from this text"}
          </Button>
        </div>
      </div>
    );
  else if (src === "form")
    body = (
      <div className="space-y-3">
        <p className="text-sm text-muted">Fill in each step below. Start blank, or begin from sample content to see how a finished resume looks.</p>
        <div className="flex flex-wrap gap-2.5">
          <Button variant="secondary" onClick={onSample}>
            Use sample content
          </Button>
          <Button onClick={onBlank}>Start blank form</Button>
        </div>
      </div>
    );
  else if (src === "linkedin")
    body = (
      <div className="space-y-2">
        <Label htmlFor="bl" className="block">
          LinkedIn profile URL
        </Label>
        <div className="flex gap-2.5">
          <Input id="bl" className="min-w-0 flex-1" placeholder="https://www.linkedin.com/in/your-name" value={url} onChange={(e) => setUrl(e.target.value)} />
          <Button
            disabled={busy === "linkedin"}
            onClick={() => (/linkedin\.com\/in\//i.test(url) ? onLinkedin(url.trim()) : toast.error("Enter a profile URL like https://www.linkedin.com/in/your-name"))}
          >
            {busy === "linkedin" ? "Importing…" : "Import"}
          </Button>
        </div>
        <p className="text-sm text-muted">
          LinkedIn shares only basic public details with other sites. For your full experience, open your LinkedIn profile →{" "}
          <span className="font-semibold text-fg">More → Save to PDF</span> and use <span className="font-semibold text-fg">Upload file</span>.
        </p>
      </div>
    );
  else
    body = (
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
        <Field id="bs" label="Saved resume">
          <Select id="bs" value={pick} onChange={(e) => setPick(e.target.value)} disabled={!resumes}>
            <option value="">{resumes ? "Choose a resume…" : "Loading…"}</option>
            {!!resumes?.length && (
              <optgroup label="Built here">
                {resumes.map((r) => (
                  <option key={r.id} value={`r:${r.id}`}>
                    {r.title}
                  </option>
                ))}
              </optgroup>
            )}
            {audits.length > 0 && (
              <optgroup label="From audits">
                {audits.map((a) => (
                  <option key={a.id} value={`a:${a.id}`}>
                    {a.title} · {a.latest.label}
                  </option>
                ))}
              </optgroup>
            )}
          </Select>
        </Field>
        <Button
          variant="secondary"
          disabled={!pick || busy === "saved"}
          onClick={() => {
            const [kind, raw] = pick.split(":");
            if (kind === "r" || kind === "a") onSaved(kind, Number(raw));
          }}
        >
          {busy === "saved" ? "Opening…" : "Open in the builder"}
        </Button>
      </div>
    );

  return (
    <Card className="mb-5">
      <CardHeader>
        <CardTitle>1. Your resume</CardTitle>
        <CardDescription>{editing ? "Replace this resume's content. Your template and scans stay." : "Upload a file or paste the text. You can edit it after upload."}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Resume source">
          {SRCS.map(([k, l, icon]) => (
            <Chip key={k} on={src === k} onClick={() => onSrc(k)}>
              {icon}
              {l}
            </Chip>
          ))}
        </div>
        {body}
      </CardContent>
    </Card>
  );
}

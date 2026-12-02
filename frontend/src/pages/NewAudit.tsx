import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowRight, CircleCheck, ClipboardPaste, FilePen, FolderOpen, Link2, ScanSearch, Upload, Wand2, type LucideIcon } from "lucide-react";
import { useCallback, useEffect, useId, useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { z } from "zod";

import { FileDrop } from "@/components/FileDrop";
import { ScanLockedNote, useCanScan } from "@/components/resume/access";
import { PageHeader } from "@/components/Layout";
import { Button, buttonVariants, focusRing } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, FieldError, Input, Label, Select, Textarea } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import { normalize, toPlainText, unlinkedAudits } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { AuditPrefill, ResumeSummary } from "@/lib/resumeTypes";
import { SAMPLE_JD, SAMPLE_RESUME, SAMPLE_TITLE } from "@/lib/samples";
import type { AuditSummary, FileCheck } from "@/lib/types";
import { cn } from "@/lib/utils";
import { useAudits } from "@/store/audits";
import { useAuth } from "@/store/auth";

// Same limits as backend/app/schemas.py, so most mistakes are caught before a round trip.
const MIN_TEXT = 30;
const MAX_TEXT = 60_000;
const longText = (what: string) =>
  z
    .string()
    .trim()
    .min(MIN_TEXT, `Paste at least ${MIN_TEXT} characters of the ${what}`)
    .max(MAX_TEXT, `Keep the ${what} under ${MAX_TEXT.toLocaleString()} characters`);

/** Whether pasted text is long enough to scan (the same minimum the form checks). */
const isReady = (text: string | undefined) => {
  const length = text?.trim().length ?? 0;
  return length >= MIN_TEXT && length <= MAX_TEXT;
};

function Ready({ on, label }: { on: boolean; label: string }) {
  return on ? (
    <span className="inline-flex items-center gap-1 text-xs font-semibold text-success-fg" role="status">
      <CircleCheck className="size-3.5" aria-hidden />
      {label} ready
    </span>
  ) : null;
}

function Steps({ resume, jd }: { resume: boolean; jd: boolean }) {
  const steps = [
    { n: 1, label: "Resume", done: resume },
    { n: 2, label: "Job description", done: jd },
    { n: 3, label: "Scan", done: false },
  ];
  const current = !resume ? 1 : !jd ? 2 : 3;
  return (
    <ol className="mb-6 flex flex-wrap items-center gap-2 text-sm" aria-label="Steps">
      {steps.map((step, i) => (
        <li key={step.n} className="flex items-center gap-2" aria-current={step.n === current ? "step" : undefined}>
          <span
            className={cn(
              "inline-flex size-6 items-center justify-center rounded-full border text-xs font-bold",
              step.done
                ? "border-transparent bg-pastel-mint text-pastel-mint-ink"
                : step.n === current
                  ? "border-primary bg-primary text-primary-fg"
                  : "border-line-strong text-muted",
            )}
          >
            {step.done ? <CircleCheck className="size-3.5" aria-hidden /> : step.n}
          </span>
          <span className={step.n === current ? "font-semibold text-fg" : "text-muted"}>{step.label}</span>
          {i < steps.length - 1 && <span className="text-faint" aria-hidden>·</span>}
        </li>
      ))}
    </ol>
  );
}

/** One resume-source toggle: a pill that turns the seeker's lavender accent when chosen. */
function SourceChip({ on, onClick, icon: Icon, label }: { on: boolean; onClick: () => void; icon: LucideIcon; label: string }) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={onClick}
      className={cn(
        "inline-flex h-8 items-center gap-1.5 rounded-full border px-3 text-xs font-semibold transition-colors",
        focusRing,
        on
          ? "border-pastel-lavender-ink/40 bg-pastel-lavender text-pastel-lavender-ink"
          : "border-line-strong bg-surface text-body hover:border-faint hover:bg-subtle hover:text-fg",
      )}
    >
      <Icon className="size-3.5" aria-hidden />
      {label}
    </button>
  );
}

type ResumeSrc = "upload" | "paste" | "form" | "linkedin" | "saved";
const RESUME_SOURCES: { value: ResumeSrc; label: string; icon: LucideIcon }[] = [
  { value: "upload", label: "Upload file", icon: Upload },
  { value: "paste", label: "Paste text", icon: ClipboardPaste },
  { value: "form", label: "Build with form", icon: FilePen },
  { value: "linkedin", label: "LinkedIn", icon: Link2 },
  { value: "saved", label: "Saved resume", icon: FolderOpen },
];

/** LinkedIn import and saved resumes (built in the resume builder, or from earlier audits) as resume text. `resumeId`
 * is set when the text is a builder resume's, so the audit links to it. */
function ResumeSourceBody({ src, onText }: { src: ResumeSrc; onText: (text: string, message: string, resumeId?: number) => void }) {
  const liId = useId();
  const savedId = useId();
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [resumes, setResumes] = useState<ResumeSummary[] | null>(null);
  const [audits, setAudits] = useState<AuditSummary[]>([]);
  const [pick, setPick] = useState("");

  useEffect(() => {
    if (src !== "saved" || resumes) return;
    resumeApi.list().then(setResumes, () => setResumes([]));
    api.listAudits().then((all) => setAudits(unlinkedAudits(all)), () => setAudits([]));
  }, [src, resumes]);

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    try {
      await fn();
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  if (src === "form")
    return (
      <div className="space-y-2 rounded-lg border border-line bg-canvas p-4">
        <p className="font-semibold text-fg">Build your resume step by step</p>
        <p className="text-sm text-muted">
          Personal info, summary, experience, education, skills, projects and certifications, with a live template preview and AI help. When
          you finish, scan it from the builder or bring the text back here.
        </p>
        <Link to="/resumes/new" state={{ from: "/audits/new" }} className={buttonVariants({ size: "sm" })}>
          Open the resume builder
          <ArrowRight aria-hidden />
        </Link>
      </div>
    );
  if (src === "linkedin")
    return (
      <div className="space-y-1.5">
        <Label htmlFor={liId}>LinkedIn profile URL</Label>
        <div className="flex flex-col gap-2.5 sm:flex-row">
          <Input id={liId} value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://www.linkedin.com/in/your-name" />
          <Button
            loading={busy}
            onClick={() =>
              /linkedin\.com\/in\//i.test(url)
                ? run(async () => {
                    const out = await resumeApi.importLinkedin(url.trim());
                    onText(toPlainText(normalize(out.data)), out.note || "Imported your public LinkedIn basics. Add the rest below.");
                  })
                : toast.error("Enter a profile URL like https://www.linkedin.com/in/your-name")
            }
          >
            Import
          </Button>
        </div>
        <p className="pt-1 text-sm text-muted">
          LinkedIn shares only basic public details with other sites. For your full experience, open your LinkedIn profile →{" "}
          <b className="text-fg">More → Save to PDF</b> and upload that PDF.
        </p>
      </div>
    );
  if (src === "saved")
    return (
      <div className="grid items-end gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor={savedId}>Saved resume</Label>
          <Select
            id={savedId}
            value={pick}
            onChange={(e) => setPick(e.target.value)}
            disabled={!resumes}
          >
            <option value="">{resumes ? "Choose a resume…" : "Loading…"}</option>
            {!!resumes?.length && (
              <optgroup label="Built in the resume builder">
                {resumes.map((r) => (
                  <option key={r.id} value={`r:${r.id}`}>
                    {r.title}
                  </option>
                ))}
              </optgroup>
            )}
            {audits.length > 0 && (
              <optgroup label="From earlier audits">
                {audits.map((a) => (
                  <option key={a.id} value={`a:${a.id}`}>
                    {a.title} · {a.latest.label}
                  </option>
                ))}
              </optgroup>
            )}
          </Select>
        </div>
        <Button
          variant="secondary"
          loading={busy}
          disabled={!pick}
          onClick={() =>
            run(async () => {
              const [kind, raw] = pick.split(":");
              const id = Number(raw);
              if (kind === "r") {
                const r = await resumeApi.get(id);
                onText(toPlainText(normalize(r.data)), `"${r.title}" filled in`, r.id);
              } else {
                const audit = await api.getAudit(id);
                const v = audit.versions[audit.versions.length - 1];
                if (v) onText(v.resume_text, `Resume from "${audit.title}" filled in`);
              }
            })
          }
        >
          Use this resume
        </Button>
      </div>
    );
  return null;
}

const schema = z.object({
  title: z.string().trim().min(2, "Enter the target job title").max(200),
  jd_text: longText("job description"),
  resume_text: longText("resume"),
});
type FormValues = z.infer<typeof schema>;

export default function NewAudit() {
  const createAudit = useAudits((s) => s.createAudit);
  const targetRole = useAuth((s) => s.user?.target_role ?? "");
  const navigate = useNavigate();
  const {
    register,
    handleSubmit,
    setValue,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { title: targetRole, jd_text: "", resume_text: "" },
  });
  const [jdText, resumeText] = [watch("jd_text"), watch("resume_text")];
  const [jdLength, resumeLength] = [jdText?.length ?? 0, resumeText?.length ?? 0];
  const [jdReady, resumeReady] = [isReady(jdText), isReady(resumeText)];
  const fill = useCallback(
    (field: keyof FormValues, value: string) => setValue(field, value, { shouldValidate: true, shouldDirty: true }),
    [setValue],
  );
  const canScan = useCanScan();
  // The saved builder resume the text came from; sent only while the text is still exactly that resume's.
  const [linked, setLinked] = useState<{ id: number; text: string } | null>(null);

  // The uploaded resume's layout checks (Resume health). Edits to the extracted text keep them, since the file is
  // still what gets sent; loading the sample or another upload replaces them.
  const [fileCheck, setFileCheck] = useState<FileCheck | null>(null);
  const [resumeSrc, setResumeSrc] = useState<ResumeSrc>(canScan ? "upload" : "paste");

  // Other pages (Resume builder, Resume review, Suggested jobs) open New Audit pre-filled via router state.
  const location = useLocation();
  useEffect(() => {
    const prefill = location.state as AuditPrefill | null;
    if (!prefill || typeof prefill !== "object") return;
    if (prefill.resumeText) {
      fill("resume_text", prefill.resumeText);
      setResumeSrc("paste");
      setFileCheck(null);
      setLinked(prefill.resumeId ? { id: prefill.resumeId, text: prefill.resumeText.trim() } : null);
    }
    if (prefill.jdTitle) fill("title", prefill.jdTitle);
    if (prefill.jdText) fill("jd_text", prefill.jdText);
    // Clearing the state re-runs this effect with nothing to do, so each prefill is applied once.
    navigate(location.pathname, { replace: true, state: null });
  }, [location.state, location.pathname, navigate, fill]);

  const onSubmit = async (values: FormValues) => {
    try {
      const resumeId = linked && linked.text === values.resume_text ? linked.id : undefined;
      const audit = await createAudit({ ...values, file_check: fileCheck, resume_id: resumeId });
      toast.success(`Scan complete: ${audit.versions[0]?.metrics.overall ?? 0}% overall match`);
      navigate(`/audits/${audit.id}`);
    } catch (error) {
      toast.error(errorMessage(error));
    }
  };

  const loadSample = () => {
    fill("title", SAMPLE_TITLE);
    fill("jd_text", SAMPLE_JD);
    fill("resume_text", SAMPLE_RESUME);
    setFileCheck(null);
    setLinked(null);
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate>
      <PageHeader
        title="Start a resume audit"
        description="Add your current technical resume and the target job requirements."
        actions={
          <Button variant="secondary" onClick={loadSample} title="Fill both boxes with a sample resume and job">
            <Wand2 aria-hidden />
            Load sample
          </Button>
        }
      />
      <Steps resume={resumeReady} jd={jdReady} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex flex-wrap items-center justify-between gap-2">
              1. Your resume <Ready on={resumeReady} label="Resume" />
            </CardTitle>
            <CardDescription>Upload a file or paste the text. You can edit it after upload.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap gap-2" role="group" aria-label="Resume source">
              {RESUME_SOURCES.map((s) => (
                <SourceChip key={s.value} on={resumeSrc === s.value} onClick={() => setResumeSrc(s.value)} icon={s.icon} label={s.label} />
              ))}
            </div>
            {resumeSrc === "upload" && !canScan && <ScanLockedNote className="text-sm text-muted [&_a]:font-semibold [&_a]:text-link" />}
            {resumeSrc === "upload" && canScan && (
              <FileDrop
                label="Drop resume here, or click to browse"
                onText={(text, _name, check) => {
                  fill("resume_text", text);
                  setFileCheck(check);
                  setLinked(null);
                }}
              />
            )}
            <ResumeSourceBody
              src={resumeSrc}
              onText={(text, message, resumeId) => {
                fill("resume_text", text);
                setFileCheck(null);
                setLinked(resumeId ? { id: resumeId, text: text.trim() } : null);
                toast.success(message);
              }}
            />
            <div className="space-y-1.5">
              <div className="flex justify-between gap-2">
                <Label htmlFor="resume_text">Resume text</Label>
                <span className="text-xs text-muted">{resumeLength.toLocaleString()} chars</span>
              </div>
              <Textarea
                id="resume_text"
                rows={14}
                placeholder="Paste the full resume text here…"
                aria-invalid={!!errors.resume_text}
                {...register("resume_text")}
              />
              <FieldError message={errors.resume_text?.message} />
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex flex-wrap items-center justify-between gap-2">
              2. Target job description <Ready on={jdReady} label="Job description" />
            </CardTitle>
            <CardDescription>The requirements section is where most of the keywords are.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="title">Target job title</Label>
              <Input
                id="title"
                placeholder="e.g. Principal Solutions Architect"
                aria-invalid={!!errors.title}
                {...register("title")}
              />
              <FieldError message={errors.title?.message} />
            </div>
            {canScan && <FileDrop label="Drop job description, or click to browse" onText={(text) => fill("jd_text", text)} />}
            <div className="space-y-1.5">
              <div className="flex justify-between gap-2">
                <Label htmlFor="jd_text">Job description</Label>
                <span className="text-xs text-muted">{jdLength.toLocaleString()} chars</span>
              </div>
              <Textarea
                id="jd_text"
                rows={10}
                placeholder="Paste the requirements, mandatory stack items and scope expectations…"
                aria-invalid={!!errors.jd_text}
                {...register("jd_text")}
              />
              <FieldError message={errors.jd_text?.message} />
            </div>
          </CardContent>
        </Card>
      </div>
      <div className="mt-6 flex flex-col items-end gap-2">
        <Button type="submit" size="lg" loading={isSubmitting} disabled={!canScan}>
          {!isSubmitting && <ScanSearch aria-hidden />}
          {isSubmitting ? "Scanning…" : "Scan my resume"}
        </Button>
        {!canScan && <ScanLockedNote className="text-sm text-muted [&_a]:font-semibold [&_a]:text-link" />}
        {isSubmitting && (
          <p role="status" className="text-sm text-muted">
            Checking every requirement against your resume. This usually takes a second or two.
          </p>
        )}
      </div>
    </form>
  );
}

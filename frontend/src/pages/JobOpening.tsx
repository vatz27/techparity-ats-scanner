import { ArrowLeft, ArrowRight, PenLine, Sparkles, Upload, Wand2 } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { RichTextEditor } from "@/components/RichTextEditor";
import { Button, buttonVariants } from "@/components/ui/button";
import { Badge, Card, Checkbox, Input, Label, Select } from "@/components/ui/primitives";
import { Tabs } from "@/components/ui/tabs";
import { api, errorMessage } from "@/lib/api";
import { COUNTRIES, SAMPLE_JOB, enhancedMessage, htmlToText, jobLocation, savedJobMessage, textToHtml, wordCount } from "@/lib/hiring";
import { hiringApi } from "@/lib/hiringApi";
import { JOB_STATUSES, type HiringJob, type HiringJobInput, type JobStatus } from "@/lib/hiringTypes";
import { cn } from "@/lib/utils";

interface Draft {
  role: string;
  client: string;
  country: string;
  city: string;
  status: JobStatus;
  expiry: string;
  years: string;
  skills: string;
  html: string;
  enhanced: boolean;
  posted: boolean;
  showCompany: boolean;
}

/** Preview blankDraft(). */
const blankDraft = (): Draft => ({
  role: "",
  client: "",
  country: "India",
  city: "",
  status: "Draft",
  expiry: "",
  years: "",
  skills: "",
  html: "",
  enhanced: false,
  posted: true,
  showCompany: true,
});

/** Preview jobToDraft(). */
const jobToDraft = (j: HiringJob): Draft => ({
  role: j.role,
  client: j.client ?? "",
  country: j.country,
  city: j.city ?? "",
  status: j.status,
  expiry: j.expiry_date ?? "",
  years: j.years === null ? "" : String(j.years),
  skills: j.skills ?? "",
  html: j.jd_html || textToHtml(j.jd_text),
  enhanced: j.enhanced,
  posted: j.posted,
  showCompany: j.show_company,
});

const STEPS = [
  { n: 1, label: "Role & location", on: true },
  { n: 2, label: "Job description", on: true },
  { n: 3, label: "Review", on: false },
] as const;

/** A labelled form field: label above, control, optional hint below. */
function Field({ id, label, hint, children }: { id: string; label: string; hint?: string; children: ReactNode }) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id} className="block">
        {label}
      </Label>
      {children}
      {hint && <p className="text-xs text-muted">{hint}</p>}
    </div>
  );
}

/** Port of the preview's V.newjob (new and edit), saving through /api/hiring/jobs. */
export default function JobOpening() {
  const { id } = useParams();
  const editId = id ? Number(id) : null;
  const navigate = useNavigate();
  const [d, setD] = useState<Draft>(blankDraft);
  const [jdMode, setJdMode] = useState<"write" | "upload">("write");
  const [busy, setBusy] = useState<"" | "enhance" | "upload" | "save">("");
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setJdMode("write");
    if (editId === null) {
      setD(blankDraft());
      return;
    }
    hiringApi.get(editId).then(
      (j) => setD(jobToDraft(j)),
      (e) => {
        toast.error(errorMessage(e));
        navigate("/hiring", { replace: true });
      },
    );
  }, [editId, navigate]);

  const set = (patch: Partial<Draft>) => setD((x) => ({ ...x, ...patch }));
  const text = htmlToText(d.html);
  const words = wordCount(text);

  const onFile = async (file: File | undefined) => {
    if (!file) return;
    setBusy("upload");
    try {
      const out = await api.fileText(file);
      set({ html: textToHtml(out.text), enhanced: false });
      setJdMode("write");
      toast(`Read ${out.filename} — check the text, then click Review`);
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy("");
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const enhance = async () => {
    if (text.length < 30) return void toast("Write or paste the job description first (at least a few lines)");
    setBusy("enhance");
    try {
      const out = await hiringApi.enhance({
        role: d.role.trim(),
        location: jobLocation(d.country, d.city),
        jd_html: d.html,
        skills: d.skills.trim() || undefined,
        years: d.years ? Number(d.years) : null,
      });
      set({ html: out.jd_html, enhanced: true });
      toast(enhancedMessage(out.mode));
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy("");
    }
  };

  const go = async () => {
    if (!d.role.trim()) return void toast("Enter the target role");
    if (text.length < 30) return void toast("Write or upload a job description (at least a few lines)");
    const data: HiringJobInput = {
      role: d.role.trim(),
      client: d.client.trim() || null,
      country: d.country,
      city: d.city.trim() || null,
      status: d.status,
      expiry_date: d.expiry || null,
      years: d.years.trim() === "" ? null : Number(d.years),
      skills: d.skills.trim() || null,
      jd_html: d.html,
      enhanced: d.enhanced,
      posted: d.posted,
      show_company: d.showCompany,
    };
    setBusy("save");
    try {
      const job = editId === null ? await hiringApi.create(data) : await hiringApi.update(editId, data);
      toast(savedJobMessage(job));
      navigate(`/hiring/jobs/${job.id}/review`);
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy("");
    }
  };

  return (
    <>
      <PageHeader
        title={editId === null ? "New job opening" : "Edit job opening"}
        description="Describe the role. TechParity reviews the job description, then ranks your candidate pool and suggests profiles."
        actions={
          <Link className={buttonVariants({ variant: "secondary" })} to="/hiring">
            <ArrowLeft aria-hidden />
            Hiring dashboard
          </Link>
        }
      />
      <ol className="mb-5 flex flex-wrap items-center gap-x-3 gap-y-2 text-sm font-semibold" aria-label="Steps">
        {STEPS.map((step, i) => (
          <li key={step.n} className={cn("inline-flex items-center gap-2", step.on ? "text-fg" : "text-muted")}>
            {i > 0 && <span aria-hidden className="mr-1 hidden h-px w-6 bg-line-strong sm:inline-block" />}
            <span
              className={cn(
                "inline-flex size-6 items-center justify-center rounded-full text-xs tabular-nums",
                step.on ? "bg-primary text-primary-fg" : "border border-line-strong text-muted",
              )}
              aria-hidden
            >
              {step.n}
            </span>
            {step.label}
          </li>
        ))}
      </ol>
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,340px)_minmax(0,1fr)]">
        <Card className="space-y-4 p-5">
          <Field id="nj-role" label="Target role">
            <Input id="nj-role" value={d.role} placeholder="e.g. Senior .NET Developer" onChange={(e) => set({ role: e.target.value })} />
          </Field>
          <Field id="nj-client" label="Client name">
            <Input id="nj-client" value={d.client} placeholder="e.g. Northwind Fintech" onChange={(e) => set({ client: e.target.value })} />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field id="nj-status" label="Job status">
              <Select id="nj-status" value={d.status} onChange={(e) => set({ status: e.target.value as JobStatus })}>
                {JOB_STATUSES.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </Select>
            </Field>
            <Field id="nj-expiry" label="Expiry date">
              <Input type="date" id="nj-expiry" value={d.expiry} onChange={(e) => set({ expiry: e.target.value })} />
            </Field>
          </div>
          <Field id="nj-years" label="Years of experience (optional)">
            <Input type="number" min={0} max={40} id="nj-years" value={d.years} placeholder="e.g. 6" onChange={(e) => set({ years: e.target.value })} />
          </Field>
          <Field id="nj-skills" label="Skills (optional, comma-separated)" hint="Added to the JD's must-haves when you review.">
            <Input id="nj-skills" value={d.skills} placeholder="e.g. C#, ASP.NET Core, Azure" onChange={(e) => set({ skills: e.target.value })} />
          </Field>
          <Field id="nj-country" label="Location · country">
            <Select id="nj-country" value={d.country} onChange={(e) => set({ country: e.target.value })}>
              {(COUNTRIES.includes(d.country) ? COUNTRIES : [d.country, ...COUNTRIES]).map((c) => (
                <option key={c}>{c}</option>
              ))}
            </Select>
          </Field>
          <Field id="nj-city" label="City (optional)">
            <Input id="nj-city" value={d.city} placeholder="e.g. Chennai" onChange={(e) => set({ city: e.target.value })} />
          </Field>
          <div className="space-y-1">
            <Checkbox label="Post to job seekers" checked={d.posted} onChange={(e) => set({ posted: e.target.checked })} />
            <p className="pl-6 text-xs text-muted">Job seekers on TechParity see this job in Job openings while it is Open and not expired, and can apply.</p>
          </div>
          <div className="space-y-1">
            <Checkbox label="Show company name" checked={d.showCompany} onChange={(e) => set({ showCompany: e.target.checked })} />
            <p className="pl-6 text-xs text-muted">Job seekers see the client name (or yours). Off: they see "Confidential company".</p>
          </div>
          <Button
            variant="secondary"
            className="w-full"
            onClick={() => {
              setD({ ...blankDraft(), ...SAMPLE_JOB, expiry: d.expiry, html: SAMPLE_JOB.jd_html });
              setJdMode("write");
            }}
          >
            <Wand2 aria-hidden />
            Try a sample JD
          </Button>
        </Card>
        <Card className="min-w-0 p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <Label id="nj-jd-label" className="text-base font-semibold">
              Job description
            </Label>
            <Tabs
              label="How to add the job description"
              value={jdMode}
              onChange={setJdMode}
              items={[
                {
                  value: "write",
                  label: (
                    <span className="inline-flex items-center gap-1.5">
                      <PenLine className="size-3.5" aria-hidden />
                      Write / paste
                    </span>
                  ),
                },
                {
                  value: "upload",
                  label: (
                    <span className="inline-flex items-center gap-1.5">
                      <Upload className="size-3.5" aria-hidden />
                      Upload file
                    </span>
                  ),
                },
              ]}
            />
          </div>
          {jdMode === "upload" ? (
            <div role="tabpanel" aria-label="Upload file">
              <label
                className={
                  "mt-3 flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed border-pastel-mint-ink/35 bg-pastel-mint/40 " +
                  "px-4 py-10 text-center transition-colors hover:border-pastel-mint-ink/60 hover:bg-pastel-mint/70 " +
                  "focus-within:ring-2 focus-within:ring-primary focus-within:ring-offset-2 focus-within:ring-offset-surface"
                }
                htmlFor="nj-file"
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  void onFile(e.dataTransfer.files[0]);
                }}
              >
                <span className="flex size-11 items-center justify-center rounded-full bg-pastel-mint text-pastel-mint-ink">
                  <Upload className="size-5" aria-hidden />
                </span>
                <b className="font-semibold text-fg">{busy === "upload" ? "Reading the file…" : "Drop the JD here or click to choose"}</b>
                <span className="text-sm text-muted">PDF, DOCX or TXT · up to 5 MB. The text opens in the editor so you can format and check it.</span>
              </label>
              <input type="file" id="nj-file" ref={fileRef} className="sr-only" accept=".pdf,.docx,.txt,.md" onChange={(e) => void onFile(e.target.files?.[0])} />
            </div>
          ) : (
            <div role="tabpanel" aria-label="Write or paste">
              <RichTextEditor
                id="nj-jd"
                labelledBy="nj-jd-label"
                value={d.html}
                onChange={(html) => set({ html })}
                placeholder="Write or paste the job description: about the company, responsibilities, requirements, benefits…"
                toolbarEnd={
                  <Button size="sm" variant="secondary" id="nj-enhance" loading={busy === "enhance"} onClick={() => void enhance()}>
                    {busy !== "enhance" && <Sparkles aria-hidden />}
                    {busy === "enhance" ? "Enhancing…" : "Enhance with AI"}
                  </Button>
                }
              />
              <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
                <span>{words} words · use bold for headings and bullet lists for duties and skills</span>
                {d.enhanced && (
                  <Badge tone="mint">
                    <Sparkles className="size-3" aria-hidden />
                    Enhanced · review before posting
                  </Badge>
                )}
              </div>
            </div>
          )}
        </Card>
      </div>
      <div className="mt-5 flex flex-wrap items-center justify-end gap-2">
        <Link className={buttonVariants({ variant: "secondary" })} to="/hiring">
          Cancel
        </Link>
        <Button size="lg" loading={busy === "save"} onClick={() => void go()}>
          Review
          <ArrowRight aria-hidden />
        </Button>
      </div>
    </>
  );
}

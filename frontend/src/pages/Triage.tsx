import { ClipboardCopy, ListChecks, Plus, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { ScoreBadge } from "@/components/ScoreBadge";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label, Textarea } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { ApiError, api, errorMessage } from "@/lib/api";
import { CONCURRENCY, MAX_JOBS, commonGaps, rankResults, runPool, toCsv, yearsChip, yearsOf } from "@/lib/triage";
import type { Audit, TriageResult, TriageVerdict } from "@/lib/types";
import { useAudits } from "@/store/audits";

// Same limits as backend/app/schemas.py.
const MIN_TEXT = 30;
const MAX_TEXT = 60_000;

const VERDICT_TONE: Record<TriageVerdict, "good" | "indigo" | "fair" | "poor"> = {
  "Apply now": "good",
  "Tailor first": "indigo",
  Stretch: "fair",
  Skip: "poor",
};

interface Job {
  key: number;
  title: string;
  jd: string;
}

interface Row {
  job: Job;
  /** 1-based position in the list the user entered, so a row can be found after ranking. */
  number: number;
  state: "queued" | "running" | "done" | "error";
  result?: TriageResult;
  error?: string;
}

let nextKey = 1;
const emptyJob = (): Job => ({ key: nextKey++, title: "", jd: "" });
// An audit title needs at least 2 characters.
const jobTitle = (row: Row) => (row.job.title.trim().length >= 2 ? row.job.title.trim() : `Job ${row.number}`);
/** "6.5 / 7+ yrs · 0.5y short" from the result's years summary; nothing on servers without it. */
function YearsChip({ result }: { result: TriageResult }) {
  const y = yearsOf(result);
  const text = yearsChip(y);
  if (!text) return null;
  return (
    <Badge tone={y?.verdict === "short" ? "poor" : y?.verdict ? "good" : "neutral"} title="Relevant years against the years the job asks for">
      {text}
    </Badge>
  );
}

const isDone = (row: Row): row is Row & { result: TriageResult } => row.state === "done" && !!row.result;

/** Why the batch can't run yet, or null. `resume` is the text, or why there is no saved one. */
function problemOf(resume: string | undefined | "none" | "pick", jobs: Job[]): string | null {
  if (resume === "none") return "You have no saved audits yet. Paste a resume instead";
  if (resume === "pick") return "Pick a saved resume";
  if (!resume || resume.length < MIN_TEXT) return `Paste at least ${MIN_TEXT} characters of your resume`;
  if (resume.length > MAX_TEXT) return `Keep the resume under ${MAX_TEXT.toLocaleString()} characters`;
  if (!jobs.length) return "Paste at least one job description";
  if (jobs.some((job) => job.jd.trim().length < MIN_TEXT || job.jd.length > MAX_TEXT))
    return `Each job description needs ${MIN_TEXT} to ${MAX_TEXT.toLocaleString()} characters`;
  return null;
}

function useSavedResume(auditId: number | null) {
  const { summaries, summariesLoaded, loadSummaries, loadAudit } = useAudits();
  const [audit, setAudit] = useState<Audit | null>(null);

  useEffect(() => {
    if (!summariesLoaded) loadSummaries().catch((error) => toast.error(errorMessage(error)));
  }, [summariesLoaded, loadSummaries]);

  useEffect(() => {
    setAudit(null);
    if (auditId !== null) loadAudit(auditId).then(setAudit, (error) => toast.error(errorMessage(error)));
  }, [auditId, loadAudit]);

  return { summaries, summariesLoaded, audit };
}

export default function Triage() {
  const navigate = useNavigate();
  const createAudit = useAudits((s) => s.createAudit);
  const [source, setSource] = useState<"saved" | "paste">("saved");
  const [auditId, setAuditId] = useState<number | null>(null);
  const [versionLabel, setVersionLabel] = useState("");
  const [pasted, setPasted] = useState("");
  const [jobs, setJobs] = useState<Job[]>(() => [emptyJob(), emptyJob()]);
  const [rows, setRows] = useState<Row[]>([]);
  // The resume the current results were scanned against, for "Open full audit" after the inputs change.
  const [batchResume, setBatchResume] = useState("");
  const [running, setRunning] = useState(false);
  const [opening, setOpening] = useState<number | null>(null);
  const quotaHit = useRef(false);
  const { summaries, summariesLoaded, audit } = useSavedResume(source === "saved" ? auditId : null);

  useEffect(() => {
    if (auditId === null && summaries[0]) setAuditId(summaries[0].id);
  }, [auditId, summaries]);
  useEffect(() => setVersionLabel(audit?.versions.at(-1)?.label ?? ""), [audit]);

  const resumeText = source === "paste" ? pasted.trim() : audit?.versions.find((v) => v.label === versionLabel)?.resume_text;
  const filled = jobs.filter((job) => job.jd.trim());
  const problem = problemOf(source === "saved" && !audit ? (summariesLoaded && !summaries.length ? "none" : "pick") : resumeText, filled);

  const setJob = (key: number, patch: Partial<Job>) => setJobs((all) => all.map((job) => (job.key === key ? { ...job, ...patch } : job)));
  const updateRow = (number: number, patch: Partial<Row>) =>
    setRows((all) => all.map((row) => (row.number === number ? { ...row, ...patch } : row)));

  const run = async () => {
    const resume = source === "paste" ? { resume_text: pasted } : audit ? { audit_id: audit.id, version_label: versionLabel } : null;
    if (!resume || !resumeText) return;
    const batch = filled.map((job, i): Row => ({ job, number: i + 1, state: "queued" }));
    quotaHit.current = false;
    setRows(batch);
    setBatchResume(resumeText);
    setRunning(true);
    await runPool(batch, CONCURRENCY, async (row) => {
      if (quotaHit.current) {
        updateRow(row.number, { state: "error", error: "Not scanned: today's triage limit is used up" });
        return;
      }
      updateRow(row.number, { state: "running" });
      try {
        const result = await api.triageScan({ ...resume, jd_text: row.job.jd, title: row.job.title.trim() || undefined });
        updateRow(row.number, { state: "done", result });
      } catch (error) {
        if (error instanceof ApiError && error.status === 429) {
          quotaHit.current = true;
          toast.error(error.message, { id: "triage-quota" });
        }
        updateRow(row.number, { state: "error", error: errorMessage(error) });
      }
    });
    setRunning(false);
  };

  const ranked = useMemo(() => {
    const done = rankResults(rows.filter(isDone));
    return [...done, ...rows.filter((row) => !isDone(row))];
  }, [rows]);
  const results = rows.filter(isDone).map((row) => row.result);
  const gaps = commonGaps(results);
  const finished = rows.filter((row) => row.state === "done" || row.state === "error").length;

  const copyCsv = async () => {
    try {
      await navigator.clipboard.writeText(toCsv(rankResults(rows.filter(isDone)).map((row) => ({ title: jobTitle(row), result: row.result }))));
      toast.success("Copied as CSV");
    } catch {
      toast.error("Your browser blocked the clipboard");
    }
  };

  const openAudit = async (row: Row) => {
    setOpening(row.number);
    try {
      const created = await createAudit({ title: jobTitle(row), jd_text: row.job.jd, resume_text: batchResume });
      navigate(`/audits/${created.id}`);
    } catch (error) {
      toast.error(errorMessage(error));
      setOpening(null);
    }
  };

  return (
    <div>
      <PageHeader
        title="Apply-or-Skip Triage"
        description={`Check up to ${MAX_JOBS} jobs against one resume. Job descriptions are scanned and not saved.`}
      />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <Card>
          <CardHeader>
            <CardTitle>1. Your resume</CardTitle>
            <CardDescription>Use a version from a saved audit, or paste a resume.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex gap-2" role="group" aria-label="Resume source">
              <Button size="sm" variant={source === "saved" ? "default" : "secondary"} aria-pressed={source === "saved"} onClick={() => setSource("saved")}>
                Saved version
              </Button>
              <Button size="sm" variant={source === "paste" ? "default" : "secondary"} aria-pressed={source === "paste"} onClick={() => setSource("paste")}>
                Paste text
              </Button>
            </div>
            {source === "saved" ? (
              <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto]">
                <div className="space-y-1.5">
                  <Label htmlFor="triage-audit">Audit</Label>
                  <select
                    id="triage-audit"
                    className="h-10 w-full rounded-md border border-input bg-slate-950/70 px-3 text-sm text-slate-100"
                    value={auditId ?? ""}
                    onChange={(e) => setAuditId(Number(e.target.value))}
                    disabled={!summaries.length}
                  >
                    {summaries.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.title}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="triage-version">Version</Label>
                  <select
                    id="triage-version"
                    className="h-10 w-full rounded-md border border-input bg-slate-950/70 px-3 text-sm text-slate-100"
                    value={versionLabel}
                    onChange={(e) => setVersionLabel(e.target.value)}
                    disabled={!audit}
                  >
                    {audit?.versions.map((v) => (
                      <option key={v.label} value={v.label}>
                        {v.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            ) : (
              <div className="space-y-1.5">
                <Label htmlFor="triage-resume">Resume text</Label>
                <Textarea id="triage-resume" rows={12} placeholder="Paste the full resume text here…" value={pasted} onChange={(e) => setPasted(e.target.value)} />
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>2. Job descriptions</CardTitle>
            <CardDescription>One job per box. The title is optional.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {jobs.map((job, i) => (
              <div key={job.key} className="space-y-2 rounded-md border border-slate-800 p-3">
                <div className="flex items-center gap-2">
                  <Input aria-label={`Job ${i + 1} title`} placeholder={`Job ${i + 1} title (optional)`} value={job.title} maxLength={200} onChange={(e) => setJob(job.key, { title: e.target.value })} />
                  {jobs.length > 1 && (
                    <Button variant="ghost" size="icon" aria-label={`Remove job ${i + 1}`} onClick={() => setJobs((all) => all.filter((j) => j.key !== job.key))}>
                      <X />
                    </Button>
                  )}
                </div>
                <Textarea aria-label={`Job ${i + 1} description`} rows={4} placeholder="Paste the job description…" value={job.jd} onChange={(e) => setJob(job.key, { jd: e.target.value })} />
              </div>
            ))}
            <Button variant="secondary" size="sm" disabled={jobs.length >= MAX_JOBS} onClick={() => setJobs((all) => [...all, emptyJob()])}>
              <Plus aria-hidden />
              Add a job ({jobs.length}/{MAX_JOBS})
            </Button>
          </CardContent>
        </Card>
      </div>

      <div className="mt-6 flex flex-col items-end gap-2">
        <Button size="lg" loading={running} disabled={!!problem} onClick={run}>
          {!running && <ListChecks aria-hidden />}
          {running ? `Triaging ${finished} of ${rows.length}…` : `Triage ${filled.length || ""} ${filled.length === 1 ? "job" : "jobs"}`}
        </Button>
        {problem && <p className="text-sm text-slate-400">{problem}</p>}
      </div>

      {rows.length > 0 && (
        <Card className="mt-6 overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-5 py-4">
            <h2 className="font-semibold text-white">Ranked jobs</h2>
            <Button variant="secondary" size="sm" disabled={!results.length} onClick={copyCsv}>
              <ClipboardCopy aria-hidden />
              Copy as CSV
            </Button>
          </div>
          {gaps.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 border-b border-border px-5 py-3 text-sm">
              <span className="font-semibold text-slate-300">Common gaps across these jobs:</span>
              {gaps.map((gap) => (
                <Badge key={gap.label} tone="poor">
                  {gap.label}: missing in {gap.count} of {results.length}
                </Badge>
              ))}
            </div>
          )}
          {/* Below md the 8-column table is too wide, so each job is a stacked card. */}
          <ul className="divide-y divide-border md:hidden" aria-live="polite" aria-label="Jobs ranked by verdict">
            {ranked.map((row) => (
              <li key={row.number} className="space-y-2 px-5 py-4">
                <p className="font-medium text-white">{jobTitle(row)}</p>
                {row.result ? (
                  <>
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone={VERDICT_TONE[row.result.verdict]}>{row.result.verdict}</Badge>
                      <YearsChip result={row.result} />
                    </div>
                    <p className="text-xs text-slate-400">{row.result.why}</p>
                    <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm">
                      <dt className="text-slate-400">Recruiter view</dt>
                      <dd><ScoreBadge value={row.result.recruiter} /></dd>
                      <dt className="text-slate-400">ATS view</dt>
                      <dd><ScoreBadge value={row.result.ats} /></dd>
                      <dt className="text-slate-400">Must-haves</dt>
                      <dd>{row.result.must_met}/{row.result.must_total}</dd>
                      <dt className="text-slate-400">Domain fit</dt>
                      <dd className="capitalize">{row.result.domain_fit}</dd>
                      <dt className="text-slate-400">Wording risks</dt>
                      <dd>{row.result.wording_risk_count}</dd>
                    </dl>
                    <Button variant="link" size="sm" loading={opening === row.number} disabled={opening !== null} onClick={() => openAudit(row)}>
                      Open full audit<span className="sr-only">: {jobTitle(row)}</span>
                    </Button>
                  </>
                ) : (
                  <p className={row.state === "error" ? "text-sm text-rose-300" : "text-sm text-slate-400"}>
                    {row.state === "error" ? row.error : row.state === "running" ? "Scanning…" : "Queued"}
                  </p>
                )}
              </li>
            ))}
          </ul>
          <Table className="hidden md:table">
            <caption className="sr-only">Jobs ranked by verdict</caption>
            <THead>
              <tr>
                <TH>Job</TH>
                <TH>Verdict</TH>
                <TH>Recruiter view</TH>
                <TH>ATS view</TH>
                <TH>Must-haves</TH>
                <TH>Domain fit</TH>
                <TH>Wording risks</TH>
                <TH className="text-right">Action</TH>
              </tr>
            </THead>
            <TBody aria-live="polite">
              {ranked.map((row) => (
                <TR key={row.number}>
                  <TD className="font-medium text-white">{jobTitle(row)}</TD>
                  {row.result ? (
                    <>
                      <TD className="min-w-[16rem]">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge tone={VERDICT_TONE[row.result.verdict]}>{row.result.verdict}</Badge>
                          <YearsChip result={row.result} />
                        </div>
                        <p className="mt-1 text-xs text-slate-400">{row.result.why}</p>
                      </TD>
                      <TD>
                        <ScoreBadge value={row.result.recruiter} />
                      </TD>
                      <TD>
                        <ScoreBadge value={row.result.ats} />
                      </TD>
                      <TD className="whitespace-nowrap">
                        {row.result.must_met}/{row.result.must_total}
                      </TD>
                      <TD className="capitalize">{row.result.domain_fit}</TD>
                      <TD>{row.result.wording_risk_count}</TD>
                      <TD className="text-right">
                        <Button variant="link" size="sm" loading={opening === row.number} disabled={opening !== null} onClick={() => openAudit(row)}>
                          Open full audit<span className="sr-only">: {jobTitle(row)}</span>
                        </Button>
                      </TD>
                    </>
                  ) : (
                    <TD colSpan={7} className={row.state === "error" ? "text-rose-300" : "text-slate-400"}>
                      {row.state === "error" ? row.error : row.state === "running" ? "Scanning…" : "Queued"}
                    </TD>
                  )}
                </TR>
              ))}
            </TBody>
          </Table>
        </Card>
      )}
    </div>
  );
}

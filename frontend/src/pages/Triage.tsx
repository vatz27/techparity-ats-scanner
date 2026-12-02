import { ClipboardCopy, ExternalLink, ListChecks, Plus, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { ScanLockedNote, useCanScan } from "@/components/resume/access";
import { ScoreBadge } from "@/components/ScoreBadge";
import { Button } from "@/components/ui/button";
import { Tooltip } from "@/components/ui/icon-action";
import {
  Badge,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Input,
  Label,
  Select,
  StatusChip,
  Textarea,
  type BadgeTone,
} from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { ApiError, api, errorMessage } from "@/lib/api";
import { normalize, toPlainText } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { ResumeSummary, ScanOut, TriagePrefill } from "@/lib/resumeTypes";
import { CONCURRENCY, MAX_JOBS, commonGaps, rankResults, runPool, toCsv, yearsChip, yearsOf } from "@/lib/triage";
import type { Audit, AuditInput, TriageResult, TriageVerdict } from "@/lib/types";
import { useAudits } from "@/store/audits";

// Same limits as backend/app/schemas.py.
const MIN_TEXT = 30;
const MAX_TEXT = 60_000;

const VERDICT_TONE: Record<TriageVerdict, BadgeTone> = {
  "Apply now": "success",
  "Tailor first": "primary",
  Stretch: "warning",
  Skip: "danger",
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
    <Badge tone={y?.verdict === "short" ? "danger" : y?.verdict ? "success" : "neutral"} title="Relevant years against the years the job asks for">
      {text}
    </Badge>
  );
}

/** A row still waiting, scanning, or failed: a status chip, with the error beside it. */
function RowState({ row }: { row: Row }) {
  if (row.state === "error")
    return (
      <span className="flex flex-wrap items-center gap-2">
        <StatusChip tone="danger">Failed</StatusChip>
        <span className="text-sm text-danger-fg">{row.error}</span>
      </span>
    );
  return <StatusChip tone={row.state === "running" ? "info" : "neutral"}>{row.state === "running" ? "Scanning…" : "Queued"}</StatusChip>;
}

const isDone = (row: Row): row is Row & { result: TriageResult } => row.state === "done" && !!row.result;

/** Why the batch can't run yet, or null. `resume` is the text, or why there is no saved one. */
function problemOf(resume: string | undefined | "none" | "pick", jobs: Job[]): string | null {
  if (resume === "none") return "You have no saved resumes or audits yet. Paste a resume instead";
  if (resume === "pick") return "Pick a saved resume";
  if (!resume || resume.length < MIN_TEXT) return `Paste at least ${MIN_TEXT} characters of your resume`;
  if (resume.length > MAX_TEXT) return `Keep the resume under ${MAX_TEXT.toLocaleString()} characters`;
  if (!jobs.length) return "Paste at least one job description";
  if (jobs.some((job) => job.jd.trim().length < MIN_TEXT || job.jd.length > MAX_TEXT))
    return `Each job description needs ${MIN_TEXT} to ${MAX_TEXT.toLocaleString()} characters`;
  return null;
}

/** A 429 (today's limit) or 402 (trial ended): every later row would fail the same way, so they aren't sent. */
export const stopsBatch = (error: unknown) => error instanceof ApiError && (error.status === 429 || error.status === 402);

/**
 * The audit "Open full audit" opens. A batch from a builder resume goes through the resume-linked scan (as the
 * builder's Scan dialog does), which reuses that resume's audit for the same title and JD or makes one; a pasted
 * resume or an audit version gets a new audit. Returns the audit id.
 */
export async function auditFor(
  job: { title: string; jd: string },
  batch: { text: string; resumeId?: number },
  deps: {
    createAudit: (input: AuditInput) => Promise<{ id: number }>;
    scan: (id: number, input: { title: string; jd_text: string }) => Promise<ScanOut>;
  },
): Promise<number> {
  if (batch.resumeId === undefined) return (await deps.createAudit({ title: job.title, jd_text: job.jd, resume_text: batch.text })).id;
  const out = await deps.scan(batch.resumeId, { title: job.title, jd_text: job.jd.trim() });
  useAudits.setState({ summariesLoaded: false });
  return out.audit_id;
}

/** The saved resumes to triage with: builder resumes ("r:<id>") and audits ("a:<id>"). */
function useBuilderResumes() {
  const [resumes, setResumes] = useState<ResumeSummary[] | null>(null);
  useEffect(() => {
    resumeApi.list().then(setResumes, () => setResumes([]));
  }, []);
  return resumes;
}

function useBuilderText(resumeId: number | null) {
  const [text, setText] = useState<{ id: number; text: string } | null>(null);
  useEffect(() => {
    if (resumeId === null) return;
    resumeApi.get(resumeId).then(
      (r) => setText({ id: r.id, text: toPlainText(normalize(r.data)) }),
      (error) => toast.error(errorMessage(error)),
    );
  }, [resumeId]);
  return text?.id === resumeId ? text.text : undefined;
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
  const prefill = useLocation().state as TriagePrefill | null;
  const canScan = useCanScan();
  const createAudit = useAudits((s) => s.createAudit);
  const [source, setSource] = useState<"saved" | "paste">("saved");
  // "r:<id>" for a builder resume, "a:<id>" for an audit; a role's "Triage jobs" link picks its resume.
  const [pick, setPick] = useState(prefill?.resumeId ? `r:${prefill.resumeId}` : "");
  const [kind, rawId] = pick.split(":");
  const auditId = kind === "a" ? Number(rawId) : null;
  const builderId = kind === "r" ? Number(rawId) : null;
  const [versionLabel, setVersionLabel] = useState("");
  const [pasted, setPasted] = useState("");
  const [jobs, setJobs] = useState<Job[]>(() => [{ ...emptyJob(), title: prefill?.role ?? "" }, emptyJob()]);
  const [rows, setRows] = useState<Row[]>([]);
  // The resume the current results were scanned against, for "Open full audit" after the inputs change.
  const [batchResume, setBatchResume] = useState<{ text: string; resumeId?: number }>({ text: "" });
  const [running, setRunning] = useState(false);
  const [opening, setOpening] = useState<number | null>(null);
  const quotaHit = useRef(false);
  const { summaries, summariesLoaded, audit } = useSavedResume(source === "saved" ? auditId : null);
  const builderResumes = useBuilderResumes();
  const builderText = useBuilderText(source === "saved" ? builderId : null);

  useEffect(() => {
    if (pick) return;
    if (builderResumes?.[0]) setPick(`r:${builderResumes[0].id}`);
    else if (builderResumes && summaries[0]) setPick(`a:${summaries[0].id}`);
  }, [pick, builderResumes, summaries]);
  useEffect(() => setVersionLabel(audit?.versions.at(-1)?.label ?? ""), [audit]);

  const savedText = builderId !== null ? builderText : audit?.versions.find((v) => v.label === versionLabel)?.resume_text;
  const resumeText = source === "paste" ? pasted.trim() : savedText;
  const filled = jobs.filter((job) => job.jd.trim());
  const nothingSaved = summariesLoaded && builderResumes !== null && !summaries.length && !builderResumes.length;
  const problem = problemOf(source === "saved" && !savedText ? (nothingSaved ? "none" : "pick") : resumeText, filled);

  const setJob = (key: number, patch: Partial<Job>) => setJobs((all) => all.map((job) => (job.key === key ? { ...job, ...patch } : job)));
  const updateRow = (number: number, patch: Partial<Row>) =>
    setRows((all) => all.map((row) => (row.number === number ? { ...row, ...patch } : row)));

  const run = async () => {
    const fromBuilder = source === "saved" && builderId !== null;
    const resume =
      source === "paste" || fromBuilder
        ? { resume_text: source === "paste" ? pasted : resumeText ?? "" }
        : audit
          ? { audit_id: audit.id, version_label: versionLabel }
          : null;
    if (!resume || !resumeText) return;
    const batch = filled.map((job, i): Row => ({ job, number: i + 1, state: "queued" }));
    quotaHit.current = false;
    setRows(batch);
    setBatchResume({ text: resumeText, resumeId: fromBuilder ? (builderId ?? undefined) : undefined });
    setRunning(true);
    await runPool(batch, CONCURRENCY, async (row) => {
      if (quotaHit.current) {
        updateRow(row.number, { state: "error", error: "Not scanned: triage stopped at the error above" });
        return;
      }
      updateRow(row.number, { state: "running" });
      try {
        const result = await api.triageScan({ ...resume, jd_text: row.job.jd, title: row.job.title.trim() || undefined });
        updateRow(row.number, { state: "done", result });
      } catch (error) {
        if (stopsBatch(error)) {
          quotaHit.current = true;
          toast.error(errorMessage(error), { id: "triage-quota" });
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
      const id = await auditFor({ title: jobTitle(row), jd: row.job.jd }, batchResume, { createAudit, scan: resumeApi.scan });
      navigate(`/audits/${id}`);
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
            <CardDescription>Use a saved resume or a version from a saved audit, or paste a resume.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex gap-2" role="group" aria-label="Resume source">
              <Button size="sm" variant={source === "saved" ? "default" : "secondary"} aria-pressed={source === "saved"} onClick={() => setSource("saved")}>
                Saved resume
              </Button>
              <Button size="sm" variant={source === "paste" ? "default" : "secondary"} aria-pressed={source === "paste"} onClick={() => setSource("paste")}>
                Paste text
              </Button>
            </div>
            {source === "saved" ? (
              <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto]">
                <div className="space-y-1.5">
                  <Label htmlFor="triage-audit">Resume</Label>
                  <Select
                    id="triage-audit"
                    value={pick}
                    onChange={(e) => setPick(e.target.value)}
                    disabled={!summaries.length && !builderResumes?.length}
                  >
                    {!!builderResumes?.length && (
                      <optgroup label="Built in the resume builder">
                        {builderResumes.map((r) => (
                          <option key={r.id} value={`r:${r.id}`}>
                            {r.title}
                          </option>
                        ))}
                      </optgroup>
                    )}
                    {summaries.length > 0 && (
                      <optgroup label="From audits">
                        {summaries.map((s) => (
                          <option key={s.id} value={`a:${s.id}`}>
                            {s.title}
                          </option>
                        ))}
                      </optgroup>
                    )}
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="triage-version">Version</Label>
                  <Select
                    id="triage-version"
                    className="sm:w-32"
                    value={versionLabel}
                    onChange={(e) => setVersionLabel(e.target.value)}
                    disabled={!audit || builderId !== null}
                  >
                    {!audit && <option value="">{builderId !== null ? "Latest" : "–"}</option>}
                    {audit?.versions.map((v) => (
                      <option key={v.label} value={v.label}>
                        {v.label}
                      </option>
                    ))}
                  </Select>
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
              <div key={job.key} className="space-y-2 rounded-lg border border-line bg-canvas p-3">
                <div className="flex items-center gap-2">
                  <Input aria-label={`Job ${i + 1} title`} placeholder={`Job ${i + 1} title (optional)`} value={job.title} maxLength={200} onChange={(e) => setJob(job.key, { title: e.target.value })} />
                  {jobs.length > 1 && (
                    <Tooltip label="Remove job" align="end">
                      <Button variant="ghost" size="icon" aria-label={`Remove job ${i + 1}`} onClick={() => setJobs((all) => all.filter((j) => j.key !== job.key))}>
                        <X aria-hidden />
                      </Button>
                    </Tooltip>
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
        <Button size="lg" loading={running} disabled={!!problem || !canScan} onClick={run}>
          {!running && <ListChecks aria-hidden />}
          {running ? `Triaging ${finished} of ${rows.length}…` : `Triage ${filled.length || ""} ${filled.length === 1 ? "job" : "jobs"}`}
        </Button>
        {!canScan && <ScanLockedNote className="text-sm text-muted [&_a]:font-semibold [&_a]:text-link" />}
        {problem && <p className="text-sm text-muted">{problem}</p>}
      </div>

      {rows.length > 0 && (
        <Card className="mt-6 overflow-hidden">
          <CardHeader
            className="border-b border-line"
            actions={
              <Button variant="secondary" size="sm" disabled={!results.length} onClick={copyCsv}>
                <ClipboardCopy aria-hidden />
                Copy as CSV
              </Button>
            }
          >
            <CardTitle>Ranked jobs</CardTitle>
            <CardDescription>
              {running ? `Scanned ${finished} of ${rows.length}.` : `${results.length} of ${rows.length} scanned.`} Best verdict first.
            </CardDescription>
          </CardHeader>
          {gaps.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 border-b border-line bg-canvas px-5 py-3 text-sm">
              <span className="font-semibold text-fg">Common gaps across these jobs:</span>
              {gaps.map((gap) => (
                <Badge key={gap.label} tone="danger">
                  {gap.label}: missing in {gap.count} of {results.length}
                </Badge>
              ))}
            </div>
          )}
          {/* Below md the 8-column table is too wide, so each job is a stacked card. */}
          <ul className="divide-y divide-line md:hidden" aria-live="polite" aria-label="Jobs ranked by verdict">
            {ranked.map((row) => (
              <li key={row.number} className="space-y-2 px-5 py-4">
                <p className="font-semibold text-fg">{jobTitle(row)}</p>
                {row.result ? (
                  <>
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusChip tone={VERDICT_TONE[row.result.verdict]}>{row.result.verdict}</StatusChip>
                      <YearsChip result={row.result} />
                    </div>
                    <p className="text-xs text-muted">{row.result.why}</p>
                    <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-sm">
                      <dt className="text-muted">Recruiter view</dt>
                      <dd><ScoreBadge value={row.result.recruiter} /></dd>
                      <dt className="text-muted">ATS view</dt>
                      <dd><ScoreBadge value={row.result.ats} /></dd>
                      <dt className="text-muted">Must-haves</dt>
                      <dd className="tabular-nums text-fg">{row.result.must_met}/{row.result.must_total}</dd>
                      <dt className="text-muted">Domain fit</dt>
                      <dd className="capitalize text-fg">{row.result.domain_fit}</dd>
                      <dt className="text-muted">Wording risks</dt>
                      <dd className="tabular-nums text-fg">{row.result.wording_risk_count}</dd>
                    </dl>
                    <Button variant="secondary" size="sm" loading={opening === row.number} disabled={opening !== null} onClick={() => openAudit(row)}>
                      {opening !== row.number && <ExternalLink aria-hidden />}
                      Open full audit<span className="sr-only">: {jobTitle(row)}</span>
                    </Button>
                  </>
                ) : (
                  <RowState row={row} />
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
                  <TD className="min-w-[8rem] font-semibold text-fg">{jobTitle(row)}</TD>
                  {row.result ? (
                    <>
                      <TD className="min-w-[16rem]">
                        <div className="flex flex-wrap items-center gap-2">
                          <StatusChip tone={VERDICT_TONE[row.result.verdict]}>{row.result.verdict}</StatusChip>
                          <YearsChip result={row.result} />
                        </div>
                        <p className="mt-1 text-xs text-muted">{row.result.why}</p>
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
                        <Button variant="secondary" size="sm" loading={opening === row.number} disabled={opening !== null} onClick={() => openAudit(row)}>
                          {opening !== row.number && <ExternalLink aria-hidden />}
                          Open full audit<span className="sr-only">: {jobTitle(row)}</span>
                        </Button>
                      </TD>
                    </>
                  ) : (
                    <TD colSpan={7}>
                      <RowState row={row} />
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

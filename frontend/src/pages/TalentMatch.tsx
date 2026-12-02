import {
  ArrowLeft,
  Briefcase,
  Copy,
  Download,
  Eye,
  EyeOff,
  FileSearch,
  Loader2,
  RefreshCw,
  Save,
  Search,
  SearchX,
  Target,
  Upload,
  UsersRound,
  Wand2,
} from "lucide-react";
import { useCallback, useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { FileDrop } from "@/components/FileDrop";
import { EmptyState, PageHeader } from "@/components/Layout";
import { AdvisoryBanner } from "@/components/talent/AdvisoryBanner";
import { CandidateDrawer } from "@/components/talent/CandidateDrawer";
import { CandidateRow } from "@/components/talent/CandidateRow";
import { JdSuggestions } from "@/components/talent/JdSuggestions";
import { ThresholdChips } from "@/components/talent/ThresholdChips";
import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { FilterBar } from "@/components/ui/page";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label, Select, StatCard, Textarea, type StatTone } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { Tabs } from "@/components/ui/tabs";
import { ApiError, errorMessage } from "@/lib/api";
import { formatYears } from "@/lib/experience";
import { textToHtml } from "@/lib/hiring";
import { hiringApi } from "@/lib/hiringApi";
import type { HiringJob } from "@/lib/hiringTypes";
import { SAMPLE_JD, SAMPLE_TITLE } from "@/lib/samples";
import {
  SORTS,
  candidateName,
  commonMissing,
  employerLabel,
  filterByThreshold,
  sortCandidates,
  thresholdCounts,
  toTalentCsv,
  type SortKey,
} from "@/lib/talent";
import type { CandidateDetail, MatchCandidate } from "@/lib/talentTypes";
import { pastelCallout } from "@/lib/reportTone";
import { cn, slugify } from "@/lib/utils";
import { useTalent } from "@/store/talent";

// Same limits as the triage JD (backend schemas).
const MIN_TEXT = 30;
const MAX_TEXT = 60_000;
const MAX_COMPARE = 3;

type Tab = "candidates" | "suggestions" | "tailored";

/** Colours the JD quality stat like the audit report's scores. */
const qualityTone = (q: number): StatTone => (q >= 75 ? "success" : q >= 50 ? "warning" : "danger");

/** A plain text-link button (no navigation). */
const linkButton = "rounded-sm font-medium text-link hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary";

function download(filename: string, text: string) {
  const url = URL.createObjectURL(new Blob([`﻿${text}`], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** The skill a candidate is credited for through an equivalent ("OpenShift ≈ Kubernetes" → "kubernetes"). */
const equivalentTarget = (s: string) => (s.split("≈")[1] ?? s).trim().toLowerCase();

function CompareTable({ candidates, blind }: { candidates: MatchCandidate[]; blind: boolean }) {
  const terms = useMemo(() => {
    const seen = new Map<string, string>();
    for (const c of candidates) {
      for (const t of c.missing_must) seen.set(t.toLowerCase(), t);
      for (const t of c.matched) if (!seen.has(t.toLowerCase())) seen.set(t.toLowerCase(), t);
    }
    return [...seen.values()].slice(0, 20);
  }, [candidates]);

  const cell = (c: MatchCandidate, term: string) => {
    const key = term.toLowerCase();
    if (c.matched.some((t) => t.toLowerCase() === key)) return <span className="font-medium text-success-fg">✓ Has</span>;
    if (c.equivalent.some((t) => equivalentTarget(t) === key)) return <span className="font-medium text-warning-fg">≈ Equivalent</span>;
    if (c.missing_must.some((t) => t.toLowerCase() === key)) return <span className="font-medium text-danger-fg">✕ Missing</span>;
    return <span className="text-faint">–</span>;
  };

  const rows: { label: string; render: (c: MatchCandidate) => ReactNode }[] = [
    { label: "Fit", render: (c) => `${c.overall}% · ${employerLabel(c.verdict, c.overall)}` },
    { label: "Must-haves met", render: (c) => `${c.must_met}/${c.must_total}` },
    { label: "Relevant years", render: (c) => formatYears(c.years.relevant) },
    { label: "Total years", render: (c) => formatYears(c.years.total) },
    {
      label: "Years asked",
      render: (c) =>
        c.years.required === null ? "–" : c.years.verdict === "short" ? `${c.years.required}+ (short ${c.years.short_by}y)` : `${c.years.required}+ ✓`,
    },
    ...terms.map((term) => ({ label: term, render: (c: MatchCandidate) => cell(c, term) })),
  ];

  return (
    <Table className="min-w-[420px]">
      <caption className="sr-only">Side-by-side comparison</caption>
      <THead>
        <tr>
          <TH>Need</TH>
          {candidates.map((c) => (
            <TH key={c.resume_id}>{candidateName(c, blind)}</TH>
          ))}
        </tr>
      </THead>
      <TBody>
        {rows.map((row) => (
          <TR key={row.label}>
            <TH scope="row" className="font-medium text-muted">
              {row.label}
            </TH>
            {candidates.map((c) => (
              <TD key={c.resume_id} className="py-2.5">
                {row.render(c)}
              </TD>
            ))}
          </TR>
        ))}
      </TBody>
    </Table>
  );
}

export default function TalentMatch() {
  const { pool, loadPool, lastJd, result, matching, runMatch, loadDetail, updateResume, blind, setBlind, threshold, setThreshold } =
    useTalent();
  const [title, setTitle] = useState(lastJd?.title ?? "");
  const [jd, setJd] = useState(lastJd?.jd_text ?? "");
  const [editing, setEditing] = useState(!result);
  const [tab, setTab] = useState<Tab>("candidates");
  const [sort, setSort] = useState<SortKey>("fit");
  const [compare, setCompare] = useState<number[]>([]);
  const [compareOpen, setCompareOpen] = useState(false);
  const [jdOpen, setJdOpen] = useState(false);
  const [openId, setOpenId] = useState<number | null>(null);
  const [detail, setDetail] = useState<CandidateDetail | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const titleId = useId();
  const jdId = useId();
  const sortId = useId();

  useEffect(() => {
    loadPool().catch((error) => toast.error(errorMessage(error)));
  }, [loadPool]);

  const find = useCallback(
    async (text: string, roleTitle: string, location?: string) => {
      try {
        await runMatch({ title: roleTitle, jd_text: text, location });
        setEditing(false);
        setTab("candidates");
        setCompare([]);
      } catch (error) {
        const message =
          error instanceof ApiError && error.status === 503
            ? "The matching engine is not available right now. Try again in a minute."
            : errorMessage(error);
        toast.error(message, { id: "talent-match" });
      }
    },
    [runMatch],
  );

  // /hire?job=<id>: fill the role and JD from that job opening (once per job), then rank it once the pool is known
  // to have resumes: an empty pool never runs, so it never uses quota.
  const [params] = useSearchParams();
  const jobParam = Number(params.get("job"));
  const prefilled = useRef<number | null>(null);
  const [job, setJob] = useState<HiringJob | null>(null);
  const [autoRun, setAutoRun] = useState<HiringJob | null>(null);
  const [savingJob, setSavingJob] = useState(false);
  useEffect(() => {
    if (!Number.isInteger(jobParam) || jobParam <= 0 || prefilled.current === jobParam) return;
    prefilled.current = jobParam;
    hiringApi.get(jobParam).then(
      (found) => {
        setJob(found);
        setTitle(found.role);
        setJd(found.jd_text);
        if (found.jd_text.trim().length >= MIN_TEXT) setAutoRun(found);
      },
      (error) => toast.error(errorMessage(error)),
    );
  }, [jobParam]);
  useEffect(() => {
    if (!autoRun || pool === null) return;
    setAutoRun(null);
    if (pool.total > 0) void find(autoRun.jd_text, autoRun.role, autoRun.location);
  }, [autoRun, pool, find]);

  const jdChanged = job !== null && jd.trim() !== job.jd_text.trim();
  const saveToJob = async () => {
    if (!job) return;
    setSavingJob(true);
    try {
      const saved = await hiringApi.update(job.id, { jd_html: textToHtml(jd) });
      setJob(saved);
      setJd(saved.jd_text);
      toast.success(`Saved the JD to "${saved.role}"`);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setSavingJob(false);
    }
  };
  const jobNote = job && (
    <div className="flex flex-wrap items-center gap-2">
      <span className="text-xs text-muted">
        {jdChanged ? `Your edits are used for this match only; the job "${job.role}" is unchanged until you save them to it.` : `JD from the job "${job.role}".`}
      </span>
      {jdChanged && (
        <Button variant="secondary" size="sm" disabled={jd.trim().length < MIN_TEXT} loading={savingJob} onClick={() => void saveToJob()}>
          {!savingJob && <Save aria-hidden />}
          Save to job
        </Button>
      )}
    </div>
  );

  const poolEmpty = pool !== null && pool.total === 0;
  const trimmed = jd.trim();
  const problem =
    trimmed.length < MIN_TEXT
      ? `Paste at least ${MIN_TEXT} characters of the job description`
      : jd.length > MAX_TEXT
        ? `Keep the job description under ${MAX_TEXT.toLocaleString()} characters`
        : poolEmpty
          ? "Add resumes to your candidate pool first"
          : null;

  const rerun = (text = jd) => void find(text, title, job?.location);

  const addedAt = useMemo(() => Object.fromEntries((pool?.resumes ?? []).map((r) => [r.id, r.created_at])), [pool]);
  const candidates = result?.candidates ?? [];
  const sorted = useMemo(() => sortCandidates(candidates, sort, addedAt), [candidates, sort, addedAt]);
  const filtered = useMemo(() => filterByThreshold(sorted, threshold), [sorted, threshold]);
  const counts = useMemo(() => thresholdCounts(candidates), [candidates]);
  const gaps = useMemo(() => commonMissing(candidates, 4).filter((g) => g.share >= 0.5), [candidates]);
  const rankOf = useMemo(() => {
    const ranked = sortCandidates(candidates, "fit");
    return new Map(ranked.map((c, i) => [c.resume_id, i + 1]));
  }, [candidates]);
  const openCandidate = candidates.find((c) => c.resume_id === openId) ?? null;
  const compared = candidates.filter((c) => compare.includes(c.resume_id));

  const open = (id: number) => {
    setOpenId(id);
    setDetail(null);
    setDetailError(null);
    loadDetail(id).then(
      (d) => setDetail(d),
      (error) => setDetailError(errorMessage(error)),
    );
  };

  const toggleCompare = (id: number) =>
    setCompare((all) => (all.includes(id) ? all.filter((x) => x !== id) : all.length >= MAX_COMPARE ? all : [...all, id]));

  const exportCsv = () => {
    if (!result) return;
    download(`talent-match-${slugify(result.jd.title || title || "role") || "role"}.csv`, toTalentCsv(sorted, blind));
    toast.success(`Exported ${sorted.length} candidates`);
  };

  const copyTailored = async () => {
    if (!result) return;
    try {
      await navigator.clipboard.writeText(result.review.tailored_jd);
      toast.success("Tailored JD copied");
    } catch {
      toast.error("Your browser blocked the clipboard");
    }
  };

  const showInput = editing || (!result && !matching);

  const blindButton = (
    <Button variant="secondary" size="sm" aria-pressed={blind} onClick={() => setBlind(!blind)}>
      {blind ? <EyeOff aria-hidden /> : <Eye aria-hidden />}
      Blind mode {blind ? "on" : "off"}
    </Button>
  );

  return (
    <>
      <PageHeader
        title="Talent Match"
        description="Rank the resumes you uploaded against one job description. Every score shows why."
        actions={
          <Link className={buttonVariants({ variant: "secondary" })} to="/hiring">
            <ArrowLeft aria-hidden />
            Hiring dashboard
          </Link>
        }
      />
      <AdvisoryBanner />

      {showInput && (
        <Card>
          <CardHeader>
            <CardTitle>1. The role</CardTitle>
            <CardDescription>Paste the job description. It is used for this match only.</CardDescription>
            {jobNote}
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor={titleId} className="block">
                Role title
              </Label>
              <Input id={titleId} placeholder="e.g. Senior Java Developer" maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <Label htmlFor={jdId}>Job description</Label>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    setTitle(SAMPLE_TITLE);
                    setJd(SAMPLE_JD);
                  }}
                >
                  <Wand2 aria-hidden />
                  Sample JD
                </Button>
              </div>
              <Textarea
                id={jdId}
                rows={12}
                className="font-sans text-sm"
                placeholder="Paste the full job description…"
                value={jd}
                onChange={(e) => setJd(e.target.value)}
              />
              <p className="text-xs tabular-nums text-muted">{jd.length.toLocaleString()} characters</p>
            </div>
            <FileDrop label="Or drop the JD file here" onText={(text) => setJd(text)} />
            {poolEmpty && (
              <div className={cn("flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3 pl-4 text-sm", pastelCallout.butter)} role="status">
                <span>Your candidate pool is empty. Upload resumes before matching.</span>
                <Link className={buttonVariants({ variant: "secondary", size: "sm" })} to="/hire/candidates">
                  <Upload aria-hidden />
                  Add resumes
                </Link>
              </div>
            )}
            <div className="flex flex-wrap items-center gap-3">
              <Button size="lg" disabled={!!problem} loading={matching} onClick={() => rerun()}>
                {!matching && <Search aria-hidden />}
                {matching ? "Ranking…" : "Find matching candidates"}
              </Button>
              {result && (
                <Button variant="ghost" onClick={() => setEditing(false)}>
                  Back to results
                </Button>
              )}
              {problem && trimmed.length > 0 && <span className="text-xs text-muted">{problem}</span>}
            </div>
          </CardContent>
        </Card>
      )}

      {!showInput && matching && (
        <p className="flex items-center gap-2 text-muted" role="status">
          <Loader2 className="size-4 animate-spin" aria-hidden />
          Ranking candidates…
        </p>
      )}

      {!showInput && !matching && result && (
        <>
          <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                <h2 className="text-lg font-semibold text-fg">{result.jd.title || title || "This role"}</h2>
                <button type="button" className={cn(linkButton, "text-sm")} onClick={() => setJdOpen(true)}>
                  View JD
                </button>
              </div>
              <p className="text-sm text-muted">
                {result.jd.must_total} must-haves
                {result.skipped > 0 ? ` · ${result.skipped} resume${result.skipped === 1 ? "" : "s"} could not be scored` : ""}
              </p>
            </div>
            <Button variant="secondary" size="sm" onClick={() => setEditing(true)}>
              <ArrowLeft aria-hidden />
              Edit JD
            </Button>
          </div>

          <div className="mb-5 grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
            <StatCard
              label="JD quality"
              value={`${Math.round(result.review.quality)}/100`}
              valueTone={qualityTone(result.review.quality)}
              hint={`${result.review.suggestions.length} suggestions`}
              pastel="lavender"
              icon={<FileSearch />}
            />
            <StatCard
              label="Years asked"
              value={result.jd.years_required ? `${result.jd.years_required}+` : "–"}
              hint={result.review.level || undefined}
              pastel="peach"
              icon={<Briefcase />}
            />
            <StatCard label="Strong matches" value={counts[80]} hint="80% fit or more" pastel="mint" icon={<Target />} />
            <StatCard label="Pool size" value={candidates.length} hint="resumes ranked" pastel="sky" icon={<UsersRound />} />
          </div>

          <Tabs
            className="mb-4"
            label="Match results"
            value={tab}
            onChange={setTab}
            items={[
              { value: "candidates", label: `Candidates (${candidates.length})` },
              { value: "suggestions", label: `JD suggestions (${result.review.suggestions.length})` },
              { value: "tailored", label: "Tailored JD" },
            ]}
          />

          {tab === "candidates" && (
            <div role="tabpanel" aria-label="Candidates">
              {candidates.length === 0 ? (
                <EmptyState
                  icon={<UsersRound />}
                  title="No resumes to rank yet."
                  body="Add resumes to your candidate pool, then match them against this JD."
                  action={
                    <Link className={buttonVariants({ size: "sm" })} to="/hire/candidates">
                      <Upload aria-hidden />
                      Add resumes to your pool
                    </Link>
                  }
                />
              ) : (
                <>
                  <FilterBar
                    action={
                      <div className="flex flex-wrap items-center gap-2">
                        {blindButton}
                        <Button variant="secondary" size="sm" onClick={exportCsv}>
                          <Download aria-hidden />
                          CSV
                        </Button>
                        <Button variant="secondary" size="sm" disabled={compare.length < 2} onClick={() => setCompareOpen(true)}>
                          Compare ({compare.length}/{MAX_COMPARE})
                        </Button>
                      </div>
                    }
                  >
                    <ThresholdChips value={threshold} counts={counts} onChange={setThreshold} />
                    <div>
                      <label htmlFor={sortId} className="sr-only">
                        Sort by
                      </label>
                      <Select id={sortId} className="w-full sm:w-48" value={sort} onChange={(e) => setSort(e.target.value as SortKey)}>
                        {SORTS.map((s) => (
                          <option key={s.value} value={s.value}>
                            Sort: {s.label}
                          </option>
                        ))}
                      </Select>
                    </div>
                  </FilterBar>

                  {gaps.length > 0 && (
                    <p className="mb-3 text-sm text-muted">
                      Most candidates lack{" "}
                      {gaps.map((g, i) => (
                        <span key={g.term}>
                          {i > 0 ? ", " : ""}
                          <b className="font-semibold text-fg">{g.term}</b> ({Math.round(g.share * 100)}%)
                        </span>
                      ))}
                      . If it is not essential, consider moving it to nice-to-have.
                    </p>
                  )}

                  {filtered.shown.length === 0 ? (
                    <EmptyState
                      icon={<SearchX />}
                      title={`No one reaches ${threshold}% fit for this role.`}
                      body={
                        filtered.closest ? (
                          <>
                            Closest: <b className="font-semibold text-fg">{candidateName(filtered.closest, blind)}</b> at {filtered.closest.overall}%.{" "}
                            {filtered.closest.why}
                          </>
                        ) : null
                      }
                      action={
                        <div className="flex flex-wrap justify-center gap-2">
                          <Button size="sm" onClick={() => setThreshold(0)}>
                            Show all {candidates.length}
                          </Button>
                          {filtered.closest && (
                            <Button variant="secondary" size="sm" onClick={() => open(filtered.closest!.resume_id)}>
                              Open closest
                            </Button>
                          )}
                        </div>
                      }
                    />
                  ) : (
                    <>
                      <ul className="space-y-2.5" aria-label="Ranked candidates">
                        {filtered.shown.map((c) => (
                          <CandidateRow
                            key={c.resume_id}
                            candidate={c}
                            rank={rankOf.get(c.resume_id) ?? 0}
                            blind={blind}
                            selected={compare.includes(c.resume_id)}
                            selectDisabled={compare.length >= MAX_COMPARE}
                            onToggleSelect={() => toggleCompare(c.resume_id)}
                            onOpen={() => open(c.resume_id)}
                          />
                        ))}
                      </ul>
                      {filtered.hidden > 0 && (
                        <p className="mt-3 text-center text-xs text-muted">
                          {filtered.hidden} more below {threshold}%
                          {filtered.closest ? ` (next: ${candidateName(filtered.closest, blind)} at ${filtered.closest.overall}%)` : ""}.{" "}
                          <button type="button" className={linkButton} onClick={() => setThreshold(0)}>
                            Show all
                          </button>
                        </p>
                      )}
                    </>
                  )}
                </>
              )}
            </div>
          )}

          {tab === "suggestions" && (
            <Card className="space-y-4 p-5" role="tabpanel" aria-label="JD suggestions">
              <JdSuggestions review={result.review} jdText={jd} onChange={setJd} />
              {jobNote}
              {jd !== lastJd?.jd_text && (
                <div className="flex flex-wrap items-center gap-2 border-t border-line pt-4">
                  <span className="text-xs text-muted">The JD changed. Re-rank to see how candidates fit the fixed version.</span>
                  <Button size="sm" disabled={!!problem} loading={matching} onClick={() => rerun()}>
                    {!matching && <RefreshCw aria-hidden />}
                    Re-rank with fixed JD
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => setEditing(true)}>
                    Review the text
                  </Button>
                </div>
              )}
            </Card>
          )}

          {tab === "tailored" && (
            <Card role="tabpanel" aria-label="Tailored JD">
              <CardHeader>
                <CardTitle>Tailored JD</CardTitle>
                <CardDescription>A cleaner version with the suggestions applied. Review it before you post.</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                <Textarea readOnly rows={16} aria-label="Tailored job description" className="font-sans text-sm" value={result.review.tailored_jd} />
                <div className="flex flex-wrap items-center gap-2">
                  <Button variant="secondary" size="sm" onClick={() => void copyTailored()}>
                    <Copy aria-hidden />
                    Copy
                  </Button>
                  <Button
                    size="sm"
                    disabled={result.review.tailored_jd.trim().length < MIN_TEXT}
                    loading={matching}
                    onClick={() => {
                      setJd(result.review.tailored_jd);
                      rerun(result.review.tailored_jd);
                    }}
                  >
                    {!matching && <RefreshCw aria-hidden />}
                    Use it and re-rank
                  </Button>
                </div>
              </CardContent>
            </Card>
          )}
          <p className="mt-4 text-xs text-muted">Ranking uses skills, evidence and years only. One match run uses one unit of your daily quota.</p>
        </>
      )}

      <CandidateDrawer
        candidate={openCandidate}
        detail={detail && detail.resume.id === openId ? detail : null}
        error={detailError}
        blind={blind}
        onClose={() => setOpenId(null)}
        onUpdate={async (id, patch) => {
          const updated = await updateResume(id, patch);
          setDetail((d) => (d && d.resume.id === id ? { ...d, resume: updated } : d));
        }}
      />

      <Dialog
        open={compareOpen && compared.length >= 2}
        onClose={() => setCompareOpen(false)}
        title="Compare candidates"
        description="Must-haves and years side by side."
        size="xl"
      >
        <div className="-mx-5">
          <CompareTable candidates={compared} blind={blind} />
        </div>
      </Dialog>

      <Dialog
        open={jdOpen}
        onClose={() => setJdOpen(false)}
        title={result?.jd.title || title || "Job description"}
        footer={
          <Button variant="secondary" onClick={() => setJdOpen(false)}>
            Close
          </Button>
        }
      >
        <div className="whitespace-pre-wrap text-sm leading-relaxed text-body">{lastJd?.jd_text ?? jd}</div>
      </Dialog>
    </>
  );
}

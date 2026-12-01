import { useCallback, useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { FileDrop } from "@/components/FileDrop";
import { PageHeader } from "@/components/Layout";
import { Modal } from "@/components/pv";
import { AdvisoryBanner } from "@/components/talent/AdvisoryBanner";
import { CandidateDrawer } from "@/components/talent/CandidateDrawer";
import { CandidateRow } from "@/components/talent/CandidateRow";
import { JdSuggestions } from "@/components/talent/JdSuggestions";
import { StatTile } from "@/components/talent/StatTile";
import { ThresholdChips } from "@/components/talent/ThresholdChips";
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
import { slugify } from "@/lib/utils";
import { useTalent } from "@/store/talent";

// Same limits as the triage JD (backend schemas).
const MIN_TEXT = 30;
const MAX_TEXT = 60_000;
const MAX_COMPARE = 3;

type Tab = "candidates" | "suggestions" | "tailored";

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
    if (c.matched.some((t) => t.toLowerCase() === key)) return <span className="text-emerald-400">✓ Has</span>;
    if (c.equivalent.some((t) => equivalentTarget(t) === key)) return <span className="text-amber-300">≈ Equivalent</span>;
    if (c.missing_must.some((t) => t.toLowerCase() === key)) return <span className="text-rose-400">✕ Missing</span>;
    return <span className="text-slate-500">–</span>;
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
    <div className="sx" style={{ marginTop: 12 }}>
      <table className="tbl">
        <caption className="sr-only">Side-by-side comparison</caption>
        <thead className="text-slate-400">
          <tr>
            <th scope="col" className="py-2 pr-3 font-semibold">
              Need
            </th>
            {candidates.map((c) => (
              <th key={c.resume_id} scope="col" className="px-2 py-2 font-semibold text-white">
                {candidateName(c, blind)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {rows.map((row) => (
            <tr key={row.label}>
              <th scope="row" className="py-2 pr-3 font-medium text-slate-400">
                {row.label}
              </th>
              {candidates.map((c) => (
                <td key={c.resume_id} className="px-2 py-2">
                  {row.render(c)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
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
    <div className="row" style={{ gap: 8 }}>
      <span className="xs muted">
        {jdChanged ? `Your edits are used for this match only; the job "${job.role}" is unchanged until you save them to it.` : `JD from the job "${job.role}".`}
      </span>
      {jdChanged && (
        <button type="button" className="btn sec sm" disabled={savingJob || jd.trim().length < MIN_TEXT} onClick={() => void saveToJob()}>
          Save to job
        </button>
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

  return (
    <>
      <PageHeader
        title="Talent Match"
        description="Rank the resumes you uploaded against one job description. Every score shows why."
        actions={
          <Link className="btn out" to="/hiring">
            ← Hiring dashboard
          </Link>
        }
      />
      <AdvisoryBanner />

      {showInput && (
        <div className="card pad stack" style={{ gap: 14 }}>
          <div>
            <h2 className="ch">1. The role</h2>
            <p className="cd">Paste the job description. It is used for this match only.</p>
            {jobNote}
          </div>
          <div className="fld">
            <label className="lbl" htmlFor={titleId}>
              Role title
            </label>
            <input className="inp" id={titleId} placeholder="e.g. Senior Java Developer" maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
          </div>
          <div className="fld">
            <div className="row between">
              <label className="lbl" htmlFor={jdId}>
                Job description
              </label>
              <button
                type="button"
                className="btn ghost sm"
                onClick={() => {
                  setTitle(SAMPLE_TITLE);
                  setJd(SAMPLE_JD);
                }}
              >
                🪄 Sample JD
              </button>
            </div>
            <textarea className="ta" id={jdId} rows={12} placeholder="Paste the full job description…" value={jd} onChange={(e) => setJd(e.target.value)} />
            <span className="xs muted" style={{ marginTop: 4 }}>
              {jd.length.toLocaleString()} characters
            </span>
          </div>
          <FileDrop label="Or drop the JD file here" onText={(text) => setJd(text)} />
          {poolEmpty && (
            <div className="amberbox row between">
              <span>Your candidate pool is empty. Upload resumes before matching.</span>
              <Link className="btn sm" to="/hire/candidates">
                ⬆ Add resumes
              </Link>
            </div>
          )}
          <div className="row">
            <button type="button" className="btn cyan lg" disabled={!!problem || matching} onClick={() => rerun()}>
              {matching ? "Ranking…" : "🔍 Find matching candidates"}
            </button>
            {result && (
              <button type="button" className="btn ghost" onClick={() => setEditing(false)}>
                Back to results
              </button>
            )}
            {problem && trimmed.length > 0 && <span className="xs muted">{problem}</span>}
          </div>
        </div>
      )}

      {!showInput && matching && <p className="muted">Ranking candidates…</p>}

      {!showInput && !matching && result && (
        <>
          <div className="row between" style={{ marginBottom: 12 }}>
            <div>
              <b style={{ color: "#fff", fontSize: 18 }}>{result.jd.title || title || "This role"}</b>{" "}
              <a
                href="#"
                className="small"
                onClick={(e) => {
                  e.preventDefault();
                  setJdOpen(true);
                }}
              >
                View JD
              </a>
              <div className="small muted">
                {result.jd.must_total} must-haves
                {result.skipped > 0 ? ` · ${result.skipped} resume${result.skipped === 1 ? "" : "s"} could not be scored` : ""}
              </div>
            </div>
            <button type="button" className="btn sec sm" onClick={() => setEditing(true)}>
              ← Edit JD
            </button>
          </div>

          <div className="g4" style={{ marginBottom: 16 }}>
            <StatTile label="JD quality" value={`${Math.round(result.review.quality)}/100`} hint={`${result.review.suggestions.length} suggestions`} />
            <StatTile label="Years asked" value={result.jd.years_required ? `${result.jd.years_required}+` : "–"} hint={result.review.level || undefined} />
            <StatTile label="Strong matches" value={counts[80]} hint="80% fit or more" />
            <StatTile label="Pool size" value={candidates.length} hint="resumes ranked" />
          </div>

          <div className="tabs" role="tablist">
            {(
              [
                ["candidates", `Candidates (${candidates.length})`],
                ["suggestions", `JD suggestions (${result.review.suggestions.length})`],
                ["tailored", "Tailored JD"],
              ] as const
            ).map(([k, l]) => (
              <button key={k} type="button" role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>
                {l}
              </button>
            ))}
          </div>

          {tab === "candidates" && (
            <div role="tabpanel">
              {candidates.length === 0 ? (
                <div className="card pad" style={{ textAlign: "center" }}>
                  <p className="muted">No resumes to rank yet.</p>
                  <Link className="btn sm" to="/hire/candidates">
                    ⬆ Add resumes to your pool
                  </Link>
                </div>
              ) : (
                <>
                  <div className="row" style={{ gap: 6, marginBottom: 12 }}>
                    <ThresholdChips value={threshold} counts={counts} onChange={setThreshold} />
                    <label htmlFor={sortId} className="sr-only">
                      Sort by
                    </label>
                    <select id={sortId} className="sel" style={{ width: 180 }} value={sort} onChange={(e) => setSort(e.target.value as SortKey)}>
                      {SORTS.map((s) => (
                        <option key={s.value} value={s.value}>
                          Sort: {s.label}
                        </option>
                      ))}
                    </select>
                    <button type="button" className="btn sec sm" aria-pressed={blind} onClick={() => setBlind(!blind)}>
                      👁 Blind mode {blind ? "on" : "off"}
                    </button>
                    <button type="button" className="btn sec sm" onClick={exportCsv}>
                      CSV
                    </button>
                    <button type="button" className="btn sec sm" disabled={compare.length < 2} onClick={() => setCompareOpen(true)}>
                      Compare ({compare.length}/{MAX_COMPARE})
                    </button>
                  </div>

                  {gaps.length > 0 && (
                    <p className="small muted">
                      Most candidates lack{" "}
                      {gaps.map((g, i) => (
                        <span key={g.term}>
                          {i > 0 ? ", " : ""}
                          <b>{g.term}</b> ({Math.round(g.share * 100)}%)
                        </span>
                      ))}
                      . If it is not essential, consider moving it to nice-to-have.
                    </p>
                  )}

                  {filtered.shown.length === 0 ? (
                    <div className="card pad" style={{ textAlign: "center" }}>
                      <p className="muted">No one reaches {threshold}% fit for this role.</p>
                      {filtered.closest && (
                        <p className="small">
                          Closest: <b style={{ color: "#fff" }}>{candidateName(filtered.closest, blind)}</b> at {filtered.closest.overall}%. {filtered.closest.why}
                        </p>
                      )}
                      <div className="row" style={{ justifyContent: "center" }}>
                        <button type="button" className="btn sm" onClick={() => setThreshold(0)}>
                          Show all {candidates.length}
                        </button>
                        {filtered.closest && (
                          <button type="button" className="btn sec sm" onClick={() => open(filtered.closest!.resume_id)}>
                            Open closest
                          </button>
                        )}
                      </div>
                    </div>
                  ) : (
                    <>
                      <ul className="stack" style={{ gap: 10, listStyle: "none", margin: 0, padding: 0 }} aria-label="Ranked candidates">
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
                        <p className="xs muted" style={{ textAlign: "center" }}>
                          {filtered.hidden} more below {threshold}%
                          {filtered.closest ? ` (next: ${candidateName(filtered.closest, blind)} at ${filtered.closest.overall}%)` : ""}.{" "}
                          <a
                            href="#"
                            onClick={(e) => {
                              e.preventDefault();
                              setThreshold(0);
                            }}
                          >
                            Show all
                          </a>
                        </p>
                      )}
                    </>
                  )}
                </>
              )}
            </div>
          )}

          {tab === "suggestions" && (
            <div className="card pad" role="tabpanel">
              <JdSuggestions review={result.review} jdText={jd} onChange={setJd} />
              {jobNote && <div style={{ marginTop: 14 }}>{jobNote}</div>}
              {jd !== lastJd?.jd_text && (
                <div className="row" style={{ marginTop: 14 }}>
                  <span className="xs muted">The JD changed. Re-rank to see how candidates fit the fixed version.</span>
                  <button type="button" className="btn sm" disabled={!!problem || matching} onClick={() => rerun()}>
                    Re-rank with fixed JD
                  </button>
                  <button type="button" className="btn ghost sm" onClick={() => setEditing(true)}>
                    Review the text
                  </button>
                </div>
              )}
            </div>
          )}

          {tab === "tailored" && (
            <div className="card pad" role="tabpanel">
              <h2 className="ch">Tailored JD</h2>
              <p className="cd">A cleaner version with the suggestions applied. Review it before you post.</p>
              <textarea className="ta prose" readOnly rows={16} aria-label="Tailored job description" style={{ marginTop: 12 }} value={result.review.tailored_jd} />
              <div className="row" style={{ marginTop: 10 }}>
                <button type="button" className="btn sec sm" onClick={() => void copyTailored()}>
                  ⧉ Copy
                </button>
                <button
                  type="button"
                  className="btn cyan sm"
                  disabled={result.review.tailored_jd.trim().length < MIN_TEXT || matching}
                  onClick={() => {
                    setJd(result.review.tailored_jd);
                    rerun(result.review.tailored_jd);
                  }}
                >
                  Use it and re-rank
                </button>
              </div>
            </div>
          )}
          <p className="xs muted" style={{ marginTop: 12 }}>
            Ranking uses skills, evidence and years only. One match run uses one unit of your daily quota.
          </p>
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

      <Modal open={compareOpen && compared.length >= 2} onClose={() => setCompareOpen(false)} wide>
        <h3>Compare candidates</h3>
        <p className="cd">Must-haves and years side by side.</p>
        <CompareTable candidates={compared} blind={blind} />
      </Modal>

      <Modal open={jdOpen} onClose={() => setJdOpen(false)}>
        <h3>{result?.jd.title || title || "Job description"}</h3>
        <div className="entry small" style={{ marginTop: 12, whiteSpace: "pre-wrap", lineHeight: 1.7 }}>
          {lastJd?.jd_text ?? jd}
        </div>
        <div className="row end" style={{ marginTop: 14 }}>
          <button type="button" className="btn out" onClick={() => setJdOpen(false)}>
            Close
          </button>
        </div>
      </Modal>
    </>
  );
}

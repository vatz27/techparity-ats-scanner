import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { Modal, fmtD, tone } from "@/components/pv";
import { errorMessage } from "@/lib/api";
import {
  DEFAULT_COLUMNS,
  EXTRA_COLUMNS,
  hiringStats,
  jdPreview,
  jobStatusLabel,
  parseColumnPrefs,
  postingNote,
  visibleColumns,
  type ColumnPrefs,
  type ExtraColumn,
} from "@/lib/hiring";
import { hiringApi } from "@/lib/hiringApi";
import type { HiringJob } from "@/lib/hiringTypes";
import { useTalent } from "@/store/talent";

const COLS_KEY = "techparity-hiring-columns";

/** Badge class per shown status (lib/hiring jobStatusLabel). */
export const STATUS_CLASS: Record<string, string> = { Draft: "", Open: "b-good", "In Progress": "b-cyan", Completed: "b-indigo", Expired: "b-fair" };

function readCols(): ColumnPrefs {
  try {
    return parseColumnPrefs(localStorage.getItem(COLS_KEY));
  } catch {
    return { ...DEFAULT_COLUMNS };
  }
}

function extraCell(col: ExtraColumn, j: HiringJob) {
  switch (col) {
    case "ranked":
      return <td className="num">{j.ranked === null ? <span className="muted">–</span> : j.ranked}</td>;
    case "strong":
      return (
        <td>{j.strong === null ? <span className="muted">–</span> : <span className={`badge ${j.strong ? "b-good" : ""}`}>{j.strong}</span>}</td>
      );
    case "best":
      return (
        <td>
          {j.best_fit === null ? (
            <span className="muted">–</span>
          ) : (
            <span className={`badge ${j.best_fit >= 80 ? "b-good" : j.best_fit >= 65 ? "b-indigo" : "b-fair"}`}>{j.best_fit}%</span>
          )}
        </td>
      );
    case "quality":
      return <td>{j.quality === null ? <span className="muted">–</span> : <span className={`badge b-${tone(j.quality)}`}>{j.quality}/100</span>}</td>;
    case "updated":
      return (
        <td className="small muted" style={{ whiteSpace: "nowrap" }}>
          {fmtD(j.updated_at)}
        </td>
      );
  }
}

/** Port of the preview's V.empdash, on live data. */
export default function HiringDashboard() {
  const navigate = useNavigate();
  const { pool, loadPool } = useTalent();
  const [jobs, setJobs] = useState<HiringJob[]>([]);
  const [cols, setCols] = useState<ColumnPrefs>(readCols);
  const [colMenu, setColMenu] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const [jdMore, setJdMore] = useState<HiringJob | null>(null);
  const [del, setDel] = useState<HiringJob | null>(null);

  const load = useCallback(() => {
    hiringApi.list().then(setJobs, (e) => toast.error(errorMessage(e)));
    loadPool().catch(() => undefined);
  }, [loadPool]);
  useEffect(load, [load]);

  // The Columns menu closes on an outside click or Escape.
  useEffect(() => {
    if (!colMenu) return;
    const onDown = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setColMenu(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setColMenu(false);
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [colMenu]);

  const stats = hiringStats(jobs);
  const shortlisted = (pool?.resumes ?? []).filter((c) => c.status === "shortlisted").length;
  const extra = visibleColumns(cols);

  const setCol = (key: ExtraColumn, on: boolean) => {
    const next = { ...cols, [key]: on };
    setCols(next);
    try {
      localStorage.setItem(COLS_KEY, JSON.stringify(next));
    } catch {
      // storage blocked: holds for this visit
    }
  };

  const doDel = async () => {
    if (!del) return;
    try {
      await hiringApi.remove(del.id);
      toast(`"${del.role}" deleted`);
      setDel(null);
      load();
    } catch (e) {
      toast.error(errorMessage(e));
    }
  };

  return (
    <>
      <PageHeader
        title="Hiring dashboard"
        description="Your job descriptions and how the candidates in your pool rank against each one."
        actions={
          <Link className="btn cyan" to="/hiring/jobs/new">
            ＋ New job opening
          </Link>
        }
      />
      <div className="g4" style={{ marginBottom: 16 }}>
        {(
          [
            ["Open jobs", stats.openJobs, "#fff", null],
            ["Candidates in pool", pool?.total ?? 0, "#22d3ee", null],
            [
              "Strong fits, all jobs (80%+)",
              stats.strongFits ?? "–",
              "#34d399",
              "From each job's last Suggested profiles run; one person can count for several jobs",
            ],
            ["Shortlisted", shortlisted, "#818cf8", null],
          ] as const
        ).map(([l, v, c, hint]) => (
          <div className="stat" key={l}>
            <span className="small muted">{l}</span>
            <div className="v num" style={{ color: c }}>
              {v}
            </div>
            {hint && <div className="xs muted">{hint}</div>}
          </div>
        ))}
      </div>
      <div className="card">
        <div className="pad row between" style={{ paddingBottom: 0 }}>
          <div>
            <h2 className="ch">My jobs</h2>
            <p className="cd">
              Each job keeps its JD and the counts from its last Suggested profiles run. Use 🎯 Talent Match to rank your pool for a job; match results aren't saved.
            </p>
          </div>
          <div className="menu" ref={menuRef}>
            <button type="button" className="btn sec sm" aria-expanded={colMenu} onClick={() => setColMenu((v) => !v)}>
              ⚙ Columns ▾
            </button>
            {colMenu && (
              <div className="menu-l" style={{ minWidth: 220, padding: 10 }}>
                {EXTRA_COLUMNS.map((c) => (
                  <label className="sw" style={{ padding: "5px 4px" }} key={c.key}>
                    <input type="checkbox" checked={cols[c.key]} onChange={(e) => setCol(c.key, e.target.checked)} />
                    {c.label}
                  </label>
                ))}
                <p className="xs muted" style={{ margin: "6px 4px 0" }}>
                  Role, location, status, JD and actions are always shown.
                </p>
              </div>
            )}
          </div>
        </div>
        <div className="sx pad">
          <table className="tbl">
            <thead>
              <tr>
                <th>Target role · client</th>
                <th>Location</th>
                <th>Status · expiry</th>
                <th>Job description</th>
                {extra.map((c) => (
                  <th key={c.key}>{c.label}</th>
                ))}
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((j) => {
                const p = jdPreview(j.jd_text);
                return (
                  <tr key={j.id}>
                    <td>
                      <b style={{ color: "#fff" }}>{j.role}</b>
                      <div className="xs muted">
                        {j.client || "—"}
                        {j.years ? ` · ${j.years}+ yrs` : ""}
                      </div>
                    </td>
                    <td className="small">📍 {j.location}</td>
                    <td style={{ whiteSpace: "nowrap" }}>
                      <span className={`badge ${STATUS_CLASS[jobStatusLabel(j)] ?? ""}`}>{jobStatusLabel(j)}</span>
                      <div className="xs muted" style={{ marginTop: 4 }}>
                        {j.expiry_date ? `Expires ${fmtD(j.expiry_date)}` : "No expiry"}
                      </div>
                      <div className="xs muted" title="Job seekers who applied through Job openings">
                        {postingNote(j)}
                      </div>
                    </td>
                    <td style={{ minWidth: 220, maxWidth: 340 }} className="small muted">
                      {p.text}
                      {p.more && (
                        <>
                          …{" "}
                          <a
                            href="#"
                            onClick={(e) => {
                              e.preventDefault();
                              setJdMore(j);
                            }}
                          >
                            more…
                          </a>
                        </>
                      )}
                    </td>
                    {extra.map((c) => (
                      <Fragment key={c.key}>{extraCell(c.key, j)}</Fragment>
                    ))}
                    <td>
                      <div className="row" style={{ gap: 4, flexWrap: "nowrap" }}>
                        <Link className="btn cyan sm ic" to={`/hire?job=${j.id}`} title="Talent Match: rank candidates for this job" aria-label="Talent Match">
                          🎯
                        </Link>
                        <Link className="btn sec sm ic" to={`/hire/candidates?job=${j.id}`} title="View candidates" aria-label="View candidates">
                          👥<span className="xs">{j.candidates}</span>
                        </Link>
                        <Link className="btn sec sm ic" to={`/hiring/jobs/${j.id}/review`} title="Review JD" aria-label="Review JD">
                          📝
                        </Link>
                        <Link className="btn sec sm ic" to={`/hiring/jobs/${j.id}/edit`} title="Edit job" aria-label="Edit job">
                          ✎
                        </Link>
                        <button type="button" className="btn ghost sm ic" title="Delete job" aria-label="Delete job" style={{ color: "var(--poor)" }} onClick={() => setDel(j)}>
                          🗑
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
              {jobs.length === 0 && (
                <tr>
                  <td colSpan={10} className="muted" style={{ textAlign: "center", padding: 24 }}>
                    No jobs yet. <Link to="/hiring/jobs/new">Create a job opening</Link>.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={!!jdMore} onClose={() => setJdMore(null)}>
        {jdMore && (
          <>
            <h3>{jdMore.role}</h3>
            <p className="cd">{[jdMore.client, jdMore.location].filter(Boolean).join(" · ")}</p>
            <div className="entry small" style={{ marginTop: 12, whiteSpace: "pre-wrap", lineHeight: 1.7 }}>
              {jdMore.jd_text}
            </div>
            <div className="row end" style={{ marginTop: 16 }}>
              <button type="button" className="btn out" onClick={() => setJdMore(null)}>
                Close
              </button>
              <button type="button" className="btn" onClick={() => navigate(`/hiring/jobs/${jdMore.id}/edit`)}>
                ✎ Edit job
              </button>
            </div>
          </>
        )}
      </Modal>

      <Modal open={!!del} onClose={() => setDel(null)}>
        {del && (
          <>
            <h3>Delete "{del.role}"?</h3>
            <p className="cd">
              This removes the job and its job description. The {del.candidates} candidate{del.candidates === 1 ? "" : "s"} linked to it stay in your
              candidate pool, no longer linked to a job. This can't be undone.
            </p>
            <div className="row end" style={{ marginTop: 16 }}>
              <button type="button" className="btn out" onClick={() => setDel(null)}>
                Cancel
              </button>
              <button type="button" className="btn danger" onClick={() => void doDel()}>
                Delete job
              </button>
            </div>
          </>
        )}
      </Modal>
    </>
  );
}

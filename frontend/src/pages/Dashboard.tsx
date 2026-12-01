import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { Thumb } from "@/components/resume/ResumeView";
import { ScanDialog } from "@/components/resume/ScanDialog";
import { Modal, tone, toneC } from "@/components/resume/ui";
import { api, errorMessage } from "@/lib/api";
import { normalize, sampleData } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { ResumeData, ResumeOut, ResumeSummary } from "@/lib/resumeTypes";
import type { AuditSummary } from "@/lib/types";
import { getTemplate, hasTemplate } from "@/lib/templates";
import { formatDate } from "@/lib/utils";
import { useAudits } from "@/store/audits";

type ColKey = "tpl" | "ats" | "vers" | "upd";
const RCOLS: [ColKey, string][] = [
  ["tpl", "Template"],
  ["ats", "ATS readiness"],
  ["vers", "Versions"],
  ["upd", "Updated"],
];
const COLS_KEY = "techparity-hub-columns";
const NO_COLS: Record<ColKey, boolean> = { tpl: false, ats: false, vers: false, upd: false };

function readCols(): Record<ColKey, boolean> {
  try {
    return { ...NO_COLS, ...(JSON.parse(localStorage.getItem(COLS_KEY) ?? "{}") as object) };
  } catch {
    return NO_COLS;
  }
}

/** The four stat tiles, from the person's audits (one per job scanned against). */
export function hubStats(audits: AuditSummary[]): [string, string, string][] {
  const n = audits.length;
  const avg = n ? Math.round(audits.reduce((sum, a) => sum + a.latest.overall, 0) / n) : 0;
  const gaps = audits.reduce((sum, a) => sum + Math.max(0, a.first.missing_count - a.latest.missing_count), 0);
  const versions = audits.reduce((sum, a) => sum + a.version_count, 0);
  return [
    ["Scans", String(n), "#fff"],
    ["Avg overall match", n ? `${avg}%` : "—", n ? toneC(avg) : "#94a3b8"],
    ["Keyword gaps closed", String(gaps), "#818cf8"],
    ["Saved versions", String(versions), "#22d3ee"],
  ];
}

const atsBadge = (n: number) => (n >= 80 ? "good" : n >= 60 ? "fair" : "poor");
const placeholder = sampleData();

/** A row's thumbnail. The list has no resume content, so a row asks for it only once it scrolls into view. */
function RowThumb({ resume, data, onVisible }: { resume: ResumeSummary; data: ResumeData | undefined; onVisible: (id: number) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (data || !el) return;
    if (typeof IntersectionObserver === "undefined") return void onVisible(resume.id);
    const io = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      io.disconnect();
      onVisible(resume.id);
    });
    io.observe(el);
    return () => io.disconnect();
  }, [data, resume.id, onVisible]);
  return (
    <div ref={ref} style={{ width: 38, flex: "none" }}>
      <Thumb data={data ?? placeholder} templateId={resume.template_id} accent={resume.accent} font={resume.font} />
    </div>
  );
}

/** V.dashboard: Application Hub. */
export default function Dashboard() {
  const { summaries, loadSummaries, summariesLoaded } = useAudits();
  const location = useLocation();
  const navigate = useNavigate();
  const [resumes, setResumes] = useState<ResumeSummary[] | null>(null);
  const [full, setFull] = useState<Record<number, ResumeData>>({});
  const [cols, setCols] = useState(readCols);
  const [menu, setMenu] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const [toDelete, setToDelete] = useState<ResumeSummary | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [scan, setScan] = useState<{ resume: ResumeOut; prefill: { title: string; jd: string } | null } | null>(null);

  useEffect(() => {
    if ((location.state as { blocked?: boolean } | null)?.blocked) {
      toast.error("That page is for administrators only", { id: "admin-only" });
      navigate(location.pathname, { replace: true, state: null });
    }
  }, [location, navigate]);

  useEffect(() => {
    if (!summariesLoaded) loadSummaries().catch((error) => toast.error(errorMessage(error)));
  }, [summariesLoaded, loadSummaries]);

  const requested = useRef(new Set<number>());
  const loadThumb = useCallback((id: number) => {
    if (requested.current.has(id)) return;
    requested.current.add(id);
    resumeApi.get(id).then(
      (r) => setFull((f) => ({ ...f, [id]: normalize(r.data) })),
      () => requested.current.delete(id),
    );
  }, []);

  const loadResumes = useCallback(() => {
    resumeApi
      .list()
      .then(setResumes)
      .catch((error) => {
        setResumes([]);
        toast.error(errorMessage(error));
      });
  }, []);
  useEffect(loadResumes, [loadResumes]);

  useEffect(() => {
    if (!menu) return;
    const close = (e: MouseEvent) => !menuRef.current?.contains(e.target as Node) && setMenu(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [menu]);

  const stats = useMemo(() => hubStats(summaries), [summaries]);
  const shown = RCOLS.filter(([k]) => cols[k]);

  const toggleCol = (k: ColKey) => {
    const next = { ...cols, [k]: !cols[k] };
    setCols(next);
    try {
      localStorage.setItem(COLS_KEY, JSON.stringify(next));
    } catch {
      // Private mode: the choice lasts for this visit.
    }
  };

  const openScan = async (r: ResumeSummary) => {
    try {
      const resume = await resumeApi.get(r.id);
      let prefill: { title: string; jd: string } | null = null;
      if (r.last_audit) {
        const audit = await api.getAudit(r.last_audit.id).catch(() => null);
        const v = audit?.versions[audit.versions.length - 1];
        if (audit && v) prefill = { title: audit.title, jd: v.jd_text };
      }
      setScan({ resume: { ...resume, data: normalize(resume.data) }, prefill });
    } catch (error) {
      toast.error(errorMessage(error));
    }
  };

  const runDelete = async () => {
    if (!toDelete) return;
    setDeleting(true);
    try {
      await resumeApi.remove(toDelete.id);
      toast.success(`Deleted "${toDelete.title}"`);
      setToDelete(null);
      loadResumes();
      useAudits.setState({ summariesLoaded: false });
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setDeleting(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Application Hub"
        description="Your resumes, how they score and the jobs you're applying to."
        actions={
          <>
            <Link className="btn sec" to="/audits/new">
              ⚡ Scan a resume
            </Link>
            <Link className="btn" to="/resumes/new">
              ＋ New resume
            </Link>
          </>
        }
      />
      <div className="g4" style={{ marginBottom: 16 }}>
        {stats.map(([l, v, c]) => (
          <div key={l} className="stat">
            <span className="small muted">{l}</span>
            <div className="v num" style={{ color: c }}>
              {summariesLoaded ? v : "…"}
            </div>
          </div>
        ))}
      </div>
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="pad row between" style={{ paddingBottom: 0 }}>
          <div>
            <h2 className="ch">My resumes</h2>
            <p className="cd">Open a resume to edit it, review it and scan it again. Each scan adds a version to its audit report.</p>
          </div>
          <div className="menu" ref={menuRef}>
            <button type="button" className="btn sec sm" aria-expanded={menu} onClick={() => setMenu((m) => !m)}>
              ⚙ Columns ▾
            </button>
            {menu && (
              <div className="menu-l" style={{ minWidth: 220, padding: 10 }}>
                {RCOLS.map(([k, l]) => (
                  <label key={k} className="sw" style={{ padding: "5px 4px" }}>
                    <input type="checkbox" checked={cols[k]} onChange={() => toggleCol(k)} />
                    {l}
                  </label>
                ))}
                <p className="xs muted" style={{ margin: "6px 4px 0" }}>
                  Resume, last scan and actions are always shown.
                </p>
              </div>
            )}
          </div>
        </div>
        <div className="sx pad">
          <table className="tbl">
            <thead>
              <tr>
                <th>Resume</th>
                <th>Last scan</th>
                {shown.map(([k, l]) => (
                  <th key={k}>{l}</th>
                ))}
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {!resumes ? (
                <tr>
                  <td colSpan={9} className="muted" style={{ textAlign: "center", padding: 24 }}>
                    Loading your resumes…
                  </td>
                </tr>
              ) : resumes.length === 0 ? (
                <tr>
                  <td colSpan={9} className="muted" style={{ textAlign: "center", padding: 24 }}>
                    No resumes yet. <Link to="/resumes/new">Create your first resume</Link>, or <Link to="/audits/new">scan a resume</Link> you
                    already have.
                  </td>
                </tr>
              ) : (
                resumes.map((p) => {
                  const last = p.last_audit;
                  return (
                    <tr key={p.id}>
                      <td>
                        <div className="row" style={{ gap: 10, flexWrap: "nowrap" }}>
                          <RowThumb resume={p} data={full[p.id]} onVisible={loadThumb} />
                          <Link to={`/resumes/${p.id}/edit`} style={{ color: "#fff", fontWeight: 700 }}>
                            {p.title}
                          </Link>
                        </div>
                      </td>
                      <td>
                        {last ? (
                          <>
                            <div className="small">{last.title}</div>
                            <span className={`badge b-${tone(last.overall)}`}>{last.overall}% overall</span>
                          </>
                        ) : (
                          <span className="small muted">Not scanned yet</span>
                        )}
                      </td>
                      {cols.tpl && <td className={`small ${hasTemplate(p.template_id) ? "" : "muted"}`}>{hasTemplate(p.template_id) ? getTemplate(p.template_id).name : "No template yet"}</td>}
                      {cols.ats && (
                        <td>
                          <span className={`badge b-${atsBadge(p.ats_score)}`}>{p.ats_score}/100</span>
                        </td>
                      )}
                      {cols.vers && <td className="muted">{last ? `${last.versions} (${last.version_label})` : "—"}</td>}
                      {cols.upd && (
                        <td className="small muted" style={{ whiteSpace: "nowrap" }}>
                          {formatDate(p.updated_at)}
                        </td>
                      )}
                      <td>
                        <div className="row" style={{ gap: 4, flexWrap: "nowrap" }}>
                          <Link className="btn sm ic" to={`/resumes/${p.id}/edit`} title="Edit resume" aria-label="Edit resume">
                            ✎
                          </Link>
                          <button type="button" className="btn sec sm ic" title="Scan again" aria-label="Scan again" onClick={() => openScan(p)}>
                            ⚡
                          </button>
                          {last ? (
                            <Link className="btn sec sm ic" to={`/audits/${last.id}`} title="Audit report" aria-label="Audit report">
                              📊
                            </Link>
                          ) : (
                            <button type="button" className="btn sec sm ic" disabled title="Audit report (scan it first)" aria-label="Audit report (scan it first)">
                              📊
                            </button>
                          )}
                          <Link className="btn sm ic ok" to={`/resumes/${p.id}/review?tab=jobs`} title="Apply jobs" aria-label="Apply jobs">
                            💼
                          </Link>
                          <button
                            type="button"
                            className="btn ghost sm ic"
                            title="Delete resume"
                            aria-label="Delete resume"
                            style={{ color: "var(--poor)" }}
                            onClick={() => setToDelete(p)}
                          >
                            🗑
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={!!toDelete} onClose={() => setToDelete(null)} label="Delete this resume?">
        <h3>Delete this resume?</h3>
        <p className="cd">"{toDelete?.title}" and the audit reports scanned from it will be removed. This can't be undone.</p>
        <div className="row end" style={{ marginTop: 16 }}>
          <button type="button" className="btn out" onClick={() => setToDelete(null)}>
            Cancel
          </button>
          <button type="button" className="btn danger" disabled={deleting} onClick={runDelete}>
            {deleting ? "Deleting…" : "Delete resume"}
          </button>
        </div>
      </Modal>
      {scan && (
        <ScanDialog
          open
          onClose={() => setScan(null)}
          title={scan.resume.title}
          data={scan.resume.data}
          templateId={scan.resume.template_id}
          accent={scan.resume.accent}
          font={scan.resume.font}
          rescan={!!scan.resume.last_audit}
          prefill={scan.prefill}
          ensureId={async () => scan.resume.id}
          onScanned={loadResumes}
        />
      )}
    </>
  );
}

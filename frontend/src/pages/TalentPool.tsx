import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { Modal } from "@/components/pv";
import { CandidateDrawer } from "@/components/talent/CandidateDrawer";
import { errorMessage } from "@/lib/api";
import { hiringApi } from "@/lib/hiringApi";
import { formatYears } from "@/lib/experience";
import { STATUS_LABEL, daysUntil, displayName, isRevealed } from "@/lib/talent";
import { MAX_UPLOAD_FILES, ORIGINS, UPLOAD_ACCEPT } from "@/lib/talentApi";
import type { PoolResume, UploadOut } from "@/lib/talentTypes";
import { useTalent } from "@/store/talent";

const MAX_BYTES = 5 * 1024 * 1024;
const EXT = /\.(pdf|docx|txt|md)$/i;

/** Port of the preview's V.cands: upload resumes and manage the private candidate pool. */
export default function TalentPool() {
  const { pool, loadPool, upload, updateResume, removeResume, removeAll, blind, setBlind } = useTalent();
  const [files, setFiles] = useState<File[]>([]);
  const [origin, setOrigin] = useState<string>("Applicant");
  const [consent, setConsent] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [lastUpload, setLastUpload] = useState<UploadOut | null>(null);
  const [confirmAll, setConfirmAll] = useState(false);
  const [confirmOne, setConfirmOne] = useState<PoolResume | null>(null);
  const [openId, setOpenId] = useState<number | null>(null);
  const [jobName, setJobName] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [params, setParams] = useSearchParams();
  const jobFilter = Number(params.get("job")) || null;

  useEffect(() => {
    loadPool().catch((e) => toast.error(errorMessage(e)));
  }, [loadPool]);

  // Name the job from the jobs API, so the banner never falls back to "job #2".
  useEffect(() => {
    setJobName(null);
    if (!jobFilter) return;
    let live = true;
    hiringApi.get(jobFilter).then(
      (j) => live && setJobName(j.role),
      () => live && setJobName("a job that no longer exists"),
    );
    return () => {
      live = false;
    };
  }, [jobFilter]);

  const add = (list: FileList | null | undefined) => {
    if (!list) return;
    const incoming = [...list];
    const bad = incoming.filter((f) => !EXT.test(f.name) || f.size > MAX_BYTES);
    if (bad.length) toast.error(`Skipped ${bad.length} file${bad.length === 1 ? "" : "s"}: use PDF, DOCX, TXT or MD up to 5 MB`);
    const merged = [...files];
    for (const f of incoming.filter((x) => !bad.includes(x))) if (!merged.some((m) => m.name === f.name && m.size === f.size)) merged.push(f);
    if (merged.length > MAX_UPLOAD_FILES) toast.error(`Up to ${MAX_UPLOAD_FILES} files per upload`);
    setFiles(merged.slice(0, MAX_UPLOAD_FILES));
    if (inputRef.current) inputRef.current.value = "";
  };

  const submit = async () => {
    setUploading(true);
    try {
      const out = await upload(files, origin, consent, jobFilter);
      setLastUpload(out);
      setFiles([]);
      toast(`${out.added} added, ${out.updated} updated`);
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setUploading(false);
    }
  };

  const all = pool?.resumes ?? [];
  const rows = jobFilter ? all.filter((r) => r.job_id === jobFilter) : all;
  const jobRole = jobName ?? all.find((r) => r.job_id === jobFilter)?.job_role ?? "this job";
  const opened = all.find((r) => r.id === openId) ?? null;
  const byOrigin = pool ? Object.entries(pool.by_origin).map(([o, n]) => `${o} ${n}`).join(" · ") : "";

  return (
    <>
      <PageHeader
        title="Candidate pool"
        description="Resumes you upload stay private to your account and are only ranked against your own job descriptions."
        actions={
          <Link className="btn cyan" to={jobFilter ? `/hire?job=${jobFilter}` : "/hire"}>
            🔍 Match a JD
          </Link>
        }
      />
      <div className="g2" style={{ gridTemplateColumns: "minmax(0,1fr) minmax(0,1.6fr)", alignItems: "start" }}>
        <div className="card pad">
          <h2 className="ch">Add resumes</h2>
          <p className="cd">
            Resumes with the same email replace the earlier copy.{jobFilter ? ` New people are linked to ${jobRole}.` : ""}
          </p>
          <label
            className="drop"
            style={{ marginTop: 12 }}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              add(e.dataTransfer.files);
            }}
          >
            <b>Drop resumes here or click to choose</b>
            <div className="xs muted">Up to {MAX_UPLOAD_FILES} files · PDF, DOCX, TXT or MD · 5 MB each</div>
            <input ref={inputRef} type="file" multiple accept={UPLOAD_ACCEPT} hidden onChange={(e) => add(e.target.files)} />
          </label>
          {files.map((f) => (
            <div className="row between xs" key={`${f.name}-${f.size}`} style={{ marginTop: 6 }}>
              <span>{f.name}</span>
              <button type="button" className="btn ghost sm ic" aria-label={`Remove ${f.name}`} title="Remove" onClick={() => setFiles((x) => x.filter((y) => y !== f))}>
                ✕
              </button>
            </div>
          ))}
          <div className="fld" style={{ marginTop: 12 }}>
            <label className="lbl" htmlFor="pool-origin">
              Where they came from
            </label>
            <select className="sel" id="pool-origin" value={origin} onChange={(e) => setOrigin(e.target.value)}>
              {ORIGINS.map((o) => (
                <option key={o}>{o}</option>
              ))}
            </select>
          </div>
          <label className="sw" style={{ marginTop: 12 }}>
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />I obtained these resumes lawfully for recruiting.
          </label>
          <div>
            <button type="button" className="btn cyan" style={{ marginTop: 12 }} disabled={!files.length || !consent || uploading} onClick={() => void submit()}>
              ⬆ Upload resumes
            </button>
          </div>
          {lastUpload && (
            <div className="small" style={{ marginTop: 10 }} aria-live="polite">
              {lastUpload.results.map((r) => (
                <div key={r.file} className={r.ok ? "" : "muted"}>
                  {r.ok ? "✓" : "✕"} {r.file} <span className="muted">{r.ok ? (r.updated ? "updated (same email)" : "added") : r.error}</span>
                </div>
              ))}
            </div>
          )}
        </div>
        <div className="card pad">
          <div className="row between">
            <h2 className="ch">Your pool ({pool?.total ?? 0})</h2>
            <div className="row">
              <button type="button" className="btn sec sm" aria-pressed={blind} onClick={() => setBlind(!blind)}>
                👁 Blind mode {blind ? "on" : "off"}
              </button>
              <button type="button" className="btn danger sm" disabled={!all.length} onClick={() => setConfirmAll(true)}>
                🗑 Delete all
              </button>
            </div>
          </div>
          <p className="cd">
            Resumes are deleted automatically after {pool?.retention_days ?? 180} days. {byOrigin}
          </p>
          {jobFilter && (
            <div className="cyanbox row between" style={{ marginTop: 10 }}>
              <span>
                Showing candidates for <b>{jobRole}</b>
              </span>
              <button
                type="button"
                className="btn ghost sm"
                onClick={() =>
                  setParams((p) => {
                    const n = new URLSearchParams(p);
                    n.delete("job");
                    return n;
                  })
                }
              >
                Show all jobs ✕
              </button>
            </div>
          )}
          <div className="sx">
            <table className="tbl">
              <thead>
                <tr>
                  <th>Candidate</th>
                  <th>Job</th>
                  <th>Origin</th>
                  <th>Years</th>
                  <th>Status</th>
                  <th>Expires</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {rows.map((c) => {
                  const days = daysUntil(c.expires_at);
                  return (
                    <tr key={c.id}>
                      <td>
                        <button
                          type="button"
                          onClick={() => setOpenId(c.id)}
                          aria-label={`Open ${displayName(c, blind)}: status and notes`}
                          style={{ background: "none", border: "none", padding: 0, cursor: "pointer", textAlign: "left" }}
                        >
                          <b style={{ color: "#fff" }}>{displayName(c, blind)}</b>
                        </button>
                        {isRevealed(c.status, blind) && c.email && <div className="xs muted">{c.email}</div>}
                        {c.status === "contacted" && c.job_id ? (
                          <div className="xs" style={{ color: "var(--cy300)" }}>
                            Emailed from JD review
                          </div>
                        ) : c.status === "applied" ? (
                          <div className="xs" style={{ color: "var(--cy300)" }}>
                            Applied through Job openings
                          </div>
                        ) : (
                          <div className="xs muted">{c.file_name}</div>
                        )}
                      </td>
                      <td className="small">{c.job_role || "—"}</td>
                      <td>{c.origin}</td>
                      <td>{formatYears(c.total_years)}</td>
                      <td>
                        <span className={`badge ${c.status === "new" ? "" : "b-cyan"}`}>{STATUS_LABEL[c.status] ?? c.status}</span>
                      </td>
                      <td style={{ color: days <= 14 ? "var(--fair)" : undefined }}>{days === 0 ? "today" : `in ${days} days`}</td>
                      <td>
                        <button type="button" className="btn ghost sm" aria-label={`Delete ${displayName(c, blind)}`} title="Delete" onClick={() => setConfirmOne(c)}>
                          🗑
                        </button>
                      </td>
                    </tr>
                  );
                })}
                {rows.length === 0 && (
                  <tr>
                    <td colSpan={7} className="muted" style={{ textAlign: "center", padding: 24 }}>
                      {jobFilter ? "No one is linked to this job yet." : "No resumes yet. Add some on the left, then match them against a JD."}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <CandidateDrawer
        candidate={null}
        resume={opened}
        detail={null}
        error={null}
        blind={blind}
        onClose={() => setOpenId(null)}
        onUpdate={(id, patch) => updateResume(id, patch)}
      />

      <Modal open={confirmAll} onClose={() => setConfirmAll(false)}>
        <h3>Delete every resume?</h3>
        <p className="cd">This permanently deletes all {pool?.total ?? 0} resumes and their notes. It cannot be undone.</p>
        <div className="row end" style={{ marginTop: 16 }}>
          <button type="button" className="btn out" onClick={() => setConfirmAll(false)}>
            Cancel
          </button>
          <button
            type="button"
            className="btn danger"
            onClick={() =>
              removeAll().then(
                () => {
                  toast("All resumes deleted");
                  setConfirmAll(false);
                },
                (e) => toast.error(errorMessage(e)),
              )
            }
          >
            Delete all
          </button>
        </div>
      </Modal>
      <Modal open={!!confirmOne} onClose={() => setConfirmOne(null)}>
        {confirmOne && (
          <>
            <h3>Delete this resume?</h3>
            <p className="cd">
              {displayName(confirmOne, blind)} ({confirmOne.file_name}) and its notes will be deleted.
            </p>
            <div className="row end" style={{ marginTop: 16 }}>
              <button type="button" className="btn out" onClick={() => setConfirmOne(null)}>
                Cancel
              </button>
              <button
                type="button"
                className="btn danger"
                onClick={() =>
                  removeResume(confirmOne.id).then(
                    () => {
                      toast("Resume deleted");
                      setConfirmOne(null);
                    },
                    (e) => toast.error(errorMessage(e)),
                  )
                }
              >
                Delete
              </button>
            </div>
          </>
        )}
      </Modal>
    </>
  );
}

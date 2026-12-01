import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { fmtD } from "@/components/pv";
import { FitRing } from "@/components/resume/ui";
import { errorMessage } from "@/lib/api";
import { openingApi } from "@/lib/openingApi";
import { applyState, isConfidential, matchChip, openingLocation } from "@/lib/openings";
import type { OpeningDetail } from "@/lib/openingTypes";

/** One job opening: the full JD, the seeker's match, and Apply with a resume they choose. */
export default function Opening() {
  const { id } = useParams();
  const jobId = Number(id);
  const navigate = useNavigate();
  const [job, setJob] = useState<OpeningDetail | null>(null);
  const [resumeId, setResumeId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);

  useEffect(() => {
    setSent(false);
    openingApi.get(jobId).then(
      (j) => {
        setJob(j);
        setResumeId(j.my_resumes[0]?.id ?? null);
      },
      (e) => {
        toast.error(errorMessage(e));
        navigate("/openings", { replace: true });
      },
    );
  }, [jobId, navigate]);

  if (!job) return <p className="small muted">Loading the job…</p>;

  const chip = matchChip(job.match);
  const state = applyState(job, job.my_resumes);

  const apply = async () => {
    if (resumeId === null) return;
    setBusy(true);
    try {
      await openingApi.apply(job.id, resumeId);
      setJob({ ...job, applied: true });
      setSent(true);
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader
        title={job.role}
        description={[job.company, openingLocation(job), job.years ? `${job.years}+ yrs` : ""].filter(Boolean).join(" · ")}
        actions={
          <Link className="btn out" to="/openings">
            ← Job openings
          </Link>
        }
      />
      <div style={{ display: "grid", gridTemplateColumns: "minmax(0,1fr) minmax(0,320px)", gap: 18 }} className="rvw">
        <div className="card pad" style={{ minWidth: 0 }}>
          <h2 className="ch">Job description</h2>
          <p className="cd">
            Posted {fmtD(job.updated_at)}
            {job.expiry_date ? ` · Open until ${fmtD(job.expiry_date)}` : ""}
          </p>
          {job.skills.length > 0 && (
            <div className="row" style={{ gap: 6, margin: "10px 0" }}>
              {job.skills.map((s) => (
                <span key={s} className="badge">
                  {s}
                </span>
              ))}
            </div>
          )}
          <div className="entry small" style={{ marginTop: 12, whiteSpace: "pre-wrap", lineHeight: 1.7 }}>
            {job.jd_text}
          </div>
        </div>
        <div className="stack" style={{ gap: 18 }}>
          <div className="card pad">
            <h2 className="ch">Your match</h2>
            {job.match === null || !chip ? (
              <p className="cd">Build a resume to see how well you match this job.</p>
            ) : (
              <div className="row" style={{ gap: 12, marginTop: 10 }}>
                <FitRing score={job.match} caption="match" />
                <div>
                  <span className={`badge ${chip.cls}`}>{chip.text}</span>
                  <div className="xs muted" style={{ marginTop: 6 }}>
                    Against "{job.my_resumes[0]?.title}", scored the way the employer's Talent Match scores it.
                  </div>
                </div>
              </div>
            )}
          </div>
          <div className="card pad">
            <h2 className="ch">Apply</h2>
            {sent && (
              <div className="cyanbox" role="status" style={{ marginTop: 10 }}>
                ✓ Application sent. Your resume is now with {isConfidential(job) ? "the employer" : job.company}.{" "}
                <Link to="/openings?tab=applied">See my applications</Link>
              </div>
            )}
            {state === "applied" && !sent && (
              <p className="cd">
                <span className="badge b-good">✓ Applied</span> You've applied to this job. <Link to="/openings?tab=applied">See my applications</Link>
              </p>
            )}
            {state === "no-resume" && (
              <p className="cd">
                You need a resume to apply. <Link to="/resumes/new">Build one in the Resume builder</Link>, then come back to apply.
              </p>
            )}
            {state === "ready" && (
              <>
                <p className="cd">The employer gets this resume as text, with the name and email written on it. Applying shares it with them.</p>
                <div className="fld" style={{ marginTop: 10 }}>
                  <label className="lbl" htmlFor="apply-resume">
                    Resume to send
                  </label>
                  <select className="sel" id="apply-resume" value={resumeId ?? ""} onChange={(e) => setResumeId(Number(e.target.value))}>
                    {job.my_resumes.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.title}
                      </option>
                    ))}
                  </select>
                </div>
                <button type="button" className="btn cyan" style={{ marginTop: 12 }} disabled={busy || resumeId === null} onClick={() => void apply()}>
                  {busy ? "Applying…" : "Apply"}
                </button>
              </>
            )}
          </div>
        </div>
      </div>
    </>
  );
}

import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { fmtD } from "@/components/pv";
import { FitRing } from "@/components/resume/ui";
import { errorMessage } from "@/lib/api";
import { openingApi } from "@/lib/openingApi";
import { APPLICATION_STATUS_CLASS, matchChip, openingLocation } from "@/lib/openings";
import type { Application, Opening } from "@/lib/openingTypes";

type Tab = "open" | "applied";

/** Job openings (job-seeker side): jobs employers posted on TechParity, each scored against the seeker's newest
 * resume, and the seeker's own applications. */
export default function Openings() {
  const [params, setParams] = useSearchParams();
  const tab: Tab = params.get("tab") === "applied" ? "applied" : "open";
  const [q, setQ] = useState("");
  const [place, setPlace] = useState("");
  const [filtered, setFiltered] = useState(false);
  const [jobs, setJobs] = useState<Opening[] | null>(null);
  const [apps, setApps] = useState<Application[] | null>(null);
  const [busy, setBusy] = useState(false);

  const search = useCallback(async (query: string, location: string) => {
    setBusy(true);
    try {
      setJobs(await openingApi.list(query, location));
      setFiltered(!!(query.trim() || location.trim()));
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void search("", "");
  }, [search]);

  useEffect(() => {
    if (tab !== "applied") return;
    openingApi.applications().then(setApps, (e) => toast.error(errorMessage(e)));
  }, [tab]);

  const setTab = (next: Tab) => setParams(next === "applied" ? { tab: "applied" } : {}, { replace: true });

  return (
    <>
      <PageHeader title="Job openings" description="Jobs employers posted on TechParity, each scored against your most recently updated resume." />
      <div className="segt" style={{ marginBottom: 12 }}>
        <button type="button" className={tab === "open" ? "on" : ""} aria-pressed={tab === "open"} onClick={() => setTab("open")}>
          Open jobs
        </button>
        <button type="button" className={tab === "applied" ? "on" : ""} aria-pressed={tab === "applied"} onClick={() => setTab("applied")}>
          My applications
        </button>
      </div>

      {tab === "open" ? (
        <div className="card pad">
          <form
            className="row"
            style={{ gap: 8, marginBottom: 6 }}
            onSubmit={(e) => {
              e.preventDefault();
              void search(q, place);
            }}
          >
            <input className="inp" style={{ maxWidth: 280 }} value={q} onChange={(e) => setQ(e.target.value)} aria-label="Role, skill or company" placeholder="Role, skill or company" maxLength={80} />
            <input className="inp" style={{ maxWidth: 200 }} value={place} onChange={(e) => setPlace(e.target.value)} aria-label="Location" placeholder="City or country" maxLength={80} />
            <button type="submit" className="btn" disabled={busy}>
              {busy ? "Searching…" : "🔎 Search"}
            </button>
          </form>
          {jobs && jobs.length > 0 && jobs.every((j) => j.match === null) && (
            <p className="xs muted">
              Build a resume in the <Link to="/resumes/new">Resume builder</Link> to see how well you match each job.
            </p>
          )}
          {busy && !jobs && <p className="small muted">Loading jobs…</p>}
          {jobs && jobs.length === 0 && <p className="small muted">{filtered ? "No open jobs match these filters. Try a broader search." : "No open jobs right now."}</p>}
          {jobs?.map((j) => {
            const chip = matchChip(j.match);
            return (
              <div key={j.id} className="job">
                {j.match === null ? <div /> : <FitRing score={j.match} caption="match" />}
                <div style={{ minWidth: 0 }}>
                  <Link to={`/openings/${j.id}`} style={{ color: "#fff", fontWeight: 700 }}>
                    {j.role}
                  </Link>
                  <div className="small muted">
                    {[j.company, openingLocation(j), j.years ? `${j.years}+ yrs` : "", `Posted ${fmtD(j.updated_at)}`].filter(Boolean).join(" · ")}
                  </div>
                  <div className="row" style={{ gap: 6, margin: "6px 0" }}>
                    {chip && <span className={`badge ${chip.cls}`}>{chip.text}</span>}
                    {j.applied && <span className="badge b-good">✓ Applied</span>}
                    {j.skills.slice(0, 6).map((s) => (
                      <span key={s} className="badge">
                        {s}
                      </span>
                    ))}
                  </div>
                  <div className="xs muted">{j.snippet}</div>
                </div>
                <div className="stack" style={{ gap: 6, alignItems: "stretch" }}>
                  <Link className={j.applied ? "btn sec sm" : "btn sm"} to={`/openings/${j.id}`}>
                    {j.applied ? "View job" : "View & apply"}
                  </Link>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="card pad">
          <h2 className="ch">My applications</h2>
          <p className="cd">Every job you applied to, including ones the employer has since closed.</p>
          <div className="sx">
            <table className="tbl">
              <thead>
                <tr>
                  <th>Role · company</th>
                  <th>Applied</th>
                  <th>Job status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {(apps ?? []).map((a) => (
                  <tr key={a.id}>
                    <td>
                      <b style={{ color: "#fff" }}>{a.role}</b>
                      <div className="xs muted">{a.company}</div>
                    </td>
                    <td className="small">{fmtD(a.created_at)}</td>
                    <td>
                      <span className={`badge ${APPLICATION_STATUS_CLASS[a.job_status]}`}>{a.job_status}</span>
                    </td>
                    <td>
                      {a.job_status === "Open" ? (
                        <Link className="btn sec sm" to={`/openings/${a.job_id}`}>
                          View job
                        </Link>
                      ) : (
                        <span className="xs muted">No longer taking applications</span>
                      )}
                    </td>
                  </tr>
                ))}
                {apps && apps.length === 0 && (
                  <tr>
                    <td colSpan={4} className="muted" style={{ textAlign: "center", padding: 24 }}>
                      No applications yet.{" "}
                      <a
                        href="#"
                        onClick={(e) => {
                          e.preventDefault();
                          setTab("open");
                        }}
                      >
                        Browse open jobs
                      </a>
                      .
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </>
  );
}

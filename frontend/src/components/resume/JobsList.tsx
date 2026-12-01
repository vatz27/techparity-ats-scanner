import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { errorMessage } from "@/lib/api";
import { LEVELS, toPlainText } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { AuditPrefill, Job, JobResults, ResumeData } from "@/lib/resumeTypes";

import { FitRing, fitColor } from "./ui";

const COUNTRIES = ["Anywhere", "Remote", "India", "Singapore", "United States", "United Kingdom", "United Arab Emirates", "Australia", "Canada", "Germany"];
const APPLIED_KEY = "techparity-applied-jobs";

function readApplied(): Record<string, string> {
  try {
    return JSON.parse(localStorage.getItem(APPLIED_KEY) ?? "{}") as Record<string, string>;
  } catch {
    return {};
  }
}

export function ago(iso: string | null): string {
  if (!iso) return "";
  const days = Math.floor((Date.now() - new Date(iso).getTime()) / 864e5);
  if (!Number.isFinite(days)) return "";
  if (days <= 0) return "today";
  if (days === 1) return "1 day ago";
  if (days < 7) return `${days} days ago`;
  if (days < 30) return `${Math.floor(days / 7)} week${days < 14 ? "" : "s"} ago`;
  return `${Math.floor(days / 30)} mo ago`;
}

export const fitLabel = (s: number) => (s >= 80 ? "Excellent" : s >= 65 ? "Good" : s >= 45 ? "Fair" : "Low");
const fitBadge = (s: number) => (s >= 80 ? "b-good" : s >= 65 ? "b-indigo" : s >= 50 ? "b-fair" : "");

function guessCountry(location: string): string {
  const l = location.toLowerCase();
  if (/\b(bengaluru|bangalore|chennai|mumbai|delhi|hyderabad|pune|kolkata|india)\b/.test(l)) return "India";
  return COUNTRIES.find((c) => l.includes(c.toLowerCase())) ?? "Anywhere";
}

/** jobsSection: live jobs from free job boards, each scored against this resume. Only the search terms leave the server. */
export function JobsList({
  resumeId,
  data,
  defaultRole,
  level,
  versionLabel,
}: {
  resumeId?: number;
  data: ResumeData;
  defaultRole: string;
  level?: string;
  versionLabel?: string;
}) {
  const navigate = useNavigate();
  const [role, setRole] = useState(defaultRole);
  const [country, setCountry] = useState(() => guessCountry(data.personal.location));
  const [lvl, setLvl] = useState(level && (LEVELS as readonly string[]).includes(level) ? level : "Any level");
  const [remote, setRemote] = useState(true);
  const [res, setRes] = useState<JobResults | null>(null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const [applied, setApplied] = useState<Record<string, string>>(readApplied);

  const search = async (r = role) => {
    if (!r.trim()) return void toast.error("Enter a role or keywords");
    setBusy(true);
    try {
      setRes(
        await resumeApi.searchJobs({
          role: r.trim(),
          country: country === "Anywhere" ? "" : country,
          level: lvl === "Any level" ? "" : lvl,
          include_remote: remote,
          resume_id: resumeId,
        }),
      );
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    if (defaultRole.trim()) void search(defaultRole);
    // Search once on open with the suggested role; later searches are explicit.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const jobs = res?.jobs ?? [];
  const stats = useMemo(() => {
    const scores = jobs.map((j) => j.fit?.score ?? 0);
    return [
      [String(jobs.length), "jobs scored against your resume"],
      [jobs.length ? String(Math.round(scores.reduce((a, b) => a + b, 0) / jobs.length)) : "—", "average fit"],
      [String(scores.filter((s) => s >= 80).length), "excellent matches (80+)"],
      [String(scores.filter((s) => s >= 65 && s < 80).length), "good matches (65–79)"],
    ];
  }, [jobs]);

  const markApplied = (job: Job) => {
    const next = { ...applied, [job.id]: versionLabel ? `with ${versionLabel}` : "" };
    setApplied(next);
    try {
      localStorage.setItem(APPLIED_KEY, JSON.stringify(next));
    } catch {
      // Private mode: the mark lasts for this visit only.
    }
    toast.success(`Opened the job site. Marked as applied${versionLabel ? ` with resume ${versionLabel}` : ""}`);
  };

  const audit = (job: Job) => {
    const state: AuditPrefill = {
      resumeText: toPlainText(data),
      jdTitle: job.title,
      jdText: [job.title, job.company, job.snippet, job.tags.length ? `Skills: ${job.tags.join(", ")}` : ""].filter(Boolean).join("\n"),
    };
    toast.success(`New Audit filled with your resume and the "${job.title}" job`);
    navigate("/audits/new", { state });
  };

  const down = (res?.sources ?? []).filter((s) => !s.ok);

  return (
    <div>
      <form
        className="row"
        style={{ margin: "12px 0", gap: 8 }}
        onSubmit={(e) => {
          e.preventDefault();
          void search();
        }}
      >
        <input className="inp" style={{ maxWidth: 260 }} value={role} onChange={(e) => setRole(e.target.value)} aria-label="Role or keywords" placeholder="Role or keywords" />
        <select className="sel" style={{ width: 150 }} aria-label="Country" value={country} onChange={(e) => setCountry(e.target.value)}>
          {COUNTRIES.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
        <select className="sel" style={{ width: 150 }} aria-label="Level" value={lvl} onChange={(e) => setLvl(e.target.value)}>
          {["Any level", ...LEVELS].map((l) => (
            <option key={l}>{l}</option>
          ))}
        </select>
        <button type="submit" className="btn" disabled={busy}>
          {busy ? "Searching…" : "🔎 Search jobs"}
        </button>
        <label className="sw">
          <input type="checkbox" checked={remote} onChange={(e) => setRemote(e.target.checked)} />
          Include remote jobs open worldwide
        </label>
      </form>
      <div className="g4" style={{ marginBottom: 10 }}>
        {stats.map(([v, l]) => (
          <div key={l} className="stat" style={{ padding: 12 }}>
            <div className="v num" style={{ fontSize: 22 }}>
              {v}
            </div>
            <span className="xs muted">{l}</span>
          </div>
        ))}
      </div>
      {down.length > 0 && (
        <div className="amberbox" style={{ marginBottom: 10 }}>
          {down.map((s) => s.name).join(", ")} didn't answer this time, so their jobs are missing.
        </div>
      )}
      {busy && !res && <p className="small muted">Searching the job boards…</p>}
      {res && jobs.length === 0 && <p className="small muted">No jobs found for these filters. Try a broader role, another country or include remote jobs.</p>}
      {jobs.map((j) => {
        const fit = j.fit;
        const s = fit?.score ?? 0;
        const m = fit?.matched.length ?? 0;
        const p = fit?.partial.length ?? 0;
        const x = fit?.missing.length ?? 0;
        const tot = fit?.total || m + p + x || 1;
        const isOpen = open === j.id;
        return (
          <div key={j.id} className="job">
            <FitRing score={s} />
            <div style={{ minWidth: 0 }}>
              <div className="row" style={{ gap: 8 }}>
                <span className="dot" style={{ background: fitColor(s), width: 12, height: 12, borderRadius: 4 }} />
                <b style={{ color: "#fff" }}>{j.title}</b>
              </div>
              <div className="small muted">{[j.company, j.location || (j.remote ? "Remote" : ""), ago(j.posted_at)].filter(Boolean).join(" · ")}</div>
              <div className="row" style={{ gap: 6, margin: "6px 0" }}>
                <span className={`badge ${fitBadge(s)}`}>{fit?.label || fitLabel(s)} match</span>
                {j.salary && <span className="badge">{j.salary}</span>}
                <span className="badge">via {j.source}</span>
                {j.tags.slice(0, 5).map((t) => (
                  <span key={t} className="badge">
                    {t}
                  </span>
                ))}
              </div>
              {fit && (
                <>
                  <div className="stackbar">
                    <i style={{ width: `${(m / tot) * 100}%`, background: "#34d399" }} />
                    <i style={{ width: `${(p / tot) * 100}%`, background: "#fbbf24" }} />
                  </div>
                  <div className="xs muted" style={{ marginTop: 4 }}>
                    {m} matched · {p} partial · {x} missing of {tot} JD skills
                  </div>
                </>
              )}
              {isOpen && fit && (
                <div className="small" style={{ marginTop: 8 }}>
                  {fit.matched.length > 0 && (
                    <div>
                      <b>Matched:</b> <span className="muted">{fit.matched.join(", ")}</span>
                    </div>
                  )}
                  {fit.partial.length > 0 && (
                    <div>
                      <b>Partial:</b> <span className="muted">{fit.partial.map((q) => `${q.skill} ≈ ${q.via}`).join(", ")}</span>
                    </div>
                  )}
                  {fit.missing.length > 0 && (
                    <div>
                      <b>Missing:</b> <span className="muted">{fit.missing.join(", ")}</span>
                    </div>
                  )}
                  {fit.tips.length > 0 && <div style={{ marginTop: 4 }}>{fit.tips.map((tip) => `💡 ${tip}`).join(" · ")}</div>}
                </div>
              )}
            </div>
            <div className="stack" style={{ gap: 6, alignItems: "stretch" }}>
              {j.id in applied ? (
                <span className="badge b-good" style={{ justifyContent: "center" }}>
                  ✓ Applied {applied[j.id]}
                </span>
              ) : (
                <a className="btn sm" href={j.url} target="_blank" rel="noopener noreferrer" onClick={() => markApplied(j)}>
                  Apply now ↗
                </a>
              )}
              <button type="button" className="btn sec sm" onClick={() => audit(j)}>
                Audit against this job
              </button>
              <button type="button" className="btn ghost sm" aria-expanded={isOpen} disabled={!fit} onClick={() => setOpen(isOpen ? null : j.id)}>
                {isOpen ? "Hide details ▴" : "Why this score ▾"}
              </button>
            </div>
          </div>
        );
      })}
      {res && res.links.length > 0 && (
        <p className="xs muted" style={{ margin: "12px 0 0" }}>
          Search the big job sites with the same filters:{" "}
          {res.links.map((l, i) => (
            <span key={l.url}>
              {i > 0 && " · "}
              <a href={l.url} target="_blank" rel="noopener noreferrer">
                {l.name}
              </a>
            </span>
          ))}
        </p>
      )}
    </div>
  );
}

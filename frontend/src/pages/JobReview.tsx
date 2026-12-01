import { useCallback, useEffect, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { FitRingPv, Modal, fmtD } from "@/components/pv";
import { errorMessage } from "@/lib/api";
import {
  DEFAULT_EMAIL_BODY,
  EMAIL_PLACEHOLDERS,
  LOG_MODE_NOTE,
  canEmail,
  emailResultMessage,
  fillTemplate,
  fixable,
  highlightParts,
  jobStatusLabel,
  profileName,
  wordCount,
} from "@/lib/hiring";
import { hiringApi } from "@/lib/hiringApi";
import type { HiringJob, HiringReview, HiringSuggestion, SuggestedProfile } from "@/lib/hiringTypes";
import { useAuth } from "@/store/auth";
import { useTalent } from "@/store/talent";

import { STATUS_CLASS } from "./HiringDashboard";

type Tab = "ai" | "roles" | "email" | "tailor" | "profiles";
const TABS: Tab[] = ["ai", "roles", "email", "tailor", "profiles"];
const EMAIL_KEY = "techparity-outreach-email";
const THRESHOLDS = [80, 65, 50, 0] as const;

interface EmailDraft {
  from_name: string;
  reply_to: string;
  company: string;
  subject: string;
  body: string;
}

function readEmail(): Partial<EmailDraft> {
  try {
    const data: unknown = JSON.parse(localStorage.getItem(EMAIL_KEY) ?? "null");
    return data && typeof data === "object" ? (data as Partial<EmailDraft>) : {};
  } catch {
    return {};
  }
}

const SEV_BORDER = { high: "#f43f5e", med: "#f59e0b", low: "#64748b" } as const;
const SEV_BADGE = { high: "b-poor", med: "b-fair", low: "" } as const;
const SEV_LABEL = { high: "High", med: "Medium", low: "Low" } as const;
const qColor = (q: number) => (q >= 75 ? "#34d399" : q >= 50 ? "#fbbf24" : "#fb7185");
const markStyle = { background: "rgba(99,102,241,.3)", color: "#e0e7ff", borderRadius: 3, padding: "0 2px" };

/** Readable text for an opaque fix operation from the API. */
function fixText(fix: unknown): string | null {
  if (typeof fix === "string") return fix;
  if (fix && typeof fix === "object") {
    const f = fix as Record<string, unknown>;
    for (const key of ["to", "after", "text", "replace"]) if (typeof f[key] === "string" && f[key]) return f[key] as string;
  }
  return null;
}

/** Port of the preview's V.jobreview (with jdSuggestions), on /api/hiring/jobs/{id}/*. */
export default function JobReview() {
  const jobId = Number(useParams().id);
  const navigate = useNavigate();
  const user = useAuth((s) => s.user);
  const blind = useTalent((s) => s.blind);
  const [params, setParams] = useSearchParams();
  const t = params.get("tab") as Tab | null;
  const tab: Tab = t && TABS.includes(t) ? t : "ai";
  const setTab = (next: Tab) => setParams({ tab: next }, { replace: true });

  const [J, setJ] = useState<HiringJob | null>(null);
  const [review, setReview] = useState<HiringReview | null>(null);
  const [profiles, setProfiles] = useState<SuggestedProfile[]>([]);
  const [emailMode, setEmailMode] = useState<"smtp" | "log" | null>(null);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [tailored, setTailored] = useState("");
  const [threshold, setThreshold] = useState<(typeof THRESHOLDS)[number]>(0);
  const [sendTo, setSendTo] = useState<SuggestedProfile | null>(null);
  const [busy, setBusy] = useState(false);
  const [em, setEm] = useState<EmailDraft>(() => {
    const s = readEmail();
    return {
      from_name: s.from_name ?? user?.name ?? "",
      reply_to: s.reply_to ?? user?.email ?? "",
      company: s.company ?? "",
      subject: s.subject ?? "{role} opportunity at {company}",
      body: s.body ?? DEFAULT_EMAIL_BODY,
    };
  });

  const loadProfiles = useCallback(() => {
    hiringApi.profiles(jobId).then(
      (o) => {
        setProfiles(o.profiles);
        setEmailMode(o.email_mode);
      },
      // One id for every job-page error, so a refused job (e.g. trial ended) shows one toast, not one per call.
      (e) => toast.error(errorMessage(e), { id: "job-review" }),
    );
  }, [jobId]);

  useEffect(() => {
    let live = true;
    hiringApi.get(jobId).then(
      (j) => {
        if (!live) return;
        setJ(j);
        setEm((e) => (e.company ? e : { ...e, company: j.client ?? "" }));
        // Only once the job loaded: a bad job id gives one "not found" toast, not one per call.
        hiringApi.review(jobId).then(
          (r) => {
            if (!live) return;
            setReview(r);
            setTailored(r.tailored_jd);
          },
          (e) => {
            if (!live) return;
            setReviewError(errorMessage(e));
            toast.error(errorMessage(e), { id: "job-review" });
          },
        );
        loadProfiles();
      },
      (e) => {
        toast.error(errorMessage(e), { id: "job-review" });
        navigate("/hiring", { replace: true });
      },
    );
    return () => {
      live = false;
    };
  }, [jobId, navigate, loadProfiles]);

  const setEmail = (patch: Partial<EmailDraft>) =>
    setEm((e) => {
      const next = { ...e, ...patch };
      try {
        localStorage.setItem(EMAIL_KEY, JSON.stringify(next));
      } catch {
        // storage blocked
      }
      return next;
    });

  const applied = (out: { job: HiringJob; review: HiringReview }) => {
    setJ(out.job);
    setReview(out.review);
    setTailored(out.review.tailored_jd);
    loadProfiles();
  };

  const fix = async (s: HiringSuggestion | null) => {
    setBusy(true);
    try {
      applied(await hiringApi.applyFixes(jobId, s ? [s.id] : []));
      toast(s ? `Applied: ${s.title}` : "Applied the available fixes — reviewing again");
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const adoptTailored = async () => {
    setBusy(true);
    try {
      applied(await hiringApi.useTailored(jobId, tailored));
      setTab("ai");
      toast("Using the tailored JD — reviewing again");
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  // Filled the same way the server fills the email it sends (company, skills, first name).
  const company = em.company.trim() || J?.client || user?.name || "";
  const vars = (p: SuggestedProfile | null) => ({
    candidate: p ? p.name || "there" : "Candidate",
    role: J?.role ?? "",
    company,
    location: J?.location ?? "",
    matched: p?.matched ?? [],
    from_name: em.from_name,
  });

  const send = async () => {
    if (!sendTo) return;
    setBusy(true);
    try {
      const out = await hiringApi.email(jobId, {
        key: sendTo.key,
        subject: em.subject,
        body: em.body,
        from_name: em.from_name,
        reply_to: em.reply_to,
        company,
      });
      toast(emailResultMessage(sendTo.name, out));
      setProfiles((all) => all.map((p) => (p.key === sendTo.key ? { ...p, contacted: true } : p)));
      setSendTo(null);
      hiringApi.get(jobId).then(setJ, () => undefined);
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  if (!J) return <p className="muted">Loading…</p>;

  const sug = review?.suggestions ?? [];
  const canFix = fixable(sug);
  const emailOk = canEmail(J);
  const words = review?.words ?? wordCount(J.jd_text);
  const q = review?.quality ?? J.quality ?? 0;
  const best = profiles[0];
  const shown = profiles.filter((p) => p.fit >= threshold);
  const preview = profiles.find((p) => p.email) ?? null;

  let body: ReactNode = <p className="muted">{reviewError ?? "Reviewing the JD…"}</p>;
  if (review && tab === "ai") {
    body = (
      <div style={{ display: "grid", gridTemplateColumns: "minmax(0,1.5fr) minmax(0,1fr)", gap: 20 }} className="rvw">
        <div>
          <div className="row between">
            <b style={{ color: "#fff" }}>How to improve this JD</b>
            {canFix.length > 0 && (
              <button type="button" className="btn cyan sm" disabled={busy} onClick={() => void fix(null)}>
                ✨ Fix all ({canFix.length})
              </button>
            )}
          </div>
          {sug.length ? (
            sug.map((s) => {
              const fixes = s.fixes.map(fixText).filter((x): x is string => !!x);
              return (
                <div className="entry" key={s.id} style={{ marginTop: 10, borderLeft: `3px solid ${SEV_BORDER[s.severity]}` }}>
                  <div className="row between">
                    <div className="row" style={{ gap: 8 }}>
                      <span className={`badge ${SEV_BADGE[s.severity]}`}>{SEV_LABEL[s.severity]}</span>
                      <b style={{ color: "#fff" }}>{s.title}</b>
                    </div>
                    {s.fixes.length > 0 && (
                      <button type="button" className="btn sec sm" disabled={busy} onClick={() => void fix(s)}>
                        Apply fix
                      </button>
                    )}
                  </div>
                  <p className="small muted" style={{ margin: "6px 0" }}>
                    {s.desc}
                  </p>
                  {s.evidence.map((e) => (
                    <div className="mono xs del" key={e}>
                      {e}
                    </div>
                  ))}
                  {fixes.map((f) => (
                    <div className="mono xs ins" key={f}>
                      {s.evidence.length ? "" : "+ "}
                      {f}
                    </div>
                  ))}
                </div>
              );
            })
          ) : (
            <div className="entry" style={{ marginTop: 10 }}>
              <span className="badge b-good">Good</span> <b style={{ color: "#fff" }}>No issues found</b>
              <p className="small muted" style={{ margin: "6px 0 0" }}>
                This JD is clear, specific and inclusive.
              </p>
            </div>
          )}
          {review.strengths.length > 0 && (
            <>
              <p className="lbl" style={{ marginTop: 16 }}>
                What's already good
              </p>
              <ul className="small muted" style={{ margin: 0, paddingLeft: 18, lineHeight: 1.8 }}>
                {review.strengths.map((s) => (
                  <li key={s}>✓ {s}</li>
                ))}
              </ul>
            </>
          )}
        </div>
        <div>
          <b style={{ color: "#fff" }}>ATS keywords in this JD</b>
          <p className="xs muted">Candidates are scored against these skills. Equivalent skills (e.g. AWS ↔ Azure) count as partial matches.</p>
          {review.categories.map((c) => (
            <div key={c.name}>
              <p className="lbl" style={{ margin: "10px 0 4px" }}>
                {c.name}
              </p>
              {c.skills.map((k) => (
                <span className="tag" key={k} style={{ borderColor: "#155e75", color: "var(--cy300)" }}>
                  {k}
                </span>
              ))}
            </div>
          ))}
        </div>
      </div>
    );
  } else if (review && tab === "roles") {
    body = (
      <>
        <p className="small muted" style={{ marginTop: 0 }}>
          Standard roles this JD lines up with, from the skills it asks for and the title. Use the closest one to sanity-check the title and level.
        </p>
        <div className="g2">
          {review.roles.map((r, i) => (
            <div className="entry" key={r.title} style={i === 0 ? { borderColor: "var(--cy)" } : undefined}>
              <div className="row between">
                <b style={{ color: "#fff" }}>{r.title}</b>
                <b className="num" style={{ color: r.pct >= 75 ? "var(--good)" : r.pct >= 50 ? "var(--fair)" : "var(--poor)" }}>
                  {r.pct}%
                </b>
              </div>
              <div className="xs muted">
                {r.domain} · {r.level}
              </div>
              <div className="bar" style={{ margin: "8px 0" }}>
                <span style={{ width: `${r.pct}%`, background: "var(--cy)" }} />
              </div>
              {r.matched.map((k) => (
                <span className="tag ok" key={k}>
                  ✓ {k}
                </span>
              ))}
              {r.missing.map((k) => (
                <span className="tag" key={k} title="Typical for this role but not in your JD">
                  + {k}
                </span>
              ))}
            </div>
          ))}
        </div>
      </>
    );
  } else if (review && tab === "email") {
    body = (
      <div className="g2" style={{ alignItems: "start" }}>
        <div className="stack" style={{ gap: 10 }}>
          <b style={{ color: "#fff" }}>Outreach email</b>
          <div className="g2">
            <div className="fld">
              <label className="lbl" htmlFor="em-fn">
                From name
              </label>
              <input className="inp" id="em-fn" value={em.from_name} placeholder="Your name" onChange={(e) => setEmail({ from_name: e.target.value })} />
            </div>
            <div className="fld">
              <label className="lbl" htmlFor="em-fe">
                Reply-to email (replies go here)
              </label>
              <input className="inp" id="em-fe" value={em.reply_to} placeholder="you@company.com" onChange={(e) => setEmail({ reply_to: e.target.value })} />
            </div>
          </div>
          <div className="fld">
            <label className="lbl" htmlFor="em-co">
              Company
            </label>
            <input className="inp" id="em-co" value={em.company} placeholder="Company name" onChange={(e) => setEmail({ company: e.target.value })} />
          </div>
          <div className="fld">
            <label className="lbl" htmlFor="em-su">
              Subject
            </label>
            <input className="inp" id="em-su" value={em.subject} onChange={(e) => setEmail({ subject: e.target.value })} />
          </div>
          <div className="fld">
            <label className="lbl" htmlFor="em-bd">
              Email content
            </label>
            <textarea className="ta prose" id="em-bd" rows={10} value={em.body} onChange={(e) => setEmail({ body: e.target.value })} />
          </div>
          <p className="xs muted" style={{ margin: 0 }}>
            Placeholders: {EMAIL_PLACEHOLDERS.join(" ")}
          </p>
          {emailMode === "log" && <div className="amberbox small">{LOG_MODE_NOTE}: emails you send here are not delivered.</div>}
        </div>
        <div>
          <b style={{ color: "#fff" }}>Preview for {preview ? profileName(preview, blind) : "a candidate"}</b>
          <div className="entry small" style={{ marginTop: 10, lineHeight: 1.7 }}>
            <div>
              <span className="muted">From:</span> {em.from_name} · <span className="muted">Reply-to:</span> {em.reply_to}
            </div>
            <div>
              <span className="muted">To:</span> {preview?.email ?? "—"}
            </div>
            <div>
              <span className="muted">Subject:</span> {fillTemplate(em.subject, vars(preview))}
            </div>
            <hr style={{ borderColor: "var(--pv-border)" }} />
            <div style={{ whiteSpace: "pre-wrap" }}>{fillTemplate(em.body, vars(preview))}</div>
          </div>
          <p className="xs muted">"Send" on a suggested profile sends this email from the server and adds that person to your candidate pool as Contacted.</p>
        </div>
      </div>
    );
  } else if (review && tab === "tailor") {
    body = (
      <div className="g2" style={{ alignItems: "start" }}>
        <div>
          <b style={{ color: "#fff" }}>Your JD</b>{" "}
          <span className="xs muted">
            <mark style={markStyle}>highlighted</mark> = ATS keywords
          </span>
          <div className="entry small" style={{ marginTop: 8, whiteSpace: "pre-wrap", lineHeight: 1.7 }}>
            {highlightParts(J.jd_text, review.skills).map((p, i) =>
              p.hit ? (
                <mark key={i} style={markStyle}>
                  {p.text}
                </mark>
              ) : (
                <span key={i}>{p.text}</span>
              ),
            )}
          </div>
        </div>
        <div>
          <div className="row between">
            <span>
              <b style={{ color: "#fff" }}>Tailored JD</b> <span className="badge b-cyan">Structured</span>
            </span>
            <div className="row" style={{ gap: 6 }}>
              <button
                type="button"
                className="btn sec sm"
                onClick={() =>
                  navigator.clipboard?.writeText(tailored).then(
                    () => toast("Tailored JD copied"),
                    () => toast("Select the text and copy it"),
                  )
                }
              >
                ⧉ Copy
              </button>
              <button type="button" className="btn cyan sm" disabled={busy || tailored.trim().length < 30} onClick={() => void adoptTailored()}>
                Use this JD ↻
              </button>
            </div>
          </div>
          <textarea className="ta prose" rows={16} style={{ marginTop: 8 }} value={tailored} aria-label="Tailored JD" onChange={(e) => setTailored(e.target.value)} />
        </div>
      </div>
    );
  } else if (tab === "profiles") {
    body = (
      <>
        <div className="row between">
          <div>
            <b style={{ color: "#fff" }}>🏢 Your candidates and suggested profiles ({profiles.length})</b>
            <p className="xs muted" style={{ margin: "2px 0 0" }}>
              TechParity resumes whose owners opted in to employers, plus your own candidate pool, scored against this JD with the Talent Match engine. Sending an
              email adds the person to your candidate pool.
            </p>
          </div>
          <div className="row" style={{ gap: 6 }}>
            {THRESHOLDS.map((x) => (
              <button type="button" key={x} className={`chip${threshold === x ? " on" : ""}`} onClick={() => setThreshold(x)}>
                {x ? `${x}%+` : "All"}
              </button>
            ))}
          </div>
        </div>
        <div className="stack" style={{ gap: 10, marginTop: 12 }}>
          {shown.map((c) => (
            <div className="entry" key={c.key} style={{ display: "grid", gridTemplateColumns: "58px minmax(0,1fr) auto", gap: 14, alignItems: "start" }}>
              <FitRingPv value={c.fit} />
              <div style={{ minWidth: 0 }}>
                <div className="row" style={{ gap: 6 }}>
                  <b style={{ color: "#fff" }}>{profileName(c, blind)}</b>
                  {c === best && <span className="badge b-good">★ Best match</span>}
                  <span className="badge">{c.source === "platform" ? "Platform" : "Your pool"}</span>
                  {c.contacted && <span className="badge b-cyan">✓ Contacted · in your pool</span>}
                </div>
                <div className="small muted">{c.headline}</div>
                <div className="xs" style={{ margin: "4px 0" }}>
                  {c.total_years}y total · {c.relevant_years}y relevant to this JD{J.years ? ` · ${J.years}+ asked` : ""}
                </div>
                {c.matched.map((k) => (
                  <span className="tag ok" key={`m-${k}`}>
                    ✓ {k}
                  </span>
                ))}
                {c.partial.map((p) => (
                  <span className="tag par" key={`p-${p.skill}`}>
                    ≈ {p.skill} ({p.via})
                  </span>
                ))}
                {c.missing.map((k) => (
                  <span className="tag bad" key={`x-${k}`}>
                    ✕ {k}
                  </span>
                ))}
              </div>
              <div className="stack" style={{ gap: 6 }}>
                {c.email ? (
                  c.contacted ? (
                    <Link className="btn sec sm" to={`/hire/candidates?job=${J.id}`}>
                      View in pool
                    </Link>
                  ) : emailOk ? (
                    <button type="button" className="btn cyan sm" onClick={() => setSendTo(c)}>
                      ➤ Send email
                    </button>
                  ) : (
                    <span className="xs muted">{J.status === "Completed" ? "Job completed" : "Job expired"}</span>
                  )
                ) : (
                  <span className="xs muted">No public email</span>
                )}
              </div>
            </div>
          ))}
          {shown.length === 0 && <p className="small muted">{profiles.length ? `No one reaches ${threshold}% fit for this JD.` : "No profiles yet."}</p>}
        </div>
      </>
    );
  }

  return (
    <>
      <div className="row between" style={{ marginBottom: 14 }}>
        <div className="row" style={{ gap: 10 }}>
          <Link className="btn out sm" to={`/hiring/jobs/${J.id}/edit`}>
            ← Back · edit JD
          </Link>
          <b style={{ color: "#fff", fontSize: 18 }}>{J.role}</b>
          <span className="badge b-cyan">Employer</span>
          {J.client && <span className="small muted">🏢 {J.client}</span>}
          <span className="small muted">📍 {J.location}</span>
          <span className={`badge ${STATUS_CLASS[jobStatusLabel(J)] ?? ""}`}>{jobStatusLabel(J)}</span>
          {J.expiry_date && <span className="small muted">Expires {fmtD(J.expiry_date)}</span>}
          {J.years ? <span className="small muted">{J.years}+ yrs</span> : null}
          <span className="small muted">
            {words} words · {review?.skills.length ?? 0} skills
          </span>
        </div>
        <div className="row">
          <Link className="btn sec sm" to="/hiring">
            Hiring dashboard
          </Link>
          <Link className="btn cyan sm" to="/hiring/jobs/new">
            ＋ New job opening
          </Link>
        </div>
      </div>
      <div className="g4" style={{ marginBottom: 16 }}>
        <div className="stat row" style={{ gap: 12, flexWrap: "nowrap" }}>
          <div className="fitr" style={{ background: `conic-gradient(${qColor(q)} ${q}%, var(--pv-muted) 0)` }}>
            <div>
              <div>
                <b className="num">{q}</b>JD
              </div>
            </div>
          </div>
          <div>
            <b style={{ color: "#fff" }}>JD quality</b>
            <div className="xs muted">
              {review ? (sug.length ? `${sug.length} fixes suggested` : "No issues found") : "Reviewing…"} · {review?.mode === "claude" ? "AI review" : "rules review"}
            </div>
          </div>
        </div>
        <div className="stat">
          <div style={{ fontSize: 20 }}>🎚</div>
          <b style={{ color: "#fff" }}>{review?.level || "—"}</b>
          <div className="xs muted">
            {review?.years ? `${review.years}+ years asked · ` : ""}
            {words} words
          </div>
        </div>
        <div className="stat">
          <div style={{ fontSize: 20 }}>🧩</div>
          <b style={{ color: "#fff" }}>{review?.skills.length ?? 0} skills detected</b>
          <div className="xs muted">{(review?.categories ?? []).slice(0, 3).map((c) => c.name).join(" · ")}</div>
        </div>
        <a
          className="stat"
          href="#"
          style={{ cursor: "pointer", textDecoration: "none" }}
          onClick={(e) => {
            e.preventDefault();
            setTab("profiles");
          }}
        >
          <div style={{ fontSize: 20 }}>👥</div>
          <b style={{ color: "#fff" }}>{profiles.filter((c) => c.fit >= 80).length} strong match (80%+)</b>
          <div className="xs muted">
            {profiles.length} suggested{best ? ` · best: ${profileName(best, blind)} ${best.fit}%` : ""} →
          </div>
        </a>
      </div>
      <div className="card pad">
        <div className="tabs" role="tablist">
          {(
            [
              ["ai", "AI suggestions", sug.length],
              ["roles", "Matched roles", null],
              ["email", "Email content", null],
              ["tailor", "Tailor the job", null],
              ["profiles", "Suggested profiles", profiles.length],
            ] as const
          ).map(([k, l, n]) => (
            <button type="button" role="tab" aria-selected={tab === k} key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>
              {l} {n !== null && <span className="badge b-cyan">{n}</span>}
            </button>
          ))}
        </div>
        {body}
      </div>
      <div className="row end" style={{ marginTop: 16 }}>
        <Link className="btn cyan" to={`/hire?job=${J.id}`}>
          Rank my candidate pool in Talent Match →
        </Link>
      </div>

      <Modal open={!!sendTo} onClose={() => setSendTo(null)}>
        {sendTo && (
          <>
            <h3>Send email to {profileName(sendTo, blind)}?</h3>
            <p className="cd">
              From {em.from_name} · Reply-to {em.reply_to} · To {sendTo.email}
            </p>
            {emailMode === "log" && <div className="amberbox small">{LOG_MODE_NOTE}: it won't reach {profileName(sendTo, blind)}.</div>}
            <div className="entry small" style={{ marginTop: 10, whiteSpace: "pre-wrap", lineHeight: 1.7 }}>
              <b>{fillTemplate(em.subject, vars(sendTo))}</b>
              {"\n\n"}
              {fillTemplate(em.body, vars(sendTo))}
            </div>
            <div className="cyanbox" style={{ marginTop: 12 }}>
              After sending, this person is in your candidate pool. Someone new is added for this job as <b>Contacted</b>; someone already in your pool keeps their
              status and job.
            </div>
            <div className="row end" style={{ marginTop: 14 }}>
              <button type="button" className="btn out" onClick={() => setSendTo(null)}>
                Cancel
              </button>
              <button type="button" className="btn cyan" disabled={busy || !em.from_name.trim() || !em.reply_to.trim()} onClick={() => void send()}>
                ➤ Send
              </button>
            </div>
          </>
        )}
      </Modal>
    </>
  );
}

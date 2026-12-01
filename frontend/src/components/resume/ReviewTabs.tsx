import { useMemo, useState, type CSSProperties, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { errorMessage } from "@/lib/api";
import { lines, localAts, readinessGrade, uniqueMerge } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { Analysis, ImproveKind, JdMatch, ResumeOut, ResumePatch, RoleMatch, TriagePrefill } from "@/lib/resumeTypes";
import { getTemplate, hasTemplate, recommendTemplates } from "@/lib/templates";

import { AiDiffDialog, useAiImprove } from "./AiDiffDialog";
import { JobsList } from "./JobsList";
import { ScanDialog } from "./ScanDialog";
import { TemplateTile } from "./TemplateGallery";
import { Ring, Tabs } from "./ui";

export const REVIEW_TABS = [
  { value: "ai", label: "AI suggestions" },
  { value: "picks", label: "ATS template picks" },
  { value: "roles", label: "Matched roles" },
  { value: "tailor", label: "Tailor to a job" },
  { value: "cover", label: "Cover letter" },
  { value: "jobs", label: "Suggested jobs" },
] as const;
export type ReviewTab = (typeof REVIEW_TABS)[number]["value"];
export const isReviewTab = (v: string | null): v is ReviewTab => REVIEW_TABS.some((t) => t.value === v);

/** On the audit report, the report's own job match and evidence-based cover letter replace "Tailor to a job" and
 * "Cover letter", so the page never shows two scores or two letters for the same job. */
export const reviewTabsFor = (inReport?: boolean) => (inReport ? REVIEW_TABS.filter((t) => t.value !== "tailor" && t.value !== "cover") : REVIEW_TABS);

/** Builder step indexes that suggestions link to. */
const STEP = { personal: 0, summary: 1, experience: 2, education: 3, skills: 4 } as const;

interface Suggestion {
  icon: string;
  title: string;
  desc: string;
  action: string;
  run: () => void;
  busyKey?: string;
}

export interface ReviewContext {
  /** On the audit report: the audit's job, so "Tailor to a job" starts with it. */
  jdText?: string;
  jdTitle?: string;
  inReport?: boolean;
}

const pctVar = (p: number) => (p >= 75 ? "var(--good)" : p >= 50 ? "var(--fair)" : "var(--poor)");

/**
 * reviewSection: ATS readiness on the left, six tabs on the right (AI suggestions, ATS template picks, Matched roles,
 * Tailor to a job, Cover letter, Suggested jobs). Used on Resume review and on the audit report.
 */
export function ReviewTabs({
  resume,
  analysis,
  tab,
  onTab,
  onSave,
  onOpenGallery,
  context = {},
  style,
}: {
  resume: ResumeOut;
  analysis: Analysis | null;
  tab: ReviewTab;
  onTab: (tab: ReviewTab) => void;
  onSave: (patch: ResumePatch) => Promise<unknown>;
  onOpenGallery?: () => void;
  context?: ReviewContext;
  style?: CSSProperties;
}) {
  const navigate = useNavigate();
  const d = resume.data;
  const report = analysis?.ats ?? localAts(d);
  const sc = report.score;
  const ai = useAiImprove();
  const [saving, setSaving] = useState(false);
  const savedNote = context.inReport ? "Saved to your resume. Scan again to add it to this report." : "Saved to your resume";

  const save = async (patch: ResumePatch, message = savedNote) => {
    setSaving(true);
    try {
      await onSave(patch);
      toast.success(message);
      return true;
    } catch (error) {
      toast.error(errorMessage(error));
      return false;
    } finally {
      setSaving(false);
    }
  };

  const edit = (step: number) => navigate(`/resumes/${resume.id}/edit?step=${step}`);

  const suggestions = (() => {
    const failing = new Set(report.checks.filter((c) => !c.ok).map((c) => c.id));
    const s = report.stats;
    const improve = (kind: ImproveKind) => () => void ai.run(kind, d);
    const typos = [...new Set(s.typos)];
    const out: Suggestion[] = [];
    if (failing.has("spelling"))
      out.push({
        icon: "🔤",
        title: `Fix ${typos.length} spelling issue${typos.length === 1 ? "" : "s"}`,
        desc: `Found: ${typos.map((t) => `"${t}"`).join(", ")}. Typos are a top reason recruiters reject resumes.`,
        action: "Fix with AI",
        run: improve("fix_all"),
        busyKey: "fix_all",
      });
    if (failing.has("verbs"))
      out.push({
        icon: "💪",
        title: `${s.bullets - s.strong} bullet${s.bullets - s.strong === 1 ? "" : "s"} start weakly`,
        desc: 'Phrases like "Worked on", "Responsible for", "Helped with". Lead with an action verb such as Led, Built, Automated.',
        action: "Rewrite with AI",
        run: improve("fix_all"),
        busyKey: "fix_all",
      });
    if (failing.has("quantified"))
      out.push({
        icon: "📈",
        title: `${s.bullets - s.quantified} bullet${s.bullets - s.quantified === 1 ? "" : "s"} lack measurable impact`,
        desc: "Add numbers — %, users, time saved. AI adds [placeholders] for you to fill.",
        action: "Add impact",
        run: improve("fix_all"),
        busyKey: "fix_all",
      });
    if (failing.has("summary"))
      out.push({ icon: "📝", title: "Summary length is not ideal", desc: `Currently ${s.summary_words} words. Recruiters skim — 35–110 works best.`, action: "Rewrite summary", run: improve("summary"), busyKey: "summary" });
    if (failing.has("skills"))
      out.push({ icon: "🧩", title: "Add more relevant skills", desc: `You list ${s.skills}. Aim for 8+ that match your target roles.`, action: "Suggest skills", run: improve("skills"), busyKey: "skills" });
    if (failing.has("bullets_count")) out.push({ icon: "📋", title: "Give every role 3+ bullet points", desc: "Short roles look thin to ATS ranking.", action: "Open experience", run: () => edit(STEP.experience) });
    if (failing.has("experience")) out.push({ icon: "💼", title: "Add your work experience", desc: "Freshers can list projects instead.", action: "Open experience", run: () => edit(STEP.experience) });
    if (failing.has("contact")) out.push({ icon: "📇", title: "Complete your contact details", desc: "Name, email, phone and location are expected by every ATS.", action: "Add details", run: () => edit(STEP.personal) });
    if (failing.has("linkedin")) out.push({ icon: "🔗", title: "Add your LinkedIn URL", desc: "Most recruiters check LinkedIn before calling.", action: "Add LinkedIn", run: () => edit(STEP.personal) });
    if (failing.has("education")) out.push({ icon: "🎓", title: "Add your education", desc: "Even experienced profiles should list their highest qualification.", action: "Add education", run: () => edit(STEP.education) });
    const tpl = hasTemplate(resume.template_id) ? getTemplate(resume.template_id) : null;
    if (tpl && tpl.ats < 80)
      out.push({
        icon: "🎨",
        title: `Your template "${tpl.name}" is design-forward (ATS ${tpl.ats})`,
        desc: "Great for emailing directly; for online job portals use an ATS pick.",
        action: "See ATS picks",
        run: () => onTab("picks"),
      });
    return out;
  })();
  const tabs = reviewTabsFor(context.inReport);
  const shownTab = tabs.some((t) => t.value === tab) ? tab : "ai";

  let body: ReactNode;
  if (shownTab === "ai") {
    body =
      sc === 100 || suggestions.length === 0 ? (
        <div style={{ textAlign: "center", padding: 20 }}>
          <div style={{ fontSize: 30 }}>🏆</div>
          <b style={{ color: "#fff" }}>Excellent — no critical issues found.</b>
          <p className="small muted">Run the audit again against another job, or pick a template below.</p>
        </div>
      ) : (
        suggestions.map((s) => (
          <div key={s.title} className="sugg">
            <span className="ic">{s.icon}</span>
            <div>
              <b style={{ color: "#fff" }}>{s.title}</b>
              <div className="small muted">{s.desc}</div>
            </div>
            <button type="button" className="btn sec sm" disabled={!!ai.busy} onClick={s.run}>
              {s.busyKey && ai.busy === s.busyKey ? "Working…" : s.action}
            </button>
          </div>
        ))
      );
  } else if (shownTab === "picks") {
    body = <PicksTab resume={resume} analysis={analysis} score={sc} onSave={save} onOpenGallery={onOpenGallery} />;
  } else if (shownTab === "roles") {
    body = <RolesTab resume={resume} analysis={analysis} />;
  } else if (shownTab === "tailor") {
    body = <TailorTab resume={resume} context={context} onSave={save} saving={saving} />;
  } else if (shownTab === "cover") {
    body = <CoverTab resume={resume} analysis={analysis} context={context} />;
  } else {
    body = <JobsList resume={resume} defaultRole={context.jdTitle || analysis?.roles[0]?.title || d.personal.headline} level={analysis?.level || d.level} />;
  }

  return (
    <section id="review" className="card pad" style={style}>
      <div className="row between">
        <div>
          <h2 className="ch">Resume review</h2>
          <p className="cd">
            ATS readiness of the resume itself (no job description needed), AI fixes, matched roles and a cover letter.
            {context.inReport ? " Accepted fixes save to your resume; scan again to add them to this report as a new version." : ""}
          </p>
        </div>
      </div>
      <div className="rvw" style={{ display: "grid", gridTemplateColumns: "260px minmax(0,1fr)", gap: 20, marginTop: 14 }}>
        <div>
          <Ring score={sc} />
          <div className="small" style={{ textAlign: "center", fontWeight: 600, color: sc >= 80 ? "var(--good)" : sc >= 60 ? "var(--fair)" : "var(--poor)" }}>
            {report.grade || readinessGrade(sc)}
          </div>
          <ul className="hc small" style={{ listStyle: "none", padding: 0, marginTop: 12 }}>
            {report.checks.map((c) => (
              <li key={c.id} style={{ gridTemplateColumns: "18px 1fr auto" }}>
                <span aria-label={c.ok ? "Passed" : "Needs a fix"}>{c.ok ? "✅" : "⚠️"}</span>
                <span className={c.ok ? "muted" : ""}>{c.label}</span>
                <span className="xs muted">{c.weight}</span>
              </li>
            ))}
          </ul>
        </div>
        <div style={{ minWidth: 0 }}>
          <Tabs label="Resume review" items={tabs} value={shownTab} onChange={onTab} />
          <div role="tabpanel">{body}</div>
        </div>
      </div>
      <AiDiffDialog
        diff={ai.diff}
        onClose={() => ai.setDiff(null)}
        busy={saving}
        note={context.inReport ? "Accepting saves the change to your resume. Scan again to add it to this report as a new version." : undefined}
        onAccept={async (next) => {
          if (await save({ data: next })) ai.setDiff(null);
        }}
      />
    </section>
  );
}

function PicksTab({
  resume,
  analysis,
  score,
  onSave,
  onOpenGallery,
}: {
  resume: ResumeOut;
  analysis: Analysis | null;
  score: number;
  onSave: (patch: ResumePatch, message?: string) => Promise<boolean>;
  onOpenGallery?: () => void;
}) {
  const recs = useMemo(() => recommendTemplates(resume.data, analysis), [resume.data, analysis]);
  const level = resume.data.level || analysis?.level || "";
  return (
    <>
      <p className="small muted" style={{ marginTop: 0 }}>
        Ranked from your ATS readiness ({score}){level ? `, career level (${level})` : ""} and domain ({resume.data.domain}).
        {score < 70 && " Because your score is below 70, ATS-safe single-column designs are ranked higher."}
      </p>
      <div className="tgrid">
        {recs.slice(0, 6).map((r) => (
          <TemplateTile
            key={r.id}
            rec={r}
            data={resume.data}
            applied={resume.template_id === r.id}
            showReasons
            onApply={() => void onSave({ template_id: r.id, accent: null }, `${r.template.name} applied`)}
          />
        ))}
      </div>
      {onOpenGallery && (
        <p className="small" style={{ margin: "12px 0 0" }}>
          <a role="button" tabIndex={0} onClick={onOpenGallery} onKeyDown={(e) => e.key === "Enter" && onOpenGallery()}>
            Browse all 28 templates →
          </a>
        </p>
      )}
    </>
  );
}

function RolesTab({ resume, analysis }: { resume: ResumeOut; analysis: Analysis | null }) {
  const navigate = useNavigate();
  const [busy, setBusy] = useState("");
  const roles = analysis?.roles ?? [];

  const tailor = async (role: RoleMatch) => {
    setBusy(role.title);
    try {
      const copy = await resumeApi.duplicate(resume.id);
      await resumeApi.update(copy.id, {
        title: `${resume.data.personal.name || resume.title} – ${role.title}`,
        data: { ...copy.data, personal: { ...copy.data.personal, headline: role.title } },
      });
      toast.success(`Created a copy for "${role.title}" with a role-specific headline`);
      navigate(`/resumes/${copy.id}/edit`);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy("");
    }
  };

  if (!roles.length) return <p className="small muted">Matched roles appear once your resume has a headline, skills and experience.</p>;
  return (
    <>
      <p className="small muted" style={{ marginTop: 0 }}>
        Based on your skills, experience text, headline and career level ({analysis?.level || "not set"}
        {analysis?.years ? `, ~${analysis.years} yrs` : ""}).
      </p>
      <div className="g2">
        {roles.map((r) => (
          <div key={r.title} className="entry">
            <div className="row between">
              <b style={{ color: "#fff" }}>{r.title}</b>
              <b className="num" style={{ color: pctVar(r.pct) }}>
                {r.pct}%
              </b>
            </div>
            <div className="row" style={{ gap: 6, margin: "6px 0" }}>
              <span className="badge">{r.domain}</span>
              <span className="badge">{r.level}</span>
            </div>
            <div className="bar">
              <span style={{ width: `${r.pct}%` }} />
            </div>
            <p className="xs" style={{ margin: "8px 0 2px" }}>
              <b>You have:</b> <span className="muted">{r.matched.join(", ") || "—"}</span>
            </p>
            <p className="xs" style={{ margin: "0 0 8px" }}>
              <b>Gaps:</b> <span className="muted">{r.missing.join(", ") || "None"}</span>
            </p>
            <div className="row">
              <button type="button" className="btn sec sm" disabled={!!busy} onClick={() => tailor(r)}>
                {busy === r.title ? "Creating…" : "Tailor a copy for this role"}
              </button>
              <button type="button" className="btn ghost sm" onClick={() => navigate("/triage", { state: { resumeId: resume.id, role: r.title } satisfies TriagePrefill })}>
                Triage jobs for this role
              </button>
            </div>
          </div>
        ))}
      </div>
    </>
  );
}

function TailorTab({
  resume,
  context,
  onSave,
  saving,
}: {
  resume: ResumeOut;
  context: ReviewContext;
  onSave: (patch: ResumePatch, message?: string) => Promise<boolean>;
  saving: boolean;
}) {
  const [jd, setJd] = useState(context.jdText ?? "");
  const [busy, setBusy] = useState(false);
  const [out, setOut] = useState<JdMatch | null>(null);
  const [scan, setScan] = useState<{ title: string; jd: string } | null>(null);

  const analyse = async () => {
    if (jd.trim().length < 40) return void toast.error("Paste at least a few sentences.");
    setBusy(true);
    try {
      setOut(await resumeApi.jdMatch(resume.data, jd));
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const scanJob = () => setScan({ title: context.jdTitle ?? "", jd });

  return (
    <>
      <p className="small muted" style={{ marginTop: 0 }}>
        {context.jdText
          ? "This audit's job description is already loaded. See which keywords it asks for, add the missing ones you really have, or paste a different job and scan this resume against it."
          : "Paste a job post to see which keywords it asks for, add the missing ones you really have, or scan this resume against it for a full report."}
      </p>
      <div className="fld">
        <label className="lbl" htmlFor="tjd">
          Paste a job description
        </label>
        <textarea className="ta" id="tjd" rows={7} placeholder="Paste the full job post here…" value={jd} onChange={(e) => setJd(e.target.value)} />
      </div>
      <div className="row" style={{ marginTop: 10 }}>
        <button type="button" className="btn" disabled={busy} onClick={analyse}>
          {busy ? "Analysing…" : "✨ Analyse keywords"}
        </button>
        <button type="button" className="btn sec" onClick={scanJob}>
          Scan against this job
        </button>
        <span className="small muted">Paste at least a few sentences.</span>
      </div>
      {out && (
        <div className="entry" style={{ marginTop: 14 }}>
          <div className="row" style={{ gap: 18, alignItems: "center" }}>
            <div>
              <div className="num" style={{ fontSize: 40, fontWeight: 800, color: out.pct >= 70 ? "var(--good)" : "var(--fair)" }}>
                {out.pct}%
              </div>
              <div className="xs muted">
                keyword match · {out.found.length}/{out.total} keywords found
              </div>
            </div>
            <div className="grow" style={{ minWidth: 240 }}>
              <div className="bar" style={{ marginBottom: 10 }}>
                <span style={{ width: `${out.pct}%` }} />
              </div>
              <b className="small">Found:</b>{" "}
              {out.found.map((k) => (
                <span key={k} className={`tag ${k.includes("≈") ? "par" : "ok"}`}>
                  {k}
                </span>
              ))}
              <div style={{ marginTop: 6 }}>
                <b className="small">Missing:</b>{" "}
                {out.missing.length ? (
                  out.missing.map((k) => (
                    <span key={k} className="tag bad">
                      {k}
                    </span>
                  ))
                ) : (
                  <span className="small muted">None</span>
                )}
              </div>
            </div>
          </div>
          {out.missing.length > 0 && (
            <div className="row" style={{ marginTop: 10 }}>
              <button
                type="button"
                className="btn sec sm"
                disabled={saving}
                onClick={async () => {
                  if (await onSave({ data: { ...resume.data, skills: uniqueMerge(lines(resume.data.skills), out.missing) } }, "Keywords added to your skills. Keep only those you've really used."))
                    setOut(null);
                }}
              >
                Add missing keywords (keep only those you've used)
              </button>
            </div>
          )}
        </div>
      )}
      {scan && (
        <ScanDialog
          open
          onClose={() => setScan(null)}
          title={resume.title}
          data={resume.data}
          templateId={resume.template_id}
          accent={resume.accent}
          font={resume.font}
          rescan={!!resume.last_audit}
          prefill={scan}
          prefillNote="The job you pasted is filled in. Add its title and run the scan."
          ensureId={async () => resume.id}
        />
      )}
    </>
  );
}

/** One cover letter for the whole app: once the resume has been scanned, the API gives its scan's evidence-based draft
 * (the same one the audit report gives); before that, a writing-help draft from the company and role. */
function CoverTab({ resume, analysis, context }: { resume: ResumeOut; analysis: Analysis | null; context: ReviewContext }) {
  const last = resume.last_audit;
  const [company, setCompany] = useState("");
  const [role, setRole] = useState(context.jdTitle || analysis?.roles[0]?.title || resume.data.personal.headline || "");
  const [busy, setBusy] = useState(false);
  const [text, setText] = useState("");

  const generate = async () => {
    setBusy(true);
    try {
      setText((await resumeApi.coverLetter(resume.data, company.trim(), role.trim(), resume.id)).text);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      {last ? (
        <p className="small muted" style={{ marginTop: 0 }}>
          Built from the evidence in your last scan, <b style={{ color: "#fff" }}>{last.title}</b> ({last.version_label}): every claim quotes a line of your
          resume. <Link to={`/audits/${last.id}`}>Open the report</Link> to see the evidence used, or scan against another job for a letter for that job.
        </p>
      ) : (
        <div className="g2">
          <div className="fld">
            <label className="lbl" htmlFor="clc">
              Company
            </label>
            <input className="inp" id="clc" placeholder="Acme Corp" value={company} onChange={(e) => setCompany(e.target.value)} />
          </div>
          <div className="fld">
            <label className="lbl" htmlFor="clr">
              Role
            </label>
            <input className="inp" id="clr" value={role} onChange={(e) => setRole(e.target.value)} />
          </div>
        </div>
      )}
      <button type="button" className="btn" style={{ marginTop: 12 }} disabled={busy} onClick={generate}>
        {busy ? "Writing…" : "✨ Generate cover letter"}
      </button>
      {text && (
        <>
          <textarea className="ta prose" rows={12} style={{ marginTop: 12 }} aria-label="Cover letter" value={text} onChange={(e) => setText(e.target.value)} />
          <button
            type="button"
            className="btn sec sm"
            style={{ marginTop: 8 }}
            onClick={() =>
              navigator.clipboard?.writeText(text).then(
                () => toast.success("Copied"),
                () => toast.error("Select the text and copy it"),
              )
            }
          >
            Copy
          </button>
        </>
      )}
    </>
  );
}

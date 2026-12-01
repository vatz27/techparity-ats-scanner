import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { useCanScan } from "@/components/resume/access";
import { AiDiffDialog, useAiImprove } from "@/components/resume/AiDiffDialog";
import { printResume } from "@/components/resume/print";
import { Thumb } from "@/components/resume/ResumeView";
import { ScanDialog } from "@/components/resume/ScanDialog";
import { TemplateCard, type TemplateChoice } from "@/components/resume/TemplateCard";
import { TemplateGallery } from "@/components/resume/TemplateGallery";
import { Chip, FitRing } from "@/components/resume/ui";
import { useResumeAnalysis } from "@/components/resume/useResumeAnalysis";
import { api, ApiError, errorMessage } from "@/lib/api";
import {
  blankCertification,
  blankData,
  blankEducation,
  blankExperience,
  blankProject,
  BUILDER_STEPS,
  defaultTitle,
  DOMAINS,
  LEVELS,
  lines,
  normalize,
  readinessGrade,
  sampleData,
  splitList,
  stepDone,
  textToResumeData,
  toPlainText,
  unlinkedAudits,
  wordCount,
} from "@/lib/resumeData";
import { RESUME_UPLOAD_ACCEPT, RESUME_UPLOAD_MAX_BYTES, resumeApi } from "@/lib/resumeApi";
import type { AuditPrefill, LastAudit, ResumeData, ResumePatch, ResumeSource, ResumeSummary } from "@/lib/resumeTypes";
import type { AuditSummary } from "@/lib/types";
import { getTemplate, recommendTemplates } from "@/lib/templates";
import { useAuth } from "@/store/auth";

type Src = "upload" | "paste" | "form" | "linkedin" | "saved";
const SRCS: [Src, string][] = [
  ["upload", "⬆ Upload file"],
  ["paste", "✎ Paste text"],
  ["form", "📝 Build with form"],
  ["linkedin", "🔗 LinkedIn"],
  ["saved", "🗂 Saved resume"],
];
const LAST = BUILDER_STEPS.length - 1;

/* ---------- field helpers in the preview's markup ---------- */

function F({ id, label, value, onChange, placeholder }: { id: string; label: string; value: string; onChange: (v: string) => void; placeholder?: string }) {
  return (
    <div className="fld">
      <label className="lbl" htmlFor={id}>
        {label}
      </label>
      <input className="inp" id={id} value={value} placeholder={placeholder} onChange={(e) => onChange(e.target.value)} />
    </div>
  );
}

/** A list edited as comma-separated text; keeps what's typed while the stored list stays clean. */
function ListInput({ id, value, onChange, placeholder, style }: { id?: string; value: string[]; onChange: (v: string[]) => void; placeholder?: string; style?: CSSProperties }) {
  const [text, setText] = useState(value.join(", "));
  // Only an outside change (AI, import) resets the text: adjusted while rendering, when the list changes.
  const [seen, setSeen] = useState(value);
  if (seen !== value) {
    setSeen(value);
    if (splitList(text).join("\n") !== value.join("\n")) setText(value.join(", "));
  }
  return (
    <input
      className="inp"
      id={id}
      style={style}
      value={text}
      placeholder={placeholder}
      onChange={(e) => {
        setText(e.target.value);
        onChange(splitList(e.target.value));
      }}
    />
  );
}

/** One item per line (bullets, responsibilities). */
function LinesArea({ id, value, onChange, rows = 4, label }: { id: string; value: string[]; onChange: (v: string[]) => void; rows?: number; label: string }) {
  const [text, setText] = useState(value.join("\n"));
  const [seen, setSeen] = useState(value);
  if (seen !== value) {
    setSeen(value);
    if (lines(text).join("\n") !== lines(value).join("\n")) setText(value.join("\n"));
  }
  return (
    <textarea
      className="ta prose"
      id={id}
      aria-label={label}
      rows={rows}
      value={text}
      onChange={(e) => {
        setText(e.target.value);
        onChange(lines(e.target.value));
      }}
    />
  );
}

/* ---------- page ---------- */

/** V.builder: /resumes/new and /resumes/:id/edit. */
export default function ResumeBuilder() {
  const { id: idParam } = useParams();
  const editing = idParam !== undefined;
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const location = useLocation();
  const fromNewAudit = (location.state as { from?: string } | null)?.from === "/audits/new";
  const canScan = useCanScan();
  const user = useAuth((s) => s.user);
  const profileBlank = useCallback(
    () => blankData({ name: user?.name ?? "", email: user?.email ?? "", headline: user?.target_role ?? "" }),
    [user?.name, user?.email, user?.target_role],
  );

  const [title, setTitle] = useState("");
  const [data, setData] = useState<ResumeData>(profileBlank);
  const [choice, setChoice] = useState<TemplateChoice>({ templateId: null, accent: null, font: null });
  const [open, setOpen] = useState(false);
  const [lastAudit, setLastAudit] = useState<LastAudit | null>(null);
  const [loaded, setLoaded] = useState(!editing);
  const [notFound, setNotFound] = useState(false);
  const [src, setSrc] = useState<Src>("form");
  const [source, setSource] = useState<ResumeSource>("form");
  const [replace, setReplace] = useState(false);
  const [saved, setSaved] = useState("");
  const [gallery, setGallery] = useState(false);
  const [scan, setScan] = useState<{ prefill: { title: string; jd: string } | null } | null>(null);
  const [busy, setBusy] = useState("");

  const stepParam = Number(params.get("step"));
  const step = Number.isInteger(stepParam) && stepParam >= 0 && stepParam <= LAST ? stepParam : 0;
  const setStep = (n: number) => setParams({ step: String(n) }, { replace: true });

  const dirty = useRef(false);
  const idRef = useRef<number | null>(null);
  const creating = useRef<Promise<number> | null>(null);
  const latest = useRef({ data, title, choice, source });
  latest.current = { data, title, choice, source };

  useEffect(() => {
    if (!editing) return;
    const rid = Number(idParam);
    if (!Number.isInteger(rid)) return void setNotFound(true);
    // Just created here (new mode moved to this URL): the page already holds it, and reloading would drop typing.
    if (idRef.current === rid) return;
    resumeApi
      .get(rid)
      .then((r) => {
        idRef.current = r.id;
        setTitle(r.title);
        setData(normalize(r.data));
        setChoice({ templateId: r.template_id, accent: r.accent, font: r.font });
        setOpen(r.open_to_employers);
        setLastAudit(r.last_audit);
        setLoaded(true);
      })
      .catch((error) => {
        if (error instanceof ApiError && (error.status === 404 || error.status === 403)) setNotFound(true);
        else toast.error(errorMessage(error));
      });
  }, [editing, idParam]);

  /** Creates the resume on its first save (new mode) and returns its id. */
  const ensureId = useCallback(async (): Promise<number> => {
    if (idRef.current) return idRef.current;
    if (!creating.current) {
      const cur = latest.current;
      creating.current = resumeApi
        .create({ title: cur.title || defaultTitle(cur.data, user?.name), source: cur.source, data: cur.data, template_id: cur.choice.templateId })
        .then(async (r) => {
          idRef.current = r.id;
          setTitle(r.title);
          if (cur.choice.accent || cur.choice.font) await resumeApi.update(r.id, { accent: cur.choice.accent, font: cur.choice.font });
          // From now on the URL is the saved resume's, so a refresh reopens it instead of starting another.
          navigate({ pathname: `/resumes/${r.id}/edit`, search: window.location.search }, { replace: true });
          return r.id;
        })
        .finally(() => {
          creating.current = null;
        });
    }
    return creating.current;
  }, [user?.name, navigate]);

  const patch = useCallback(
    async (p: ResumePatch) => {
      setSaved("Saving…");
      try {
        const r = await resumeApi.update(await ensureId(), p);
        setLastAudit(r.last_audit);
        setSaved("All changes saved");
        return r;
      } catch (error) {
        setSaved("Not saved");
        throw error;
      }
    },
    [ensureId],
  );

  // Autosave 600 ms after the last edit.
  useEffect(() => {
    if (!loaded || !dirty.current) return;
    const timer = window.setTimeout(() => {
      patch({ data: latest.current.data }).catch((error) => toast.error(`Couldn't save: ${errorMessage(error)}`, { id: "autosave" }));
    }, 600);
    return () => window.clearTimeout(timer);
  }, [data, loaded, patch]);

  const update = (fn: (d: ResumeData) => ResumeData) => {
    dirty.current = true;
    setData(fn);
  };
  const setP = (k: keyof ResumeData["personal"]) => (v: string) => update((d) => ({ ...d, personal: { ...d.personal, [k]: v } }));

  const { analysis } = useResumeAnalysis(loaded ? data : null);
  const recs = useMemo(() => recommendTemplates(data, analysis), [data, analysis]);
  const sc = analysis?.ats.score ?? 0;
  const t = getTemplate(choice.templateId);
  const ai = useAiImprove();

  const changeTemplate = (p: Pick<ResumePatch, "template_id" | "accent" | "font">) => {
    setChoice((c) => ({
      templateId: p.template_id !== undefined ? p.template_id : c.templateId,
      accent: p.accent !== undefined ? p.accent : c.accent,
      font: p.font !== undefined ? p.font : c.font,
    }));
    patch(p).catch((error) => toast.error(errorMessage(error)));
  };

  const fill = (next: Partial<ResumeData>, message: string, from: ResumeSource) => {
    const n = normalize(next);
    n.personal = { ...n.personal, name: n.personal.name || data.personal.name, email: n.personal.email || data.personal.email };
    setSource(from);
    dirty.current = true;
    setData(n);
    setReplace(false);
    setStep(0);
    toast.success(message);
  };

  const run = async (key: string, fn: () => Promise<void>) => {
    setBusy(key);
    try {
      await fn();
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy("");
    }
  };

  const openScan = async () => {
    let prefill: { title: string; jd: string } | null = null;
    if (lastAudit) {
      const audit = await api.getAudit(lastAudit.id).catch(() => null);
      const v = audit?.versions[audit.versions.length - 1];
      if (audit && v) prefill = { title: audit.title, jd: v.jd_text };
    }
    setScan({ prefill });
  };

  const pdf = () => printResume({ data, templateId: choice.templateId, accent: choice.accent, font: choice.font, title: `${data.personal.name || "Resume"} - Resume` });

  if (notFound)
    return (
      <div className="card pad" style={{ textAlign: "center" }}>
        <p className="muted">This resume doesn't exist or belongs to another account.</p>
        <Link className="btn" to="/dashboard">
          ← Application Hub
        </Link>
      </div>
    );
  if (!loaded) return <p className="muted">Loading…</p>;

  const d = data;
  const p = d.personal;
  const aiBtn = (kind: "summary" | "fix_all" | "skills", label: string, index?: number) => {
    const key = `${kind === "fix_all" && index !== undefined ? "bullets" : kind}${index ?? ""}`;
    return (
      <button
        type="button"
        className="btn sec sm"
        disabled={!!ai.busy}
        onClick={() => (index !== undefined ? ai.run("bullets", d, index) : ai.run(kind, d))}
      >
        {ai.busy === key ? "Working…" : label}
      </button>
    );
  };

  const bodies: ReactNode[] = [
    <>
      <h2 className="ch">Personal information</h2>
      <p className="cd">How recruiters will contact you. Include a country code in your phone number.</p>
      <div className="g2" style={{ marginTop: 14 }}>
        <F id="b1" label="Full name" value={p.name} onChange={setP("name")} />
        <F id="b2" label="Headline / target title" value={p.headline} onChange={setP("headline")} />
        <F id="b3" label="Email" value={p.email} onChange={setP("email")} />
        <F id="b4" label="Phone" value={p.phone} onChange={setP("phone")} placeholder="+91 98765 43210" />
        <F id="b5" label="Location" value={p.location} onChange={setP("location")} />
        <F id="b6" label="LinkedIn" value={p.linkedin} onChange={setP("linkedin")} />
        <div className="fld">
          <label className="lbl" htmlFor="b7">
            Domain / department
          </label>
          <select className="sel" id="b7" value={d.domain} onChange={(e) => update((x) => ({ ...x, domain: e.target.value }))}>
            {DOMAINS.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </div>
        <div className="fld">
          <label className="lbl" htmlFor="b8">
            Career level
          </label>
          <select className="sel" id="b8" value={d.level} onChange={(e) => update((x) => ({ ...x, level: e.target.value }))}>
            <option value="">Detect automatically</option>
            {LEVELS.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </div>
      </div>
    </>,
    <>
      <div className="row between">
        <h2 className="ch">Professional summary</h2>
        {aiBtn("summary", "✨ Write / fix with AI")}
      </div>
      <p className="cd">2–4 sentences: who you are, years of experience, top skills, and one standout result.</p>
      <textarea
        className="ta prose"
        style={{ marginTop: 12 }}
        rows={6}
        aria-label="Professional summary"
        value={d.summary}
        onChange={(e) => update((x) => ({ ...x, summary: e.target.value }))}
      />
      <div className="xs muted">{wordCount(d.summary)} words · ideal 35–110</div>
    </>,
    <>
      <div className="row between">
        <h2 className="ch">Work experience</h2>
        {aiBtn("fix_all", "✨ Improve all bullets")}
      </div>
      <p className="cd">Most recent first. One achievement per line — start with an action verb and include a number.</p>
      <div className="stack" style={{ marginTop: 12 }}>
        {d.experience.map((e, i) => {
          const set = (x: Partial<typeof e>) => update((y) => ({ ...y, experience: y.experience.map((z, j) => (j === i ? { ...z, ...x } : z)) }));
          return (
            <div key={i} className="entry">
              <div className="row between">
                <b style={{ color: "#fff" }}>{[e.role, e.company].filter(Boolean).join(" · ") || `Role ${i + 1}`}</b>
                <div className="row" style={{ gap: 4 }}>
                  {aiBtn("fix_all", "✨ Improve", i)}
                  <button type="button" className="btn ghost sm" onClick={() => update((y) => ({ ...y, experience: y.experience.filter((_, j) => j !== i) }))}>
                    Remove
                  </button>
                </div>
              </div>
              <div className="g2" style={{ marginTop: 10 }}>
                <F id={`e${i}a`} label="Job title" value={e.role} onChange={(v) => set({ role: v })} />
                <F id={`e${i}b`} label="Company" value={e.company} onChange={(v) => set({ company: v })} />
                <F id={`e${i}c`} label="Start" value={e.start} onChange={(v) => set({ start: v })} placeholder="2020" />
                <F id={`e${i}d`} label="End" value={e.current ? "Present" : e.end} onChange={(v) => set({ end: v, current: /^present$/i.test(v.trim()) })} placeholder="Present" />
              </div>
              <label className="lbl" htmlFor={`e${i}e`} style={{ marginTop: 10 }}>
                Achievements (one per line)
              </label>
              <LinesArea id={`e${i}e`} label="Achievements" value={e.bullets} onChange={(v) => set({ bullets: v })} />
            </div>
          );
        })}
        <button type="button" className="btn out" style={{ alignSelf: "flex-start" }} onClick={() => update((y) => ({ ...y, experience: [...y.experience, blankExperience()] }))}>
          ＋ Add experience
        </button>
      </div>
    </>,
    <>
      <h2 className="ch">Education</h2>
      <div className="stack" style={{ marginTop: 12 }}>
        {d.education.map((e, i) => {
          const set = (x: Partial<typeof e>) => update((y) => ({ ...y, education: y.education.map((z, j) => (j === i ? { ...z, ...x } : z)) }));
          return (
            <div key={i} className="entry">
              <div className="g2">
                <F id={`ed${i}1`} label="Degree / course" value={e.degree} onChange={(v) => set({ degree: v })} />
                <F id={`ed${i}2`} label="School / university" value={e.school} onChange={(v) => set({ school: v })} />
                <F id={`ed${i}3`} label="Start year" value={e.start} onChange={(v) => set({ start: v })} />
                <F id={`ed${i}4`} label="End year" value={e.end} onChange={(v) => set({ end: v })} />
              </div>
              {d.education.length > 1 && (
                <button type="button" className="btn ghost sm" style={{ marginTop: 8 }} onClick={() => update((y) => ({ ...y, education: y.education.filter((_, j) => j !== i) }))}>
                  Remove
                </button>
              )}
            </div>
          );
        })}
        <button type="button" className="btn out" style={{ alignSelf: "flex-start" }} onClick={() => update((y) => ({ ...y, education: [...y.education, blankEducation()] }))}>
          ＋ Add education
        </button>
      </div>
    </>,
    <>
      <div className="row between">
        <h2 className="ch">Skills</h2>
        {aiBtn("skills", "✨ Suggest skills")}
      </div>
      <p className="cd">Comma-separated. Aim for 8–15 skills that match your target role.</p>
      <ListInput value={d.skills} onChange={(v) => update((x) => ({ ...x, skills: v }))} style={{ marginTop: 10 }} placeholder="Python, Kubernetes, Terraform" />
    </>,
    <>
      <h2 className="ch">Projects</h2>
      <p className="cd">Only the name is required. Dates, your role, responsibilities and skills used are optional.</p>
      <div className="stack" style={{ marginTop: 12 }}>
        {d.projects.map((x, i) => {
          const set = (v: Partial<typeof x>) => update((y) => ({ ...y, projects: y.projects.map((z, j) => (j === i ? { ...z, ...v } : z)) }));
          return (
            <div key={i} className="entry">
              <div className="g2">
                <F id={`p${i}a`} label="Project name" value={x.name} onChange={(v) => set({ name: v })} />
                <F id={`p${i}b`} label="Your role" value={x.role} onChange={(v) => set({ role: v })} />
                <F id={`p${i}c`} label="Start" value={x.start} onChange={(v) => set({ start: v })} />
                <F id={`p${i}d`} label="End" value={x.end} onChange={(v) => set({ end: v })} />
              </div>
              <label className="lbl" htmlFor={`p${i}e`} style={{ marginTop: 10 }}>
                Responsibilities (one per line)
              </label>
              <LinesArea id={`p${i}e`} label="Responsibilities" rows={3} value={x.responsibilities} onChange={(v) => set({ responsibilities: v })} />
              <label className="lbl" htmlFor={`p${i}f`} style={{ marginTop: 10 }}>
                Skills used
              </label>
              <ListInput id={`p${i}f`} value={x.skills} onChange={(v) => set({ skills: v })} />
              <button type="button" className="btn ghost sm" style={{ marginTop: 8 }} onClick={() => update((y) => ({ ...y, projects: y.projects.filter((_, j) => j !== i) }))}>
                Remove
              </button>
            </div>
          );
        })}
        <button type="button" className="btn out" style={{ alignSelf: "flex-start" }} onClick={() => update((y) => ({ ...y, projects: [...y.projects, blankProject()] }))}>
          ＋ Add project
        </button>
      </div>
    </>,
    <>
      <h2 className="ch">Certifications, languages & achievements</h2>
      {(d.certifications.length ? d.certifications : [blankCertification()]).map((c, i) => {
        const set = (v: Partial<typeof c>) =>
          update((y) => {
            const list = y.certifications.length ? y.certifications : [blankCertification()];
            return { ...y, certifications: list.map((z, j) => (j === i ? { ...z, ...v } : z)) };
          });
        return (
          <div key={i} className="g3" style={{ marginTop: 12 }}>
            <F id={`c${i}1`} label="Certification" value={c.name} onChange={(v) => set({ name: v })} />
            <F id={`c${i}2`} label="Issuer" value={c.issuer} onChange={(v) => set({ issuer: v })} />
            <F id={`c${i}3`} label="Year" value={c.year} onChange={(v) => set({ year: v })} />
          </div>
        );
      })}
      <button type="button" className="btn out sm" style={{ marginTop: 10 }} onClick={() => update((y) => ({ ...y, certifications: [...y.certifications, blankCertification()] }))}>
        ＋ Add certification
      </button>
      <div className="fld" style={{ marginTop: 12 }}>
        <label className="lbl" htmlFor="c4">
          Languages (comma-separated)
        </label>
        <ListInput id="c4" value={d.languages} onChange={(v) => update((x) => ({ ...x, languages: v }))} />
      </div>
    </>,
    <>
      <h2 className="ch">✅ Review & done</h2>
      <p className="cd">Check your resume once, then scan it against a job.</p>
      <div className="g2" style={{ marginTop: 14, alignItems: "start" }}>
        <div className="entry">
          <div className="row" style={{ gap: 14, flexWrap: "nowrap" }}>
            <FitRing score={sc} size={76} color={sc >= 80 ? "#34d399" : "#fbbf24"} caption="ATS readiness" />
            <div>
              <b style={{ color: "#fff" }}>{analysis?.ats.grade || readinessGrade(sc)}</b>
              <div className="small muted">
                {d.experience.length} roles · {d.skills.length} skills · template {t.name}
              </div>
            </div>
          </div>
          <ul className="hc small" style={{ listStyle: "none", padding: 0, margin: "12px 0 0" }}>
            {(analysis?.ats.checks ?? []).map((c) => (
              <li key={c.id}>
                <span>{c.ok ? "✅" : "⚠️"}</span>
                <span className={c.ok ? "muted" : ""}>{c.label}</span>
              </li>
            ))}
          </ul>
          <button type="button" className="btn sec sm" style={{ marginTop: 8 }} disabled={!!ai.busy} onClick={() => ai.run("fix_all", d)}>
            {ai.busy === "fix_all" ? "Working…" : "✨ Fix the flagged items with AI"}
          </button>
          <label className="sw" style={{ marginTop: 14, alignItems: "flex-start" }}>
            <input
              type="checkbox"
              checked={open}
              onChange={(e) => {
                const on = e.target.checked;
                setOpen(on);
                patch({ open_to_employers: on })
                  .then(() =>
                    toast.success(
                      on
                        ? "Employers on TechParity can now find this resume"
                        : "This resume is hidden from employers. Employers who already contacted you keep a copy for 180 days.",
                    ),
                  )
                  .catch((error) => {
                    setOpen(!on);
                    toast.error(errorMessage(error));
                  });
              }}
            />
            Let employers on TechParity find this resume. Employers who already contacted you keep a copy for 180 days.
          </label>
        </div>
        <div className="entry" style={{ borderColor: "#4f46e5", background: "rgba(30,27,75,.45)" }}>
          <b style={{ color: "#fff", fontSize: 16 }}>⚡ Done? Scan it against a job</b>
          <p className="small muted">
            Your resume is selected automatically. Enter the target job title and the job description, run the ATS scan, then open the full report.
          </p>
          <button type="button" className="btn lg" style={{ width: "100%" }} onClick={openScan}>
            {editing ? "Done · Scan again" : "Done · Scan my resume"}
          </button>
          <p className="xs muted" style={{ margin: "10px 0 0" }}>
            Prefer the full form?{" "}
            <a
              role="button"
              tabIndex={0}
              onClick={() =>
                void run("audit", async () => {
                  const rid = await ensureId();
                  await resumeApi.update(rid, { data: latest.current.data });
                  const state: AuditPrefill = { resumeText: toPlainText(latest.current.data), resumeId: rid };
                  toast.success("Resume saved. It's filled into New Audit");
                  navigate("/audits/new", { state });
                })
              }
            >
              Open it in New Audit
            </a>
          </p>
        </div>
      </div>
    </>,
  ];

  const head = editing ? (
    <PageHeader
      title={`Edit resume: ${title}`}
      description={
        lastAudit ? (
          <>
            Last scanned for <b style={{ color: "#fff" }}>{lastAudit.title}</b> · {lastAudit.overall}% overall · {lastAudit.version_label}. Change anything, then Review &
            done and scan again.
          </>
        ) : (
          "Not scanned yet. Change anything, then Review & done and scan it against a job."
        )
      }
      actions={
        <>
          <Link className="btn out" to="/dashboard">
            ← Application Hub
          </Link>
          {lastAudit && (
            <Link className="btn sec" to={`/audits/${lastAudit.id}`}>
              Open last report
            </Link>
          )}
          <button type="button" className="btn" onClick={openScan}>
            ✓ Done · Scan again
          </button>
        </>
      }
    />
  ) : (
    <PageHeader
      title="Resume builder"
      description="Build a resume step by step. It's saved to your account and can be used in any audit."
      actions={
        <>
          <Link className="btn out" to={fromNewAudit ? "/audits/new" : "/dashboard"}>
            {fromNewAudit ? "← Back to New Audit" : "← Application Hub"}
          </Link>
          <button type="button" className="btn" onClick={openScan}>
            ✓ Done · Scan my resume
          </button>
        </>
      }
    />
  );

  return (
    <>
      {head}
      {editing && !replace ? (
        <div className="note row between" style={{ marginBottom: 18 }}>
          <span>✎ You're editing a saved resume. Changes save automatically; the last report stays as it was until you scan again.</span>
          <button type="button" className="btn sec sm" onClick={() => setReplace(true)}>
            Replace content from a file or LinkedIn
          </button>
        </div>
      ) : (
        <StartCard
          src={src}
          onSrc={setSrc}
          busy={busy}
          editing={editing}
          onUpload={(file) =>
            run("upload", async () => {
              if (file.size > RESUME_UPLOAD_MAX_BYTES) throw new Error("That file is over 5 MB");
              const out = await resumeApi.importUpload(file);
              const n = normalize(out.data);
              fill(n, `Read ${file.name}: found ${n.experience.length} roles and ${n.skills.length} skills. Check each step below.`, "upload");
            })
          }
          onPaste={(text) =>
            run("paste", async () => {
              const out = await resumeApi.importText(text);
              fill(out.data, "Sections detected and filled into the form. Check each step below.", "paste");
            })
          }
          onSample={() => fill(sampleData(), "Sample content loaded", "sample")}
          onBlank={() => fill({ ...profileBlank(), experience: [blankExperience()] }, "Blank form ready, with your name and email from your profile", "form")}
          onLinkedin={(url) =>
            run("linkedin", async () => {
              const out = await resumeApi.importLinkedin(url);
              fill(
                { ...d, ...out.data, personal: { ...d.personal, ...(out.data.personal ?? {}) } },
                out.note || "Imported name and headline from your public LinkedIn page. Add the rest below.",
                "linkedin",
              );
            })
          }
          onSaved={(kind, n) =>
            run("saved", async () => {
              if (kind === "r") {
                if (!editing) {
                  navigate(`/resumes/${n}/edit`);
                  toast.success("Saved resume opened in the builder");
                  return;
                }
                fill((await resumeApi.get(n)).data, "Saved resume opened in the builder", "copy");
              } else {
                const audit = await api.getAudit(n);
                const v = audit.versions[audit.versions.length - 1];
                if (!v) throw new Error("That audit has no resume text");
                // Reading text with AI needs a live trial; without one the text is read here instead.
                const parsed = canScan ? (await resumeApi.importText(v.resume_text)).data : textToResumeData(v.resume_text);
                fill(parsed, "Saved resume opened in the builder", "paste");
              }
            })
          }
        />
      )}
      <TemplateCard data={d} choice={choice} recs={recs} onChange={changeTemplate} onBrowse={() => setGallery(true)} onPdf={pdf} />
      <div className="ed" id="bform">
        <div className="card stepnav">
          {BUILDER_STEPS.map((s, i) => (
            <button key={s} type="button" className={i === step ? "on" : ""} aria-current={i === step ? "step" : undefined} onClick={() => setStep(i)}>
              <span className={`d${stepDone(d, i) ? " ok" : ""}`} />
              {s}
            </button>
          ))}
        </div>
        <div className="card pad" style={{ minWidth: 0 }}>
          {bodies[step]}
          <div className="row between" style={{ marginTop: 20, borderTop: "1px solid var(--pv-border)", paddingTop: 14 }}>
            <button type="button" className="btn out" disabled={step === 0} onClick={() => setStep(Math.max(0, step - 1))}>
              ← Back
            </button>
            <span className="xs muted" role="status">
              {saved}
            </span>
            {step < LAST && (
              <button type="button" className="btn" onClick={() => setStep(step + 1)}>
                Next: {BUILDER_STEPS[step + 1]} →
              </button>
            )}
          </div>
        </div>
        <div className="lp">
          <div className="row between small" style={{ marginBottom: 6 }}>
            <span className="muted">Live preview · {t.name}</span>
            <a role="button" tabIndex={0} onClick={() => setGallery(true)}>
              Change
            </a>
          </div>
          <Thumb data={d} templateId={t.id} accent={choice.accent} font={choice.font} label={`Live preview in ${t.name}`} />
        </div>
      </div>

      <TemplateGallery
        open={gallery}
        onClose={() => setGallery(false)}
        data={d}
        current={choice.templateId}
        recs={recs}
        readiness={sc}
        onPick={(tid) => {
          changeTemplate({ template_id: tid, accent: null });
          setGallery(false);
          toast.success(`${getTemplate(tid).name} applied`);
        }}
      />
      <AiDiffDialog
        diff={ai.diff}
        onClose={() => ai.setDiff(null)}
        onAccept={(next) => {
          dirty.current = true;
          setData(next);
          ai.setDiff(null);
          toast.success("Applied. Your resume saves automatically.");
        }}
      />
      {scan && (
        <ScanDialog
          open
          onClose={() => setScan(null)}
          title={title || defaultTitle(d, user?.name)}
          data={d}
          templateId={choice.templateId}
          accent={choice.accent}
          font={choice.font}
          rescan={!!lastAudit}
          prefill={scan.prefill}
          ensureId={async () => {
            const rid = await ensureId();
            await resumeApi.update(rid, { data: latest.current.data });
            return rid;
          }}
          onScanned={() =>
            // Each job has its own audit, so the scanned one may not be the previous last scan: ask the API.
            void resumeApi.get(idRef.current ?? 0).then(
              (r) => setLastAudit(r.last_audit),
              () => undefined,
            )
          }
        />
      )}
    </>
  );
}

/** "1. Your resume": the five sources. */
function StartCard({
  src,
  onSrc,
  busy,
  editing,
  onUpload,
  onPaste,
  onSample,
  onBlank,
  onLinkedin,
  onSaved,
}: {
  src: Src;
  onSrc: (s: Src) => void;
  busy: string;
  editing: boolean;
  onUpload: (f: File) => void;
  onPaste: (text: string) => void;
  onSample: () => void;
  onBlank: () => void;
  onLinkedin: (url: string) => void;
  onSaved: (kind: "r" | "a", id: number) => void;
}) {
  const [paste, setPaste] = useState("");
  const [url, setUrl] = useState("");
  const [resumes, setResumes] = useState<ResumeSummary[] | null>(null);
  const [audits, setAudits] = useState<AuditSummary[]>([]);
  const [pick, setPick] = useState("");

  useEffect(() => {
    if (src !== "saved" || resumes) return;
    resumeApi.list().then(setResumes, () => setResumes([]));
    api.listAudits().then((all) => setAudits(unlinkedAudits(all)), () => setAudits([]));
  }, [src, resumes]);

  let body: ReactNode = null;
  if (src === "upload")
    body = (
      <>
        <label
          className="drop"
          htmlFor="bf"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            const f = e.dataTransfer.files[0];
            if (f) onUpload(f);
          }}
        >
          <div style={{ fontSize: 26 }}>📄</div>
          <b>{busy === "upload" ? "Reading your resume…" : "Drop resume here, or click to browse"}</b>
          <div className="small muted">
            PDF, DOCX, TXT or MD, up to 5 MB. LinkedIn "Save to PDF" files work too. Every section is detected and filled into the form below.
          </div>
        </label>
        <input
          type="file"
          id="bf"
          hidden
          accept={RESUME_UPLOAD_ACCEPT}
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) onUpload(f);
            e.target.value = "";
          }}
        />
      </>
    );
  else if (src === "paste")
    body = (
      <>
        <label className="lbl" htmlFor="bp">
          Resume text
        </label>
        <textarea className="ta" id="bp" rows={6} placeholder="Paste the full resume text here…" value={paste} onChange={(e) => setPaste(e.target.value)} />
        <div className="row end" style={{ marginTop: 10 }}>
          <button
            type="button"
            className="btn"
            disabled={busy === "paste"}
            onClick={() => (paste.trim().length < 30 ? toast.error("Paste at least 30 characters of the resume") : onPaste(paste))}
          >
            {busy === "paste" ? "Reading…" : "Fill the form from this text"}
          </button>
        </div>
      </>
    );
  else if (src === "form")
    body = (
      <>
        <p className="small muted" style={{ margin: 0 }}>
          Fill in each step below. Start blank, or begin from sample content to see how a finished resume looks.
        </p>
        <div className="row" style={{ marginTop: 10 }}>
          <button type="button" className="btn sec" onClick={onSample}>
            Use sample content
          </button>
          <button type="button" className="btn" onClick={onBlank}>
            Start blank form
          </button>
        </div>
      </>
    );
  else if (src === "linkedin")
    body = (
      <>
        <label className="lbl" htmlFor="bl">
          LinkedIn profile URL
        </label>
        <div className="row" style={{ flexWrap: "nowrap" }}>
          <input className="inp" id="bl" placeholder="https://www.linkedin.com/in/your-name" value={url} onChange={(e) => setUrl(e.target.value)} />
          <button
            type="button"
            className="btn"
            disabled={busy === "linkedin"}
            onClick={() => (/linkedin\.com\/in\//i.test(url) ? onLinkedin(url.trim()) : toast.error("Enter a profile URL like https://www.linkedin.com/in/your-name"))}
          >
            {busy === "linkedin" ? "Importing…" : "Import"}
          </button>
        </div>
        <p className="small muted" style={{ margin: "8px 0 0" }}>
          LinkedIn shares only basic public details with other sites. For your full experience, open your LinkedIn profile → <b>More → Save to PDF</b> and use{" "}
          <b>Upload file</b>.
        </p>
      </>
    );
  else
    body = (
      <div className="g2">
        <div className="fld">
          <label className="lbl" htmlFor="bs">
            Saved resume
          </label>
          <select className="sel" id="bs" value={pick} onChange={(e) => setPick(e.target.value)} disabled={!resumes}>
            <option value="">{resumes ? "Choose a resume…" : "Loading…"}</option>
            {!!resumes?.length && (
              <optgroup label="Built here">
                {resumes.map((r) => (
                  <option key={r.id} value={`r:${r.id}`}>
                    {r.title}
                  </option>
                ))}
              </optgroup>
            )}
            {audits.length > 0 && (
              <optgroup label="From audits">
                {audits.map((a) => (
                  <option key={a.id} value={`a:${a.id}`}>
                    {a.title} · {a.latest.label}
                  </option>
                ))}
              </optgroup>
            )}
          </select>
        </div>
        <div className="fld">
          <label className="lbl">&nbsp;</label>
          <button
            type="button"
            className="btn sec"
            disabled={!pick || busy === "saved"}
            onClick={() => {
              const [kind, raw] = pick.split(":");
              if (kind === "r" || kind === "a") onSaved(kind, Number(raw));
            }}
          >
            {busy === "saved" ? "Opening…" : "Open in the builder"}
          </button>
        </div>
      </div>
    );

  return (
    <div className="card pad" style={{ marginBottom: 18 }}>
      <h2 className="ch">1. Your resume</h2>
      <p className="cd">{editing ? "Replace this resume's content. Your template and scans stay." : "Upload a file or paste the text. You can edit it after upload."}</p>
      <div className="srcs" role="group" aria-label="Resume source">
        {SRCS.map(([k, l]) => (
          <Chip key={k} on={src === k} onClick={() => onSrc(k)}>
            {l}
          </Chip>
        ))}
      </div>
      {body}
    </div>
  );
}

import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { RichTextEditor } from "@/components/RichTextEditor";
import { api, errorMessage } from "@/lib/api";
import { COUNTRIES, SAMPLE_JOB, enhancedMessage, htmlToText, jobLocation, savedJobMessage, textToHtml, wordCount } from "@/lib/hiring";
import { hiringApi } from "@/lib/hiringApi";
import { JOB_STATUSES, type HiringJob, type HiringJobInput, type JobStatus } from "@/lib/hiringTypes";

interface Draft {
  role: string;
  client: string;
  country: string;
  city: string;
  status: JobStatus;
  expiry: string;
  years: string;
  skills: string;
  html: string;
  enhanced: boolean;
  posted: boolean;
  showCompany: boolean;
}

/** Preview blankDraft(). */
const blankDraft = (): Draft => ({
  role: "",
  client: "",
  country: "India",
  city: "",
  status: "Draft",
  expiry: "",
  years: "",
  skills: "",
  html: "",
  enhanced: false,
  posted: true,
  showCompany: true,
});

/** Preview jobToDraft(). */
const jobToDraft = (j: HiringJob): Draft => ({
  role: j.role,
  client: j.client ?? "",
  country: j.country,
  city: j.city ?? "",
  status: j.status,
  expiry: j.expiry_date ?? "",
  years: j.years === null ? "" : String(j.years),
  skills: j.skills ?? "",
  html: j.jd_html || textToHtml(j.jd_text),
  enhanced: j.enhanced,
  posted: j.posted,
  showCompany: j.show_company,
});

const stepCircle = { background: "var(--cy)", borderColor: "var(--cy)" };

/** Port of the preview's V.newjob (new and edit), saving through /api/hiring/jobs. */
export default function JobOpening() {
  const { id } = useParams();
  const editId = id ? Number(id) : null;
  const navigate = useNavigate();
  const [d, setD] = useState<Draft>(blankDraft);
  const [jdMode, setJdMode] = useState<"write" | "upload">("write");
  const [busy, setBusy] = useState<"" | "enhance" | "upload" | "save">("");
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setJdMode("write");
    if (editId === null) {
      setD(blankDraft());
      return;
    }
    hiringApi.get(editId).then(
      (j) => setD(jobToDraft(j)),
      (e) => {
        toast.error(errorMessage(e));
        navigate("/hiring", { replace: true });
      },
    );
  }, [editId, navigate]);

  const set = (patch: Partial<Draft>) => setD((x) => ({ ...x, ...patch }));
  const text = htmlToText(d.html);
  const words = wordCount(text);

  const onFile = async (file: File | undefined) => {
    if (!file) return;
    setBusy("upload");
    try {
      const out = await api.fileText(file);
      set({ html: textToHtml(out.text), enhanced: false });
      setJdMode("write");
      toast(`Read ${out.filename} — check the text, then click Review`);
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy("");
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const enhance = async () => {
    if (text.length < 30) return void toast("Write or paste the job description first (at least a few lines)");
    setBusy("enhance");
    try {
      const out = await hiringApi.enhance({
        role: d.role.trim(),
        location: jobLocation(d.country, d.city),
        jd_html: d.html,
        skills: d.skills.trim() || undefined,
        years: d.years ? Number(d.years) : null,
      });
      set({ html: out.jd_html, enhanced: true });
      toast(enhancedMessage(out.mode));
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy("");
    }
  };

  const go = async () => {
    if (!d.role.trim()) return void toast("Enter the target role");
    if (text.length < 30) return void toast("Write or upload a job description (at least a few lines)");
    const data: HiringJobInput = {
      role: d.role.trim(),
      client: d.client.trim() || null,
      country: d.country,
      city: d.city.trim() || null,
      status: d.status,
      expiry_date: d.expiry || null,
      years: d.years.trim() === "" ? null : Number(d.years),
      skills: d.skills.trim() || null,
      jd_html: d.html,
      enhanced: d.enhanced,
      posted: d.posted,
      show_company: d.showCompany,
    };
    setBusy("save");
    try {
      const job = editId === null ? await hiringApi.create(data) : await hiringApi.update(editId, data);
      toast(savedJobMessage(job));
      navigate(`/hiring/jobs/${job.id}/review`);
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy("");
    }
  };

  return (
    <>
      <PageHeader
        title={editId === null ? "New job opening" : "Edit job opening"}
        description="Describe the role. TechParity reviews the job description, then ranks your candidate pool and suggests profiles."
        actions={
          <Link className="btn out" to="/hiring">
            ← Hiring dashboard
          </Link>
        }
      />
      <div className="steps">
        <span className="s on">
          <span className="c" style={stepCircle}>
            1
          </span>
          Role & location
        </span>
        ·
        <span className="s on">
          <span className="c" style={stepCircle}>
            2
          </span>
          Job description
        </span>
        ·
        <span className="s">
          <span className="c">3</span>Review
        </span>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "minmax(0,340px) minmax(0,1fr)", gap: 18 }} className="rvw">
        <div className="card pad stack" style={{ gap: 14 }}>
          <div className="fld">
            <label className="lbl" htmlFor="nj-role">
              Target role
            </label>
            <input className="inp" id="nj-role" value={d.role} placeholder="e.g. Senior .NET Developer" onChange={(e) => set({ role: e.target.value })} />
          </div>
          <div className="fld">
            <label className="lbl" htmlFor="nj-client">
              Client name
            </label>
            <input className="inp" id="nj-client" value={d.client} placeholder="e.g. Northwind Fintech" onChange={(e) => set({ client: e.target.value })} />
          </div>
          <div className="g2" style={{ gap: 10 }}>
            <div className="fld">
              <label className="lbl" htmlFor="nj-status">
                Job status
              </label>
              <select className="sel" id="nj-status" value={d.status} onChange={(e) => set({ status: e.target.value as JobStatus })}>
                {JOB_STATUSES.map((s) => (
                  <option key={s}>{s}</option>
                ))}
              </select>
            </div>
            <div className="fld">
              <label className="lbl" htmlFor="nj-expiry">
                Expiry date
              </label>
              <input className="inp" type="date" id="nj-expiry" value={d.expiry} onChange={(e) => set({ expiry: e.target.value })} />
            </div>
          </div>
          <div className="fld">
            <label className="lbl" htmlFor="nj-years">
              Years of experience (optional)
            </label>
            <input className="inp" type="number" min={0} max={40} id="nj-years" value={d.years} placeholder="e.g. 6" onChange={(e) => set({ years: e.target.value })} />
          </div>
          <div className="fld">
            <label className="lbl" htmlFor="nj-skills">
              Skills (optional, comma-separated)
            </label>
            <input className="inp" id="nj-skills" value={d.skills} placeholder="e.g. C#, ASP.NET Core, Azure" onChange={(e) => set({ skills: e.target.value })} />
            <span className="xs muted" style={{ marginTop: 4 }}>
              Added to the JD's must-haves when you review.
            </span>
          </div>
          <div className="fld">
            <label className="lbl" htmlFor="nj-country">
              Location · country
            </label>
            <select className="sel" id="nj-country" value={d.country} onChange={(e) => set({ country: e.target.value })}>
              {(COUNTRIES.includes(d.country) ? COUNTRIES : [d.country, ...COUNTRIES]).map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </div>
          <div className="fld">
            <label className="lbl" htmlFor="nj-city">
              City (optional)
            </label>
            <input className="inp" id="nj-city" value={d.city} placeholder="e.g. Chennai" onChange={(e) => set({ city: e.target.value })} />
          </div>
          <div className="fld">
            <label className="sw">
              <input type="checkbox" checked={d.posted} onChange={(e) => set({ posted: e.target.checked })} />
              Post to job seekers
            </label>
            <span className="xs muted" style={{ marginTop: 4 }}>
              Job seekers on TechParity see this job in Job openings while it is Open and not expired, and can apply.
            </span>
          </div>
          <div className="fld">
            <label className="sw">
              <input type="checkbox" checked={d.showCompany} onChange={(e) => set({ showCompany: e.target.checked })} />
              Show company name
            </label>
            <span className="xs muted" style={{ marginTop: 4 }}>
              Job seekers see the client name (or yours). Off: they see "Confidential company".
            </span>
          </div>
          <button
            type="button"
            className="btn sec"
            onClick={() => {
              setD({ ...blankDraft(), ...SAMPLE_JOB, expiry: d.expiry, html: SAMPLE_JOB.jd_html });
              setJdMode("write");
            }}
          >
            🪄 Try a sample JD
          </button>
        </div>
        <div className="card pad" style={{ minWidth: 0 }}>
          <div className="row between">
            <label className="lbl" id="nj-jd-label" style={{ margin: 0 }}>
              Job description
            </label>
            <div className="segt">
              <button type="button" className={jdMode === "write" ? "on" : ""} onClick={() => setJdMode("write")}>
                ✎ Write / paste
              </button>
              <button type="button" className={jdMode === "upload" ? "on" : ""} onClick={() => setJdMode("upload")}>
                ⇪ Upload file
              </button>
            </div>
          </div>
          {jdMode === "upload" ? (
            <>
              <label
                className="drop"
                htmlFor="nj-file"
                style={{ marginTop: 12 }}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  void onFile(e.dataTransfer.files[0]);
                }}
              >
                <div style={{ fontSize: 26 }}>⇪</div>
                <b>{busy === "upload" ? "Reading the file…" : "Drop the JD here or click to choose"}</b>
                <div className="small muted">PDF, DOCX or TXT · up to 5 MB. The text opens in the editor so you can format and check it.</div>
              </label>
              <input type="file" id="nj-file" ref={fileRef} hidden accept=".pdf,.docx,.txt,.md" onChange={(e) => void onFile(e.target.files?.[0])} />
            </>
          ) : (
            <>
              <RichTextEditor
                id="nj-jd"
                labelledBy="nj-jd-label"
                value={d.html}
                onChange={(html) => set({ html })}
                placeholder="Write or paste the job description: about the company, responsibilities, requirements, benefits…"
                toolbarEnd={
                  <button type="button" className="btn sm" id="nj-enhance" disabled={busy === "enhance"} onClick={() => void enhance()}>
                    {busy === "enhance" ? "Enhancing…" : "✨ Enhance with AI"}
                  </button>
                }
              />
              <div className="row between xs muted" style={{ marginTop: 6 }}>
                <span>{words} words · use bold for headings and bullet lists for duties and skills</span>
                {d.enhanced && <span className="badge b-cyan">✨ Enhanced · review before posting</span>}
              </div>
            </>
          )}
        </div>
      </div>
      <div className="row end" style={{ marginTop: 16 }}>
        <Link className="btn out" to="/hiring">
          Cancel
        </Link>
        <button type="button" className="btn cyan lg" disabled={busy === "save"} onClick={() => void go()}>
          Review →
        </button>
      </div>
    </>
  );
}

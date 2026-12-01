import { useEffect, useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { printResume } from "@/components/resume/print";
import { isReviewTab, ReviewTabs, type ReviewTab } from "@/components/resume/ReviewTabs";
import { ScanDialog } from "@/components/resume/ScanDialog";
import { TemplateGallery } from "@/components/resume/TemplateGallery";
import { useResumeAnalysis } from "@/components/resume/useResumeAnalysis";
import { tone } from "@/components/resume/ui";
import { api, ApiError, errorMessage } from "@/lib/api";
import { normalize } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { ResumeOut, ResumePatch } from "@/lib/resumeTypes";
import { atsPicks, getTemplate, hasTemplate, recommendTemplates } from "@/lib/templates";

/** V.resreview: /resumes/:id/review (?tab=ai|picks|roles|tailor|cover|jobs). */
export default function ResumeReview() {
  const { id } = useParams();
  const resumeId = Number(id);
  const [params, setParams] = useSearchParams();
  const tabParam = params.get("tab");
  const tab: ReviewTab = isReviewTab(tabParam) ? tabParam : "ai";
  const [resume, setResume] = useState<ResumeOut | null>(null);
  const [missing, setMissing] = useState(false);
  const [gallery, setGallery] = useState(false);
  const [scan, setScan] = useState<{ prefill: { title: string; jd: string } | null } | null>(null);

  useEffect(() => {
    if (!Number.isInteger(resumeId)) return void setMissing(true);
    resumeApi
      .get(resumeId)
      .then((r) => setResume({ ...r, data: normalize(r.data) }))
      .catch((error) => {
        if (error instanceof ApiError && (error.status === 404 || error.status === 403)) setMissing(true);
        else toast.error(errorMessage(error));
      });
  }, [resumeId]);

  const { analysis } = useResumeAnalysis(resume?.data);
  const recs = useMemo(() => (resume ? recommendTemplates(resume.data, analysis) : []), [resume, analysis]);

  const save = async (patch: ResumePatch) => {
    if (!resume) return;
    const next = await resumeApi.update(resume.id, patch);
    setResume({ ...next, data: normalize(next.data) });
  };

  const reload = () => resumeApi.get(resumeId).then((r) => setResume({ ...r, data: normalize(r.data) }), () => undefined);

  // "Scan again" starts with the last scan's job, like the Hub's.
  const openScan = async () => {
    const lastId = resume?.last_audit?.id;
    const audit = lastId ? await api.getAudit(lastId).catch(() => null) : null;
    const v = audit?.versions[audit.versions.length - 1];
    setScan({ prefill: audit && v ? { title: audit.title, jd: v.jd_text } : null });
  };

  if (missing)
    return (
      <div className="card pad" style={{ textAlign: "center" }}>
        <p className="muted">This resume doesn't exist or belongs to another account.</p>
        <Link className="btn" to="/dashboard">
          ← Application Hub
        </Link>
      </div>
    );
  if (!resume) return <p className="muted">Loading…</p>;

  const best = atsPicks(recs)[0]?.template ?? getTemplate("clarity");
  const top = analysis?.roles[0];
  const last = resume.last_audit;

  return (
    <>
      <PageHeader
        title={`Review · ${resume.title}`}
        description="ATS scan, AI suggestions, recommended templates and the roles your profile fits best."
        actions={
          <>
            <Link className="btn out" to="/dashboard">
              ← Application Hub
            </Link>
            <Link className="btn sec" to={`/resumes/${resume.id}/edit`}>
              Edit
            </Link>
            <button
              type="button"
              className="btn"
              onClick={() => printResume({ data: resume.data, templateId: resume.template_id, accent: resume.accent, font: resume.font, title: resume.title })}
            >
              ⬇ Preview & download
            </button>
          </>
        }
      />
      <div className="row small muted" style={{ margin: "-8px 0 14px", gap: 16 }}>
        <span>
          Template: <b style={{ color: "#fff" }}>{hasTemplate(resume.template_id) ? getTemplate(resume.template_id).name : "No template yet"}</b>
        </span>
        {top && (
          <span>
            Top match: <b style={{ color: "#fff" }}>{top.title}</b> <span className={`badge b-${tone(top.pct)}`}>{top.pct}%</span>
          </span>
        )}
        <span>
          Best ATS template: <b style={{ color: "#fff" }}>{best.name}</b>
        </span>
        <span>
          {last ? (
            <>
              Last scan:{" "}
              <Link to={`/audits/${last.id}`}>
                {last.title} · {last.overall}%
              </Link>
            </>
          ) : (
            "Not scanned yet"
          )}{" "}
          ·{" "}
          <a role="button" tabIndex={0} onClick={openScan} onKeyDown={(e) => e.key === "Enter" && void openScan()}>
            ⚡ {last ? "Scan again" : "Scan my resume"}
          </a>
        </span>
      </div>
      <ReviewTabs
        resume={resume}
        analysis={analysis}
        tab={tab}
        onTab={(t) => setParams({ tab: t }, { replace: true })}
        onSave={save}
        onOpenGallery={() => setGallery(true)}
      />
      {scan && (
        <ScanDialog
          open
          onClose={() => setScan(null)}
          title={resume.title}
          data={resume.data}
          templateId={resume.template_id}
          accent={resume.accent}
          font={resume.font}
          rescan={!!last}
          prefill={scan.prefill}
          ensureId={async () => resume.id}
          onScanned={reload}
        />
      )}
      <TemplateGallery
        open={gallery}
        onClose={() => setGallery(false)}
        data={resume.data}
        current={resume.template_id}
        recs={recs}
        readiness={analysis?.ats.score ?? resume.ats_score}
        onPick={(tid) =>
          save({ template_id: tid, accent: null }).then(
            () => {
              setGallery(false);
              toast.success(`${getTemplate(tid).name} applied`);
            },
            (error) => toast.error(errorMessage(error)),
          )
        }
      />
    </>
  );
}

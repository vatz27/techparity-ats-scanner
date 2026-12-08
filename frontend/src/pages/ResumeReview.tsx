import { ArrowLeft, Download, FileQuestion, Pencil, ScanSearch } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { EmptyState, PageHeader } from "@/components/Layout";
import { isReviewTab, ReviewTabs, type ReviewTab } from "@/components/resume/ReviewTabs";
import { ScanDialog } from "@/components/resume/ScanDialog";
import { TemplateGallery } from "@/components/resume/TemplateGallery";
import { usePdfDownload } from "@/components/resume/usePdfDownload";
import { useResumeAnalysis } from "@/components/resume/useResumeAnalysis";
import { tone } from "@/components/resume/ui";
import { Button, buttonVariants } from "@/components/ui/button";
import { Badge, Skeleton } from "@/components/ui/primitives";
import { api, ApiError, errorMessage } from "@/lib/api";
import { normalize } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { ResumeOut, ResumePatch } from "@/lib/resumeTypes";
import { atsPicks, getTemplate, hasTemplate, recommendTemplates } from "@/lib/templates";

/** V.resreview: /resumes/:id/review (?tab=ai|picks|roles|tailor|cover|jobs). */
export default function ResumeReview() {
  const { id } = useParams();
  const resumeId = Number(id);
  const [downloadPdf, pdfDialog] = usePdfDownload(`/resumes/${resumeId}/edit`);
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
      <EmptyState
        heading="h1"
        icon={<FileQuestion />}
        title="Resume not found"
        body="This resume doesn't exist or belongs to another account."
        action={
          <Link className={buttonVariants()} to="/dashboard">
            <ArrowLeft aria-hidden />
            Application Hub
          </Link>
        }
      />
    );
  if (!resume)
    return (
      <div className="space-y-4" aria-busy="true" aria-label="Loading resume">
        <Skeleton className="h-9 w-72" />
        <Skeleton className="h-5 w-full max-w-xl" />
        <Skeleton className="h-96" />
      </div>
    );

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
            <Link className={buttonVariants({ variant: "secondary" })} to="/dashboard">
              <ArrowLeft aria-hidden />
              Application Hub
            </Link>
            <Link className={buttonVariants({ variant: "secondary" })} to={`/resumes/${resume.id}/edit`}>
              <Pencil aria-hidden />
              Edit
            </Link>
            <Button onClick={() => downloadPdf({ data: resume.data, templateId: resume.template_id, accent: resume.accent, font: resume.font, title: resume.title })}>
              <Download aria-hidden />
              Preview & download
            </Button>
          </>
        }
      />
      <div className="-mt-2 mb-5 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-muted">
        <span>
          Template: <span className="font-semibold text-fg">{hasTemplate(resume.template_id) ? getTemplate(resume.template_id).name : "No template yet"}</span>
        </span>
        {top && (
          <span className="inline-flex flex-wrap items-center gap-1.5">
            Top match: <span className="font-semibold text-fg">{top.title}</span> <Badge tone={tone(top.pct)}>{top.pct}%</Badge>
          </span>
        )}
        <span>
          Best ATS template: <span className="font-semibold text-fg">{best.name}</span>
        </span>
        <span>
          {last ? (
            <>
              Last scan:{" "}
              <Link to={`/audits/${last.id}`} className="font-medium text-link">
                {last.title} · {last.overall}%
              </Link>
            </>
          ) : (
            "Not scanned yet"
          )}
        </span>
        <span>
          <Button variant="link" className="h-auto px-0 gap-1 text-sm" onClick={() => void openScan()}>
            <ScanSearch aria-hidden />
            {last ? "Scan again" : "Scan my resume"}
          </Button>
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
      {pdfDialog}
    </>
  );
}

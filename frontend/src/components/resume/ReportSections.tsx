import { LayoutTemplate } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { IconChip } from "@/components/ReportCard";
import { errorMessage } from "@/lib/api";
import { normalize, primaryLevel } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { ResumeOut, ResumePatch } from "@/lib/resumeTypes";
import { recommendTemplates } from "@/lib/templates";

import { ReviewTabs, type ReviewTab } from "./ReviewTabs";
import { TemplateSection } from "./TemplateCard";
import { usePdfDownload } from "./usePdfDownload";
import { useResumeAnalysis } from "./useResumeAnalysis";

/** The PDF's title: it prints the saved builder resume, never a report version, so it is named as that. */
export const savedResumePdfTitle = (name: string) => `${name.trim() || "Resume"} - Your saved resume`;

/**
 * The audit report's "Resume review" and "Template & PDF" sections, shown when the audit was scanned from a built
 * resume. Both work on the saved builder resume (as it is now), not on the report version being viewed.
 */
export function ReportResumeSections({ resumeId, jdText, jdTitle }: { resumeId: number; jdText: string; jdTitle: string }) {
  const navigate = useNavigate();
  const [resume, setResume] = useState<ResumeOut | null>(null);
  const [tab, setTab] = useState<ReviewTab>("ai");
  const [downloadPdf, pdfDialog] = usePdfDownload(`/resumes/${resumeId}/edit`);

  useEffect(() => {
    resumeApi.get(resumeId).then(
      (r) => setResume({ ...r, data: normalize(r.data) }),
      () => setResume(null),
    );
  }, [resumeId]);

  const { analysis } = useResumeAnalysis(resume?.data);
  const recs = useMemo(() => (resume ? recommendTemplates(resume.data, analysis) : []), [resume, analysis]);

  if (!resume) return null;

  const save = async (patch: ResumePatch) => {
    const next = await resumeApi.update(resume.id, patch);
    setResume({ ...next, data: normalize(next.data) });
  };

  return (
    <>
      <ReviewTabs
        resume={resume}
        analysis={analysis}
        tab={tab}
        onTab={setTab}
        onSave={save}
        onOpenGallery={() => navigate(`/resumes/${resume.id}/edit`)}
        context={{ jdText, jdTitle, inReport: true }}
      />
      <TemplateSection
        data={resume.data}
        choice={{ templateId: resume.template_id, accent: resume.accent, font: resume.font }}
        recs={recs}
        readiness={analysis?.ats.score ?? resume.ats_score}
        level={primaryLevel(resume.data.level) || analysis?.level || ""}
        onChange={(p) =>
          save(p).then(
            () => toast.success(p.template_id ? "Template applied to your saved resume" : "Saved"),
            (error) => toast.error(errorMessage(error)),
          )
        }
        onBrowse={() => navigate(`/resumes/${resume.id}/edit`)}
        headerIcon={
          <IconChip tone="peach">
            <LayoutTemplate />
          </IconChip>
        }
        onPdf={() =>
          downloadPdf({
            data: resume.data,
            templateId: resume.template_id,
            accent: resume.accent,
            font: resume.font,
            title: savedResumePdfTitle(resume.data.personal.name),
          })
        }
      />
      {pdfDialog}
    </>
  );
}

import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { errorMessage } from "@/lib/api";
import { normalize } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { ResumeOut, ResumePatch } from "@/lib/resumeTypes";
import { recommendTemplates } from "@/lib/templates";

import { printResume } from "./print";
import { ReviewTabs, type ReviewTab } from "./ReviewTabs";
import { TemplateSection } from "./TemplateCard";
import { useResumeAnalysis } from "./useResumeAnalysis";

/** The audit report's "Resume review" and "Template & PDF" sections, shown when the audit was scanned from a built resume. */
export function ReportResumeSections({
  resumeId,
  jdText,
  jdTitle,
  versionLabel,
}: {
  resumeId: number;
  jdText: string;
  jdTitle: string;
  versionLabel: string;
}) {
  const navigate = useNavigate();
  const [resume, setResume] = useState<ResumeOut | null>(null);
  const [tab, setTab] = useState<ReviewTab>("ai");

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
        context={{ jdText, jdTitle, versionLabel, inReport: true }}
        style={{ marginTop: 28 }}
      />
      <TemplateSection
        data={resume.data}
        choice={{ templateId: resume.template_id, accent: resume.accent, font: resume.font }}
        recs={recs}
        readiness={analysis?.ats.score ?? resume.ats_score}
        level={resume.data.level || analysis?.level || ""}
        versionLabel={versionLabel}
        onChange={(p) =>
          save(p).then(
            () => toast.success(p.template_id ? `Template applied to resume ${versionLabel}` : "Saved"),
            (error) => toast.error(errorMessage(error)),
          )
        }
        onBrowse={() => navigate(`/resumes/${resume.id}/edit`)}
        onPdf={() =>
          printResume({
            data: resume.data,
            templateId: resume.template_id,
            accent: resume.accent,
            font: resume.font,
            title: `${resume.data.personal.name || "Resume"} - ${jdTitle} ${versionLabel}`,
          })
        }
      />
    </>
  );
}

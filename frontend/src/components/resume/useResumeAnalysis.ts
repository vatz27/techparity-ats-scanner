import { useEffect, useMemo, useState } from "react";

import { localAts } from "@/lib/resumeData";
import { resumeApi } from "@/lib/resumeApi";
import type { Analysis, ResumeData } from "@/lib/resumeTypes";

/**
 * ATS readiness, matched roles and career level for resume data, from POST /api/resumes/analyze (debounced).
 * Until the API answers (or when it can't be reached) the local checks fill in, with no roles.
 */
export function useResumeAnalysis(data: ResumeData | null | undefined, delay = 700): { analysis: Analysis | null; remote: boolean } {
  const [remote, setRemote] = useState<Analysis | null>(null);
  const key = useMemo(() => (data ? JSON.stringify(data) : ""), [data]);

  useEffect(() => {
    if (!data) return;
    let live = true;
    const timer = window.setTimeout(() => {
      resumeApi
        .analyze(data)
        .then((a) => live && setRemote(a))
        .catch(() => live && setRemote(null));
    }, delay);
    return () => {
      live = false;
      window.clearTimeout(timer);
    };
    // `key` stands for `data`: re-analyse only when the content really changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, delay]);

  const fallback = useMemo<Analysis | null>(
    () => (data ? { ats: localAts(data), roles: [], level: data.level, years: 0, completeness: 0, domain: data.domain } : null),
    [data],
  );
  return { analysis: remote ?? fallback, remote: !!remote };
}

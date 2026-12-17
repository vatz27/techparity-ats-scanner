/** Typed client for /api/talent (recruiter or admin only). Errors are ApiError, like lib/api.ts. */
import { json, request } from "@/lib/api";

import type { CandidateDetail, CandidateStatus, MatchOut, PoolOut, PoolResume, UploadOut } from "./talentTypes";

export const MAX_UPLOAD_FILES = 20;
export const UPLOAD_ACCEPT = ".pdf,.docx,.txt,.md";
export const ORIGINS = ["Referral", "Applicant", "Naukri", "LinkedIn", "Foundit", "Indeed", "Other"] as const;
export type Origin = (typeof ORIGINS)[number];

export const talentApi = {
  pool: () => request<PoolOut>("/api/talent/pool"),

  /** `jobId`: uploading from a job's candidate page links new people to that job. */
  upload: (files: File[], origin: string, consent: boolean, jobId?: number | null) => {
    const form = new FormData();
    for (const file of files.slice(0, MAX_UPLOAD_FILES)) form.append("files", file);
    form.append("origin", origin);
    form.append("consent", consent ? "true" : "false");
    if (jobId) form.append("job_id", String(jobId));
    return request<UploadOut>("/api/talent/pool/upload", { method: "POST", body: form });
  },

  update: (id: number, patch: { status?: CandidateStatus; notes?: string }) =>
    request<PoolResume>(`/api/talent/pool/${id}`, json("PATCH", patch)),

  remove: (id: number) => request<void>(`/api/talent/pool/${id}`, json("DELETE")),

  removeAll: () => request<void>("/api/talent/pool", json("DELETE")),

  match: (input: { jd_text: string; title?: string; location?: string; resume_ids?: number[] }) =>
    request<MatchOut>("/api/talent/match", json("POST", input)),

  detail: (id: number, jd_text: string) => request<CandidateDetail>(`/api/talent/candidates/${id}/detail`, json("POST", { jd_text })),
};

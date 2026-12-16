/** Typed client for /api/resumes and /api/jobs (job seekers and admins). Errors are ApiError, like lib/api.ts. */
import { json, request } from "@/lib/api";

import type {
  Analysis,
  CoverLetter,
  ImportOut,
  ImproveKind,
  ImproveOut,
  JdMatch,
  JobResults,
  JobSearch,
  ResumeCreate,
  ResumeData,
  ResumeOut,
  ResumePatch,
  ResumeSummary,
  ScanOut,
} from "./resumeTypes";

export const RESUME_UPLOAD_ACCEPT = ".pdf,.docx,.txt,.md";
export const RESUME_UPLOAD_MAX_BYTES = 5 * 1024 * 1024;

export const resumeApi = {
  list: () => request<ResumeSummary[]>("/api/resumes"),
  get: (id: number) => request<ResumeOut>(`/api/resumes/${id}`),
  create: (input: ResumeCreate) => request<ResumeOut>("/api/resumes", json("POST", input)),
  update: (id: number, patch: ResumePatch) => request<ResumeOut>(`/api/resumes/${id}`, json("PATCH", patch)),
  duplicate: (id: number) => request<ResumeOut>(`/api/resumes/${id}/duplicate`, json("POST")),
  remove: (id: number) => request<void>(`/api/resumes/${id}`, json("DELETE")),

  importUpload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<ImportOut>("/api/resumes/import/upload", { method: "POST", body: form });
  },
  importText: (text: string) => request<ImportOut>("/api/resumes/import/text", json("POST", { text })),
  importLinkedin: (url: string) => request<ImportOut>("/api/resumes/import/linkedin", json("POST", { url })),

  analyze: (data: ResumeData) => request<Analysis>("/api/resumes/analyze", json("POST", { data })),
  improve: (kind: ImproveKind, data: ResumeData, index?: number) =>
    request<ImproveOut>("/api/resumes/ai/improve", json("POST", { kind, data, index })),
  /** The list's best-backed skills, at most the limit, in the person's own order. */
  bestSkills: (data: ResumeData) => request<{ skills: string[] }>("/api/resumes/skills/best", json("POST", { data })).then((r) => r.skills),
  jdMatch: (data: ResumeData, jd: string) => request<JdMatch>("/api/resumes/ai/jd-match", json("POST", { data, jd })),
  /** With resume_id, a resume that has been scanned gets its scan's evidence-based letter (the audit report's). */
  coverLetter: (data: ResumeData, company: string, role: string, resumeId?: number) =>
    request<CoverLetter>("/api/resumes/ai/cover-letter", json("POST", { data, company, role, resume_id: resumeId })),

  scan: (id: number, input: { title: string; jd_text: string }) => request<ScanOut>(`/api/resumes/${id}/scan`, json("POST", input)),

  searchJobs: (q: JobSearch) => {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(q)) {
      if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
    }
    return request<JobResults>(`/api/jobs/search?${params}`);
  },
};

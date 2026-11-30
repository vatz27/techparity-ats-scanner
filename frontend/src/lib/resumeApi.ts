/** Typed client for /api/resumes and /api/jobs (job seekers and admins). Errors are ApiError, like lib/api.ts. */
import { toast } from "sonner";

import { ApiError } from "@/lib/api";
import { useAuth } from "@/store/auth";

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

function detailOf(body: unknown, fallback: string): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  }
  return fallback;
}

// Same as lib/talentApi.ts: mirrors the private request() in lib/api.ts (auth header, 204, error shape, session end).
async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = useAuth.getState().token;
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");

  let response: Response;
  try {
    response = await fetch(path, { ...init, headers });
  } catch {
    throw new ApiError(0, "Can't reach the server. Check that the API is running");
  }
  if (response.status === 204) return undefined as T;
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const message = detailOf(body, `Request failed (${response.status})`);
    if (token && (response.status === 401 || (response.status === 403 && /inactive/i.test(message)))) {
      useAuth.getState().logout();
      toast.error(message);
    }
    throw new ApiError(response.status, message);
  }
  return body as T;
}

const json = (method: string, data?: unknown): RequestInit => ({
  method,
  body: data === undefined ? undefined : JSON.stringify(data),
});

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
  jdMatch: (data: ResumeData, jd: string) => request<JdMatch>("/api/resumes/ai/jd-match", json("POST", { data, jd })),
  coverLetter: (data: ResumeData, company: string, role: string) =>
    request<CoverLetter>("/api/resumes/ai/cover-letter", json("POST", { data, company, role })),

  scan: (id: number, input: { title: string; jd_text: string }) => request<ScanOut>(`/api/resumes/${id}/scan`, json("POST", input)),

  searchJobs: (q: JobSearch) => {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(q)) {
      if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
    }
    return request<JobResults>(`/api/jobs/search?${params}`);
  },
};

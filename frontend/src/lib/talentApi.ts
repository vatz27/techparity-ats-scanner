/** Typed client for /api/talent (recruiter or admin only). Errors are ApiError, like lib/api.ts. */
import { toast } from "sonner";

import { ApiError } from "@/lib/api";
import { useAuth } from "@/store/auth";

import type { CandidateDetail, CandidateStatus, JdReview, MatchOut, PoolOut, PoolResume, UploadOut } from "./talentTypes";

export const MAX_UPLOAD_FILES = 20;
export const UPLOAD_ACCEPT = ".pdf,.docx,.txt,.md";
export const ORIGINS = ["Referral", "Applicant", "Naukri", "LinkedIn", "Foundit", "Indeed", "Other"] as const;
export type Origin = (typeof ORIGINS)[number];

function detailOf(body: unknown, fallback: string): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  }
  return fallback;
}

// Mirrors the private request() in lib/api.ts (same auth header, 204 handling, error shape and session-ended logout).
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

export const talentApi = {
  pool: () => request<PoolOut>("/api/talent/pool"),

  upload: (files: File[], origin: string, consent: boolean) => {
    const form = new FormData();
    for (const file of files.slice(0, MAX_UPLOAD_FILES)) form.append("files", file);
    form.append("origin", origin);
    form.append("consent", consent ? "true" : "false");
    return request<UploadOut>("/api/talent/pool/upload", { method: "POST", body: form });
  },

  update: (id: number, patch: { status?: CandidateStatus; notes?: string }) =>
    request<PoolResume>(`/api/talent/pool/${id}`, json("PATCH", patch)),

  remove: (id: number) => request<void>(`/api/talent/pool/${id}`, json("DELETE")),

  removeAll: () => request<void>("/api/talent/pool", json("DELETE")),

  match: (input: { jd_text: string; title?: string; resume_ids?: number[] }) =>
    request<MatchOut>("/api/talent/match", json("POST", input)),

  detail: (id: number, jd_text: string) => request<CandidateDetail>(`/api/talent/candidates/${id}/detail`, json("POST", { jd_text })),

  jdReview: (input: { jd_text: string; title?: string }) => request<JdReview>("/api/talent/jd-review", json("POST", input)),
};

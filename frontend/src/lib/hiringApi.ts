/** Typed client for /api/hiring (employer side or admin, owner-only). Errors are ApiError, like lib/api.ts. */
import { toast } from "sonner";

import { ApiError } from "@/lib/api";
import { useAuth } from "@/store/auth";

import type {
  EmailInput,
  EmailOut,
  EnhanceOut,
  HiringJob,
  HiringJobInput,
  HiringReview,
  JobAndReview,
  ProfilesOut,
} from "./hiringTypes";

function detailOf(body: unknown, fallback: string): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  }
  return fallback;
}

// Mirrors the request() in lib/api.ts and lib/talentApi.ts (auth header, 204 handling, error shape, session-ended logout).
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

export const hiringApi = {
  list: () => request<HiringJob[]>("/api/hiring/jobs"),
  get: (id: number) => request<HiringJob>(`/api/hiring/jobs/${id}`),
  create: (data: HiringJobInput) => request<HiringJob>("/api/hiring/jobs", json("POST", data)),
  update: (id: number, data: Partial<HiringJobInput>) => request<HiringJob>(`/api/hiring/jobs/${id}`, json("PATCH", data)),
  remove: (id: number) => request<void>(`/api/hiring/jobs/${id}`, json("DELETE")),

  enhance: (data: { role: string; location?: string; jd_html: string; skills?: string; years?: number | null }) =>
    request<EnhanceOut>("/api/hiring/enhance", json("POST", data)),

  review: (id: number) => request<HiringReview>(`/api/hiring/jobs/${id}/review`, json("POST")),
  applyFixes: (id: number, ids: string[] = []) => request<JobAndReview>(`/api/hiring/jobs/${id}/apply-fixes`, json("POST", { ids })),
  useTailored: (id: number, text: string) => request<JobAndReview>(`/api/hiring/jobs/${id}/use-tailored`, json("POST", { text })),

  profiles: (id: number) => request<ProfilesOut>(`/api/hiring/jobs/${id}/profiles`),
  email: (id: number, data: EmailInput) => request<EmailOut>(`/api/hiring/jobs/${id}/email`, json("POST", data)),
};

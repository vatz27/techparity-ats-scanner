/** Typed client for /api/hiring (employer side or admin, owner-only). Errors are ApiError, like lib/api.ts. */
import { json, request } from "@/lib/api";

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

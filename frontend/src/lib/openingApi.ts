/** Typed client for /api/openings (job seekers and admins). Errors are ApiError, like lib/api.ts. */
import { json, request } from "@/lib/api";

import { openingsQuery } from "./openings";
import type { Application, Opening, OpeningDetail } from "./openingTypes";

export const openingApi = {
  list: (q = "", location = "", country = "") => request<Opening[]>(`/api/openings${openingsQuery(q, location, country)}`),
  get: (id: number) => request<OpeningDetail>(`/api/openings/${id}`),
  apply: (id: number, resumeId: number) => request<Application>(`/api/openings/${id}/apply`, json("POST", { resume_id: resumeId })),
  applications: () => request<Application[]>("/api/openings/applications"),
};

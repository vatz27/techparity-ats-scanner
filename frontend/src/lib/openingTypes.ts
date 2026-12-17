/** Job openings (job-seeker side): jobs employers posted, and the seeker's applications. API: /api/openings/*. */

/** What a seeker sees of a job they applied to. */
export type ApplicationJobStatus = "Open" | "Closed" | "Expired";

export interface Opening {
  id: number;
  role: string;
  /** the client or the employer's name, or "Confidential company" */
  company: string;
  city: string | null;
  country: string;
  years: number | null;
  skills: string[];
  /** the first lines of the JD */
  snippet: string;
  updated_at: string;
  /** ISO date (YYYY-MM-DD) or null */
  expiry_date: string | null;
  applied: boolean;
  /** fit against the seeker's most recently updated resume (the Talent Match score); null without a resume */
  match: number | null;
}

export interface ResumeChoice {
  id: number;
  title: string;
}

export interface OpeningDetail extends Opening {
  jd_text: string;
  /** newest first; `match` is scored against the first one */
  my_resumes: ResumeChoice[];
}

export interface Application {
  id: number;
  job_id: number;
  role: string;
  company: string;
  resume_id: number | null;
  /** when they applied */
  created_at: string;
  job_status: ApplicationJobStatus;
}

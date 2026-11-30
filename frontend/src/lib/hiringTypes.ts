/** Hiring hub (employer side): job openings, JD review, suggested profiles and outreach. API: /api/hiring/*. */

export const JOB_STATUSES = ["Draft", "Open", "In Progress", "Completed"] as const;
export type JobStatus = (typeof JOB_STATUSES)[number];

export interface HiringJob {
  id: number;
  role: string;
  client: string | null;
  country: string;
  city: string | null;
  /** "City, Country" or the country */
  location: string;
  status: JobStatus;
  /** ISO date (YYYY-MM-DD) or null */
  expiry_date: string | null;
  years: number | null;
  /** comma-separated */
  skills: string | null;
  jd_html: string;
  jd_text: string;
  enhanced: boolean;
  /** last JD review score, null before the first review */
  quality: number | null;
  /** pool rows linked to this job */
  candidates: number;
  /** profiles at 80%+ from the last scoring; may be 0 */
  strong: number;
  /** best fit % from the last scoring; null before scoring */
  best_fit: number | null;
  updated_at: string;
}

export interface HiringJobInput {
  role: string;
  client?: string | null;
  country: string;
  city?: string | null;
  status: JobStatus;
  expiry_date?: string | null;
  years?: number | null;
  skills?: string | null;
  jd_html: string;
}

export interface EnhanceOut {
  jd_html: string;
  mode: string;
}

export type Severity = "high" | "med" | "low";

export interface HiringSuggestion {
  id: string;
  severity: Severity;
  title: string;
  desc: string;
  evidence: string[];
  /** opaque fix operations, applied server-side by apply-fixes */
  fixes: unknown[];
}

export interface MatchedRole {
  title: string;
  domain: string;
  level: string;
  pct: number;
  matched: string[];
  missing: string[];
}

export interface HiringReview {
  quality: number;
  level: string;
  years: number | null;
  words: number;
  skills: string[];
  categories: { name: string; skills: string[] }[];
  suggestions: HiringSuggestion[];
  strengths: string[];
  roles: MatchedRole[];
  tailored_jd: string;
  mode: string;
}

export interface JobAndReview {
  job: HiringJob;
  review: HiringReview;
}

export interface SuggestedProfile {
  key: string;
  source: "pool" | "platform";
  name: string;
  headline: string;
  location: string;
  email: string | null;
  fit: number;
  label: string;
  matched: string[];
  partial: { skill: string; via: string }[];
  missing: string[];
  total_years: number;
  relevant_years: number;
  contacted: boolean;
}

export interface ProfilesOut {
  profiles: SuggestedProfile[];
}

export interface EmailInput {
  key: string;
  subject: string;
  body: string;
  from_name: string;
  reply_to: string;
}

export interface EmailOut {
  sent: boolean;
  mode: "smtp" | "log";
  pool_id: number;
}

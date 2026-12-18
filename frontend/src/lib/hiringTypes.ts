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
  /** shown to job seekers (Job openings) while Open and unexpired */
  posted: boolean;
  /** job seekers see the company name; off: "Confidential company" */
  show_company: boolean;
  /** job seekers who applied through Job openings */
  applicants: number;
  /** profiles scored at the last Suggested profiles run; null before the first run */
  ranked: number | null;
  /** profiles at 80%+ from the last Suggested profiles run; null before the first run */
  strong: number | null;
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
  /** set after "Enhance with AI" */
  enhanced?: boolean;
  posted?: boolean;
  show_company?: boolean;
}

export interface EnhanceOut {
  jd_html: string;
  mode: "claude" | "rules";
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
  /** "log": SMTP isn't set up on the server, so outreach email is only written to the server log */
  email_mode: "brevo" | "resend" | "smtp" | "log";
}

export interface EmailInput {
  key: string;
  subject: string;
  body: string;
  from_name: string;
  reply_to: string;
  /** {company}; empty: the job's client, else the employer's name */
  company: string;
}

export interface EmailOut {
  sent: boolean;
  mode: "brevo" | "resend" | "smtp" | "log";
  pool_id: number;
}

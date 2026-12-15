/** Talent Match (employer side): one JD ranked against the employer's own uploaded resumes. API: /api/talent/*. */
import type { ExperienceMatch, YearsSummary } from "./experience";
import type { Metrics } from "./types";

export type CandidateStatus = "new" | "applied" | "shortlisted" | "contacted" | "interviewing" | "rejected" | "hired";

export interface PoolResume {
  id: number;
  name: string;
  email: string | null;
  file_name: string;
  origin: string;
  total_years: number;
  status: CandidateStatus;
  notes: string;
  created_at: string;
  /** ISO date the resume is deleted automatically (retention) */
  expires_at: string;
  /** hiring job this person was added for (e.g. emailed from a JD review), if any */
  job_id?: number | null;
  job_role?: string | null;
}

export interface PoolOut {
  total: number;
  by_origin: Record<string, number>;
  retention_days: number;
  resumes: PoolResume[];
}

export interface UploadResult {
  file: string;
  ok: boolean;
  error?: string;
  id?: number;
  updated?: boolean;
  /** Added although this person in the pool has the same email: a possible duplicate. */
  same_email_as?: string | null;
}

export interface UploadOut {
  added: number;
  updated: number;
  results: UploadResult[];
}

export interface MatchCandidate {
  resume_id: number;
  /** hidden as "Candidate #id" by the UI in blind mode */
  name: string;
  email: string | null;
  origin: string;
  status: CandidateStatus;
  overall: number;
  recruiter: number;
  ats: number;
  must_met: number;
  must_total: number;
  domain_fit: "same" | "adjacent" | "different";
  years: YearsSummary;
  matched: string[];
  /** equivalent tools, e.g. "OpenShift ≈ Kubernetes" */
  equivalent: string[];
  missing_must: string[];
  /** "Apply now" | "Tailor first" | "Stretch" | "Skip" from verdict.py, shown to employers as Strong / Good / Stretch / Low */
  verdict: string;
  /** one-line reason, e.g. "7/8 must-haves, missing Kafka" */
  why: string;
  /** Truth Guard flags to verify, never a penalty */
  flags: string[];
}

export interface JdSuggestion {
  id: string;
  severity: "high" | "medium" | "low";
  title: string;
  desc: string;
  evidence?: string;
  /** machine-applicable plain-text fixes */
  fixes: { op: "line" | "word" | "prepend" | "append"; find?: string; to: string }[];
}

export interface JdReview {
  title: string;
  level: string;
  years_required: number | null;
  skills: string[];
  quality: number;
  suggestions: JdSuggestion[];
  strengths: string[];
  tailored_jd: string;
}

export interface MatchOut {
  jd: { title: string; must_total: number; years_required: number | null };
  review: JdReview;
  candidates: MatchCandidate[];
  /** resumes that failed to score */
  skipped: number;
}

export interface CandidateDetail {
  resume: PoolResume;
  resume_text: string;
  metrics: Metrics & { experience?: ExperienceMatch };
}

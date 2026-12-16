// Resume Studio types. Mirrors the /api/resumes and /api/jobs shapes in the Resume Studio spec.

export interface Personal {
  name: string;
  headline: string;
  email: string;
  phone: string;
  location: string;
  website: string;
  linkedin: string;
  github: string;
}

export interface Experience {
  role: string;
  company: string;
  location: string;
  /** "2020", or "2020-04" from a month input */
  start: string;
  end: string;
  current: boolean;
  bullets: string[];
}

export interface Education {
  degree: string;
  school: string;
  start: string;
  end: string;
  score: string;
}

export interface Project {
  name: string;
  /** The organisation or client the project was for. */
  org: string;
  link: string;
  desc: string;
  role: string;
  start: string;
  end: string;
  current: boolean;
  responsibilities: string[];
  skills: string[];
}

export interface Certification {
  name: string;
  issuer: string;
  year: string;
}

export interface ResumeData {
  domain: string;
  level: string;
  personal: Personal;
  summary: string;
  experience: Experience[];
  education: Education[];
  skills: string[];
  /** Skills left out of the list by its limit, kept so they can be put back. Never printed on the resume. */
  moreSkills?: string[];
  projects: Project[];
  certifications: Certification[];
  languages: string[];
  achievements: string[];
  /** 1-5 per skill name (optional). */
  skillRatings?: Record<string, number>;
  showSkillRatings?: boolean;
}

export type ResumeSource = "form" | "upload" | "paste" | "linkedin" | "sample" | "copy";

export interface LastAudit {
  id: number;
  title: string;
  overall: number;
  ats: number;
  recruiter: number;
  version_label: string;
  versions: number;
}

export interface ResumeSummary {
  id: number;
  title: string;
  template_id: string | null;
  accent: string | null;
  font: string | null;
  source: string;
  ats_score: number;
  completeness: number;
  open_to_employers: boolean;
  updated_at: string;
  last_audit: LastAudit | null;
}

export interface ResumeOut extends ResumeSummary {
  data: ResumeData;
}

export interface ResumeCreate {
  title: string;
  source: ResumeSource;
  data: ResumeData;
  template_id?: string | null;
}

export interface ResumePatch {
  title?: string;
  data?: ResumeData;
  template_id?: string | null;
  accent?: string | null;
  font?: string | null;
  open_to_employers?: boolean;
}

export interface ImportOut {
  data: Partial<ResumeData>;
  mode?: "claude" | "rules";
  /** LinkedIn import only: what could and couldn't be read. */
  note?: string;
}

export interface AtsCheck {
  id: string;
  ok: boolean;
  weight: number;
  label: string;
}

export interface AtsStats {
  bullets: number;
  quantified: number;
  strong: number;
  typos: string[];
  summary_words: number;
  skills: number;
}

export interface AtsReport {
  score: number;
  grade: string;
  checks: AtsCheck[];
  stats: AtsStats;
}

export interface RoleMatch {
  title: string;
  domain: string;
  level: string;
  pct: number;
  matched: string[];
  missing: string[];
}

export interface Analysis {
  ats: AtsReport;
  roles: RoleMatch[];
  level: string;
  years: number;
  completeness: number;
  /** null when the resume names no domain. */
  domain: string | null;
}

export type ImproveKind = "summary" | "bullets" | "skills" | "fix_all";

/** `after` is a string (summary), a list (bullets, skills) or a whole resume (fix_all), depending on the kind. */
export interface ImproveOut {
  before: unknown;
  after: unknown;
  mode: string;
  /** Skills: why each one is suggested, and others often asked for in `role`. */
  reasons?: Record<string, string>;
  related?: string[];
  role?: string;
  /** What would make a summary stronger when there is nothing left to reword. */
  tip?: string;
}

export interface JdMatch {
  pct: number;
  found: string[];
  missing: string[];
  total: number;
}

export interface CoverLetter {
  text: string;
  /** "evidence": the audit report's letter, from the saved scan audit_id / version_label. */
  mode: "claude" | "rules" | "evidence";
  audit_id?: number | null;
  version_label?: string | null;
}

export interface ScanOut {
  audit_id: number;
  version_label: string;
  overall: number;
  ats: number;
  recruiter: number;
  new_audit: boolean;
  /** The audit used: a scan against another job gets its own audit, titled with that job. */
  audit_title?: string;
  /** Nothing changed since that audit's latest version, so it was returned and no scan ran. */
  unchanged?: boolean;
}

export interface JobFit {
  score: number;
  label: string;
  matched: string[];
  partial: { skill: string; via: string }[];
  missing: string[];
  total: number;
  title_pct: number;
  tips: string[];
}

export interface Job {
  id: string;
  source: string;
  title: string;
  company: string;
  location: string;
  remote: boolean;
  url: string;
  posted_at: string | null;
  salary: string;
  tags: string[];
  level: string;
  snippet: string;
  logo: string;
  fit: JobFit | null;
}

export interface JobResults {
  jobs: Job[];
  total: number;
  sources: { name: string; ok: boolean; count: number }[];
  links: { name: string; url: string }[];
  /** The roles that were searched: the one typed, or the person's own when nothing was. */
  searched: string[];
}

export interface JobSearch {
  role?: string;
  country?: string;
  level?: string;
  tech?: string;
  include_remote?: boolean;
  resume_id?: number;
}

/** Router state New Audit accepts, so other pages can open it pre-filled. */
export interface AuditPrefill {
  resumeText?: string;
  /** The saved resume resumeText came from, so the audit links to it. */
  resumeId?: number;
  jdTitle?: string;
  jdText?: string;
}

/** Router state Triage accepts: a saved resume to pick and the role the jobs are for. */
export interface TriagePrefill {
  resumeId?: number;
  role?: string;
}

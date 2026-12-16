// Mirrors backend/app/schemas.py and the metrics dicts built by backend/app/engine/assess.py and scan.py.

/** "duty": asked only under the job's responsibilities, beside a list of requirements; it weighs half a must-have. */
export type Importance = "must" | "duty" | "nice";

export type Role = "admin" | "user";

/** admin and member have no time limit; trial ends at expiry_date; expired can read reports but not scan. */
export type Access = "admin" | "member" | "trial" | "expired";

export interface User {
  id: number;
  name: string;
  email: string;
  role: Role;
  is_admin: boolean;
  /** employer side (Hiring dashboard, Talent Match); admins always have it */
  is_recruiter?: boolean;
  /** job-seeker side (Application Hub, Resume builder); admins always have it. Older sessions may lack it: treat missing as true. */
  is_job_seeker: boolean;
  is_active: boolean;
  target_role: string | null;
  created_at: string;
  phone_country_code: string | null;
  phone: string | null;
  is_member: boolean | null;
  expiry_date: string | null;
  access: Access;
  can_scan: boolean;
  /** The Google profile photo; null for an invited account that hasn't signed in yet, and for dev logins. */
  avatar_url: string | null;
  /** Asked for employer access; an admin hasn't approved or declined it yet. */
  employer_request_pending?: boolean;
  employer_requested_at?: string | null;
  /** The company given with the employer access request. */
  employer_company?: string | null;
}

/** A sign-in provider from GET /api/auth/providers. Signing in is a full-page navigation to login_url. */
export interface AuthProvider {
  id: string;
  name: string;
  login_url: string;
}

export interface AuthProviders {
  providers: AuthProvider[];
  /** Local dev and QA only: POST /api/auth/dev/login signs in by email, with no provider. */
  dev_login: boolean;
}

export interface AtsPart {
  id: "keywords" | "must_keywords" | "qualifications" | "title" | "placement" | "format" | "soft_skills";
  label: string;
  /** Share of the ATS score when every part applies; parts that don't apply are left out and the rest rescaled. */
  weight: number;
  score: number;
  detail: string;
}

export interface AtsBreakdown {
  score: number;
  parts: AtsPart[];
}

/** A row of the admin's User management grid. */
export interface AdminUser extends User {
  audit_count: number;
  last_audit_at: string | null;
}

export interface ProfileInput {
  name: string;
  target_role?: string | null;
  phone_country_code?: string | null;
  phone?: string | null;
}

export interface AdminUserInput extends Partial<ProfileInput> {
  email?: string;
  is_active?: boolean;
  is_admin?: boolean;
  is_member?: boolean;
  is_recruiter?: boolean;
  is_job_seeker?: boolean;
  /** null clears it (no end date). */
  expiry_date?: string | null;
}

/** An account an admin invites by email; the person then signs in with Google using that email. Leaving expiry_date
 * out gives the standard free trial; leaving name out lets their Google name fill it on first sign-in. */
export interface AdminUserCreate extends Partial<ProfileInput> {
  email: string;
  is_active: boolean;
  is_admin: boolean;
  is_member: boolean;
  is_recruiter?: boolean;
  is_job_seeker?: boolean;
  expiry_date?: string;
}

/** Admin-editable settings (GET/PUT /api/admin/settings). */
export interface AppSettings {
  trial_days: number;
  membership_monthly_price: number;
  membership_yearly_price: number;
  membership_currency: string;
}

export interface Plans {
  trial_days: number;
  currency: string;
  monthly_price: number;
  yearly_price: number;
  payments_enabled: boolean;
  /** Who to ask for a membership or employer access while there is no online payment; null when none is set. */
  admin_contact: string | null;
}

export interface HelpAnswer {
  title: string;
  answer: string;
  link: string | null;
  link_label: string | null;
}

export interface HelpReply {
  answer: HelpAnswer | null;
  related: HelpAnswer[];
  confident: boolean;
}

export type TermStatus = "exact" | "implicit" | "missing";

export interface JdTerm {
  id: string;
  name: string;
  category: string;
  status: TermStatus;
  found_as?: string | null;
  via_alias?: boolean;
  via_term?: string | null;
  /** Claude scans: false for experience/education gaps, which Auto-Merge can't fix with a keyword. */
  mergeable?: boolean;
  merge_term?: string;
  /** Only in the keyword block Auto-Merge added: an ATS finds the word, but no role or project shows it. */
  listed?: boolean;
}

export type AiStatus = "met" | "equivalent" | "partial" | "missing";

export interface BulletResult {
  /** "R1", "R2"...; versions scanned before the evidence map have no id. */
  id?: string;
  text: string;
  score: number;
  terms: { name: string; status: TermStatus }[];
  /** 0-based index into the resume's lines; null when there is no evidence or the engine keeps no quotes. */
  evidence_line?: number | null;
  // Requirement-based engines (Claude, local semantic) only:
  importance?: Importance;
  kind?: string;
  keywords?: string[];
  mergeable?: boolean;
  ai_status?: AiStatus;
  evidence?: string[];
  resume_equivalent?: string;
  reason?: string;
  literal?: string | null;
  /** How an equivalent was found; only "parity" and "onet_category" get a Parity Bridge. Local semantic engine only. */
  equivalence_source?: "parity" | "onet_category" | "meaning" | "sibling" | "choice" | null;
  /** Scorecard category; missing on versions saved before the Category Scorecard. */
  category?: string;
}

/** The two lenses: what a keyword ATS sees and what a recruiter would credit. */
export interface Views {
  ats: number;
  recruiter: number;
  must_met: number;
  must_total: number;
}

export interface DomainFit {
  role_title: string;
  jd_domain: string;
  jd_seniority: string;
  resume_domain: string;
  fit: "same" | "adjacent" | "different";
  reason: string;
  cap: number;
  /** One sentence on why the score is capped; missing on older versions. */
  explanation?: string;
}

export interface Competency {
  category: string;
  score: number;
  terms: number;
}

export interface SenioritySignal {
  label: string;
  count: number;
  target: number;
}

export interface Recommendation {
  kind: "terminology" | "modernize" | "missing" | "seniority" | "domain" | "impact";
  title: string;
  detail: string;
}

export type CredibilityKind = "no_role_evidence" | "unsupported_claim" | "repetition" | "jd_copy" | "legacy_block";

/** A Truth Guard flag; each one points at a resume line (0-based, like evidence_line), a requirement, or both. */
export interface CredibilityFlag {
  kind: CredibilityKind;
  requirement_id: string | null;
  term: string | null;
  line: number | null;
  message: string;
  fix: string;
}

export interface Credibility {
  flags: CredibilityFlag[];
  unsupported_count: number;
}

/** Parity Bridge: the evidence line reworded to name the job's term next to the equivalent the resume uses. */
export interface Bridge {
  requirement_id: string;
  /** 0-based, like evidence_line. */
  line: number;
  old: string;
  new: string;
  why: string;
  source: "parity" | "onet_category";
}

/** A line edit sent to POST /api/audits/{id}/edits; `old` must still be the line's text or the API returns 409.
 * Every edit in one call uses the line numbers of the version it was made against. */
export interface ResumeEdit {
  type: "replace_line" | "insert_after_line";
  line: number;
  old: string;
  text: string;
  /** The requirement a Skill Check-in bullet answers; the API needs a saved Yes or Some answer for it. */
  requirement_id?: string;
}

/** "truthguard" removes a skill listed but not shown in a role from its flagged line ("" text deletes the line). */
export type EditSource = "bridge" | "checkin" | "truthguard";

/** An edit that made a version, with what caused it. */
export type VersionChange = ResumeEdit & { source: EditSource };

/** Skill Check-in: the overall gain if a not-met requirement became met with the JD's word (an estimate). */
export interface GapEstimate {
  id: string;
  label: string;
  category: string;
  importance: Importance;
  gain_overall: number;
  category_before: number;
  category_after: number;
}

/** One fix in the lift plan. `gain` is measured on top of every earlier step (not an independent estimate). */
export interface LiftStep {
  id: string;
  label: string;
  category: string;
  importance: Importance;
  /** The requirement's status now. */
  status: AiStatus;
  action: "checkin" | "exact_word" | "add_evidence" | "qualification";
  action_label: string;
  /** Always phrased "If you have …": the plan only points at true facts the resume doesn't show. */
  detail: string;
  gain: number;
  overall_after: number;
}

/** A met requirement with the resume line that proves it (null when the engine kept no usable quote). */
export interface LiftStrength {
  id: string;
  label: string;
  category: string;
  importance: Importance;
  proof: string | null;
  proof_line: number | null;
}

/** metrics.lift. Scores here come from the requirements alone (before Resume health's title and format parts),
 * so the report anchors them on metrics.overall and adds each step's gain. */
export interface LiftPlan {
  start: number;
  /** 85, or the ceiling when that is lower. */
  target: number;
  /** The highest overall the scoring can give: the domain cap or the no-roles cap. */
  ceiling: number;
  projected: number;
  reached: boolean;
  limit: "domain" | "evidence" | "years" | null;
  /** Why the target is below 85, kindly; null when it isn't. */
  note: string | null;
  steps: LiftStep[];
  strengths: LiftStrength[];
}

/** One likely interview question. Talking points are only verified quotes from the resume. */
export interface InterviewQuestion {
  id: string;
  label: string;
  category: string;
  importance: Importance;
  status: AiStatus;
  /** experience: a met must-have; probe: equivalent or partial; gap: a missing must-have (never claimed). */
  type: "experience" | "probe" | "gap";
  question: string;
  talking_points: string[];
  /** Situation, Task, Action, Result prompts; experience questions only. */
  star: { step: "Situation" | "Task" | "Action" | "Result"; prompt: string }[];
  /** An honest answer pattern; probe and gap questions only. */
  answer: string | null;
}

/** metrics.interview: the most important questions (capped), and how many there were in all. */
export interface InterviewPrep {
  questions: InterviewQuestion[];
  total: number;
}

/** Skill Check-in: "Have you done this?" for one requirement. "no" marks a genuine gap, never asked again. */
export interface SkillAnswer {
  requirement_id: string;
  label: string;
  answer: "yes" | "some" | "no";
}

/** Dated jobs and projects in the resume, each from its dated line to the last line of its block. */
export interface ResumeMap {
  roles: { line: number; title: string; end_line: number }[];
  skills_lines: number[];
}

export interface Metrics {
  /** years-of-experience match (engine/experience.py); absent on versions scanned before it existed */
  experience?: import("./experience").ExperienceMatch;
  /** "ai" = Claude scan, "rules" = deterministic dictionary engine. Older versions have no engine field. */
  engine?: "ai" | "semantic" | "rules";
  engine_version: string;
  model?: string;
  must_coverage?: number;
  domain?: DomainFit;
  evidence_rejected?: number;
  ai_error?: string;
  /** Set when Claude checked the lines the local engine was unsure about. */
  second_look?: { checked: number; changed: number; error?: string };
  low_confidence?: boolean;
  overall: number;
  stack_parity: number;
  keyword_exactness: number;
  seniority: number;
  jd_term_count: number;
  matched: JdTerm[];
  implicit: JdTerm[];
  missing: JdTerm[];
  bullets: BulletResult[];
  /** Missing on versions scanned before the evidence map; use viewsOf(). */
  views?: Views;
  /** Ids of requirements the resume meets but whose keywords a plain ATS can't find. */
  wording_risk?: string[];
  /** Local semantic engine only (Truth Guard); missing on other engines and older versions. */
  credibility?: Credibility;
  resume_map?: ResumeMap;
  /** Local semantic engine only; missing on other engines and older versions. */
  bridges?: Bridge[];
  /** Set when a resume with no roles had its overall score capped. */
  evidence_cap?: number | null;
  /** Set when less than half the years the job requires are shown. */
  years_cap?: number | null;
  competencies: Competency[];
  /** Category Scorecard, sorted by weight; missing on versions saved before it. */
  categories?: CategoryScore[];
  /** The Keyword ATS view's parts; missing on versions saved before it and on rule-engine scans. */
  ats?: AtsBreakdown;
  /** Skill Check-in's gain estimates, largest first; missing on versions saved before them. */
  gaps?: GapEstimate[];
  /** Path to 85%: strengths and a greedy, cumulative lift plan. Missing on rule-engine scans and older versions. */
  lift?: LiftPlan;
  /** Interview prep from the evidence map. Missing on rule-engine scans and older versions. */
  interview?: InterviewPrep;
  /** Resume health advice (never part of a score); missing on versions saved before it. */
  health?: ResumeHealth;
  /** Layout checks of the uploaded file, kept on later versions; missing when the resume was pasted. */
  file_check?: FileCheck;
  seniority_signals: SenioritySignal[];
  recommendations: Recommendation[];
  resume_word_count: number;
  duration_ms: number;
}

export interface AuditVersion {
  id: number;
  label: string;
  note: string;
  jd_text: string;
  resume_text: string;
  metrics: Metrics;
  /** The edits that made this version; null for scans and Auto-Merge, missing on older API responses. */
  changes?: VersionChange[] | null;
  created_at: string;
}

export interface VersionSummary {
  label: string;
  overall: number;
  stack_parity: number;
  keyword_exactness: number;
  seniority: number;
  ats_view: number;
  recruiter_view: number;
  missing_count: number;
  created_at: string;
}

export interface AuditSummary {
  id: number;
  title: string;
  owner_id: number;
  owner_name: string;
  created_at: string;
  updated_at: string;
  version_count: number;
  first: VersionSummary;
  latest: VersionSummary;
  /** The Resume builder resume this audit scans, if any. */
  resume_id?: number | null;
}

export interface Audit {
  id: number;
  title: string;
  owner_id: number;
  owner_name: string;
  created_at: string;
  updated_at: string;
  versions: AuditVersion[];
  answers: SkillAnswer[];
  /** The Resume builder resume this audit scans, if any. */
  resume_id?: number | null;
  /** After a report edit: false when the change couldn't be placed in the linked saved resume. Auto-Merge never changes it. */
  resume_updated?: boolean | null;
  /** A rescan that would repeat the latest version says so here instead of making a new version. */
  notice?: string | null;
}

export interface AuditInput {
  title: string;
  jd_text: string;
  resume_text: string;
  /** The resume upload's layout checks, sent back so Resume health can show them. */
  file_check?: FileCheck | null;
  /** The saved Resume builder resume the text came from, so the audit links to it. */
  resume_id?: number | null;
}

/** A requirement the cover letter cites, with the resume line (0-based) quoted as its evidence. */
export interface CoverLetterClaim {
  requirement_id: string;
  label: string;
  status: "met" | "equivalent";
  line: number;
  evidence: string;
}

/** GET /api/audits/{id}/versions/{label}/cover-letter: a draft built only from the version's saved evidence. */
export interface CoverLetter {
  version_label: string;
  role: string;
  text: string;
  word_count: number;
  claims: CoverLetterClaim[];
  /** The partial or equivalent skill the letter is honest about ("ramping up on"), if any. */
  ramping: string | null;
}

/** One live source behind a technology insight. ok is false only when it failed (timed out, throttled); a source
 * that answered with nothing about the technology is ok with a null url. */
export interface TechSource {
  name: string;
  url: string | null;
  ok: boolean;
}

/** Live web facts about one technology (GET /api/tech/insights and /api/tech/lookup). */
export interface TechInsight {
  name: string;
  category: string;
  /** Lines of the user's resume that mention it; 0 for a looked-up technology they don't have. */
  in_resume_lines: number;
  summary: string | null;
  url: string | null;
  thumbnail: string | null;
  popularity: { questions: number } | null;
  /** Stack Overflow tags most often used with it, and those the user's resume also has. */
  related: string[];
  related_in_resume: string[];
  sources: TechSource[];
}

export interface TechInsights {
  /** The resume the technologies came from: the newest audit version or Resume builder resume. Null: none yet. */
  resume_source: { kind: "audit" | "resume"; title: string; updated_at: string } | null;
  technologies: TechInsight[];
  /** When the oldest fact shown was fetched (answers are cached for a day). */
  fetched_at: string;
}

/** GET /api/tech/mine: the technologies Tech Search finds in the user's latest resume, names only (no live facts). */
export interface ResumeTechnologies {
  resume_source: TechInsights["resume_source"];
  /** Most prominent first. */
  technologies: string[];
}

export interface FileText {
  filename: string;
  text: string;
  chars: number;
  /** Null when the file's layout couldn't be inspected. */
  file_check?: FileCheck | null;
}

export type TriageVerdict = "Apply now" | "Tailor first" | "Stretch" | "Skip";

/** One job description triaged against a resume: pasted text, or a saved audit version (the latest without a label). */
export type TriageInput = { jd_text: string; title?: string } & (
  | { resume_text: string }
  | { audit_id: number; version_label?: string }
);

/** POST /api/triage/scan. Nothing is saved on the server. */
export interface TriageResult {
  title: string | null;
  /** years-of-experience summary; absent from older API responses */
  years?: import("./experience").YearsSummary | null;
  verdict: TriageVerdict;
  /** One line naming the rule that decided the verdict. */
  why: string;
  recruiter: number;
  ats: number;
  must_met: number;
  must_total: number;
  domain_fit: DomainFit["fit"];
  missing_must: string[];
  wording_risk_count: number;
  duration_ms: number;
}

// Category Scorecard and Before -> Now (metrics.categories).

/** One scorecard row: requirement labels by status, with the share of the job it carries. */
export interface CategoryScore {
  name: string;
  /** All categories sum to 100. */
  weight_pct: number;
  score: number;
  present: string[];
  partial: string[];
  missing: string[];
  must_missing: string[];
  biggest_gap: boolean;
}

// Resume health (metrics.health): rule-based advice, never part of a score.

export interface HealthCheck {
  id: string;
  /** parse: what an ATS may lose; title: the job's title vs the resume's; bullets: how strong the bullets read. */
  group: "parse" | "title" | "bullets";
  label: string;
  status: "pass" | "warn" | "fail";
  detail: string;
  fix: string;
}

/** Layout checks of an uploaded PDF or DOCX, made at upload (POST /api/files/text). */
export interface FileCheck {
  kind: "pdf" | "docx" | "txt";
  pages: number | null;
  checks: HealthCheck[];
}

export interface ResumeHealth {
  checks: HealthCheck[];
  title_match: { jd_title: string; resume_title: string; status: HealthCheck["status"] };
  bullets: { total: number; with_numbers: number; examples: { line: number; text: string; issue: string }[] };
  /** False when the resume was pasted or is a text file: no layout checks (tables, columns, images) ran. */
  file_checked: boolean;
}

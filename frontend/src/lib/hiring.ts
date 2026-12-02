/** Hiring hub helpers (employer side). Pure functions only, so they are easy to test. */
import type { BadgeTone } from "@/components/ui/primitives";

import type { EmailOut, HiringJob, HiringSuggestion, JobStatus, SuggestedProfile } from "./hiringTypes";
import { blindLabel, displayName } from "./talent";
import type { CandidateStatus } from "./talentTypes";

// ---------- Presentation ----------

/** StatusChip tone per candidate status (pool table, ranked rows, drawer). */
export const CANDIDATE_STATUS_TONE: Record<CandidateStatus, BadgeTone> = {
  new: "neutral",
  applied: "info",
  shortlisted: "primary",
  contacted: "peach",
  interviewing: "butter",
  rejected: "danger",
  hired: "success",
};

// ---------- "My jobs" grid columns ----------

/** Optional columns; role, location, status, JD and actions are always shown. */
export const EXTRA_COLUMNS = [
  { key: "ranked", label: "Ranked" },
  { key: "strong", label: "Strong (80%+)" },
  { key: "best", label: "Best fit" },
  { key: "quality", label: "JD quality" },
  { key: "updated", label: "Updated" },
] as const;

export type ExtraColumn = (typeof EXTRA_COLUMNS)[number]["key"];
export type ColumnPrefs = Record<ExtraColumn, boolean>;

export const DEFAULT_COLUMNS: ColumnPrefs = { ranked: false, strong: false, best: false, quality: false, updated: false };

/** Reads saved prefs, ignoring unknown keys and non-boolean values. */
export function parseColumnPrefs(raw: string | null | undefined): ColumnPrefs {
  const out = { ...DEFAULT_COLUMNS };
  if (!raw) return out;
  try {
    const data: unknown = JSON.parse(raw);
    if (data && typeof data === "object") {
      for (const { key } of EXTRA_COLUMNS) {
        const v = (data as Record<string, unknown>)[key];
        if (typeof v === "boolean") out[key] = v;
      }
    }
  } catch {
    // corrupt value: defaults
  }
  return out;
}

/** The optional columns to render, in their fixed order. */
export const visibleColumns = (prefs: ColumnPrefs) => EXTRA_COLUMNS.filter((c) => prefs[c.key]);

// ---------- Text ----------

const ENTITIES: Record<string, string> = { "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'", "&nbsp;": " " };

/**
 * Plain text from simple rich-text HTML, one line per block like the backend's html_to_text: an opening or closing
 * block tag or <br> starts a new line (Chrome saves "text<div>line 2</div>"), list items get a bullet.
 */
export function htmlToText(html: string): string {
  return html
    .replace(/<\s*li\b[^>]*>/gi, "\n• ")
    .replace(/<\s*\/?\s*(br|p|div|li|h[1-6]|ul|ol)\b[^>]*>/gi, "\n")
    .replace(/<[^>]+>/g, "")
    .replace(/&(amp|lt|gt|quot|#39|nbsp);/g, (m) => ENTITIES[m] ?? m)
    .split("\n")
    .map((line) => line.replace(/[ \t]+/g, " ").trim())
    .filter((line) => line && line !== "•")
    .join("\n");
}

export const wordCount = (text: string) => text.split(/\s+/).filter(Boolean).length;

export function escapeHtml(text: string): string {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

/** Plain text to editor HTML: one paragraph per line, "• " / "- " lines become a bullet list. */
export function textToHtml(text: string): string {
  const out: string[] = [];
  let list: string[] = [];
  const flush = () => {
    if (list.length) out.push(`<ul>${list.map((l) => `<li>${escapeHtml(l)}</li>`).join("")}</ul>`);
    list = [];
  };
  for (const raw of text.replace(/\r\n?/g, "\n").split("\n")) {
    const line = raw.trim();
    const bullet = /^([•\-*·])\s+(.*)$/.exec(line);
    if (bullet) {
      list.push(bullet[2] ?? "");
      continue;
    }
    flush();
    if (line) out.push(`<p>${escapeHtml(line)}</p>`);
  }
  flush();
  return out.join("");
}

/** First `max` characters of the JD for the grid, and whether there is more. */
export function jdPreview(text: string, max = 100): { text: string; more: boolean } {
  const flat = text.replace(/\s+/g, " ").trim();
  return flat.length > max ? { text: flat.slice(0, max).trimEnd(), more: true } : { text: flat, more: false };
}

// ---------- Jobs ----------

/** Today as YYYY-MM-DD (local), for comparing with expiry dates. */
const todayIso = (now: Date) => isoDateIn(0, now);

/** A job past its expiry date that isn't Completed. */
export const isExpired = (job: Pick<HiringJob, "status" | "expiry_date">, now = new Date()) =>
  job.status !== "Completed" && !!job.expiry_date && job.expiry_date < todayIso(now);

/** The status to show: "Expired" once the expiry date has passed, else the saved status. */
export const jobStatusLabel = (job: Pick<HiringJob, "status" | "expiry_date">, now = new Date()): JobStatus | "Expired" =>
  isExpired(job, now) ? "Expired" : job.status;

/** Completed or expired jobs don't send outreach email. */
export const canEmail = (job: Pick<HiringJob, "status" | "expiry_date">, now = new Date()) => job.status !== "Completed" && !isExpired(job, now);

/** Toast after "Enhance with AI": says AI only when Claude did the rewrite. */
export const enhancedMessage = (mode: "claude" | "rules") =>
  mode === "claude"
    ? "JD enhanced with AI: clear sections, must-haves split from nice-to-haves, biased wording removed. Review it before posting."
    : "AI isn't available, so the JD was restructured by rules: clear sections, must-haves split from nice-to-haves, biased wording removed. Review it before posting.";

/** Toast after saving a job, by the status it was saved with. */
export function savedJobMessage(job: Pick<HiringJob, "role" | "status" | "expiry_date">, now = new Date()): string {
  if (isExpired(job, now)) return `Saved "${job.role}". Its expiry date has passed, so it shows as Expired`;
  if (job.status === "Draft") return `Saved "${job.role}" as a draft`;
  if (job.status === "Completed") return `Saved "${job.role}" as Completed`;
  return `Saved "${job.role}" (${job.status})`;
}

/** The posting line on the Hiring dashboard: applicants from Job openings, or that seekers can't see the job. */
export const postingNote = (job: Pick<HiringJob, "posted" | "applicants">) =>
  job.posted ? `${job.applicants} applicant${job.applicants === 1 ? "" : "s"}` : "Not posted to job seekers";

export const jobLocation = (country: string, city?: string | null) => (city?.trim() ? `${city.trim()}, ${country}` : country);

export interface HiringStats {
  openJobs: number;
  /** sum over jobs of 80%+ profiles at each job's last Suggested profiles run (one person can count per job); null before any run */
  strongFits: number | null;
}

/** Open jobs = not Completed and not expired. */
export function hiringStats(jobs: Pick<HiringJob, "status" | "expiry_date" | "strong">[], now = new Date()): HiringStats {
  const scored = jobs.filter((j) => j.strong !== null);
  return {
    openJobs: jobs.filter((j) => j.status !== "Completed" && !isExpired(j, now)).length,
    strongFits: scored.length ? scored.reduce((n, j) => n + (j.strong ?? 0), 0) : null,
  };
}

// ---------- Suggested profiles ----------

/** Suggestions "Apply fix" can change: the server has no fix for the others. */
export const fixable = (suggestions: HiringSuggestion[]) => suggestions.filter((s) => s.fixes.length > 0);

/** Blind mode, like Talent Match and the pool: a name shows once the person was contacted for this job. */
export function profileName(p: Pick<SuggestedProfile, "key" | "source" | "name" | "contacted">, blind: boolean): string {
  const id = Number(p.key.split(":")[1]) || 0;
  if (p.source === "platform" && blind && !p.contacted) return `TechParity ${blindLabel(id)}`;
  return displayName({ id, name: p.name, status: p.contacted ? "contacted" : "new" }, blind);
}

/** The note shown when SMTP isn't configured, on the Email tab and after sending. */
export const LOG_MODE_NOTE = "SMTP isn't set up, so the email was written to the server log only";

export function emailResultMessage(name: string, out: Pick<EmailOut, "mode">): string {
  return out.mode === "log" ? `${LOG_MODE_NOTE}. ${name} is in your candidate pool.` : `Email sent to ${name} · ${name} is in your candidate pool.`;
}

// ---------- Outreach email ----------

export const EMAIL_PLACEHOLDERS = ["{first_name}", "{candidate}", "{role}", "{company}", "{location}", "{matched_skills}", "{from_name}"];

export const DEFAULT_EMAIL_BODY = `Hi {first_name},

I came across your profile and was impressed by your experience with {matched_skills}. We're hiring a {role} at {company} in {location}, and I think you could be a great fit.

Would you be open to a short call this week?

Best regards,
{from_name}
{company}`;

export const firstName = (name: string) => name.trim().split(/\s+/)[0] ?? "";

/** "a, b and c" */
export function joinList(items: string[]): string {
  if (items.length <= 1) return items[0] ?? "";
  return `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;
}

/** Skills named in {matched_skills}: short names only, never whole requirement lines (same rule as the server). */
const EMAIL_SKILL_WORDS = 3;

export interface EmailVars {
  candidate: string;
  role: string;
  company: string;
  location: string;
  matched: string[];
  from_name: string;
}

/** Fills the outreach placeholders the same way the server does (for the preview). Unknown placeholders stay. */
export function fillTemplate(template: string, v: EmailVars): string {
  const map: Record<string, string> = {
    first_name: firstName(v.candidate) || "there",
    candidate: v.candidate,
    role: v.role,
    company: v.company,
    location: v.location,
    matched_skills: joinList(v.matched.filter((s) => s.split(/\s+/).length <= EMAIL_SKILL_WORDS).slice(0, 3)) || v.role,
    from_name: v.from_name,
  };
  return template.replace(/\{(\w+)\}/g, (m, key: string) => (key in map ? (map[key] as string) : m));
}

// ---------- Form data ----------

export const COUNTRIES = [
  "India",
  "Singapore",
  "United States",
  "United Kingdom",
  "United Arab Emirates",
  "Australia",
  "Canada",
  "Germany",
  "Malaysia",
  "Netherlands",
  "Ireland",
  "France",
  "Saudi Arabia",
  "Qatar",
  "New Zealand",
  "Japan",
  "Philippines",
  "Switzerland",
  "Remote (anywhere)",
];

export const SAMPLE_JOB = {
  role: "Senior .NET Developer",
  client: "Northwind Fintech",
  country: "India",
  city: "Chennai",
  status: "Open" as JobStatus,
  years: "6",
  skills: "C#, ASP.NET Core, Azure",
  jd_html:
    "<p><b>About us</b></p><p>We're a fast-growing fintech.</p><p><b>Responsibilities</b></p><p>Responsible for building APIs in .NET.</p>" +
    "<p>Responsible for code reviews.</p><p><b>Requirements</b></p><p>Rockstar developer who can work under pressure.</p>" +
    "<p>Must have 6 years of C#, .NET 8, ASP.NET Core, SQL Server, Azure.</p><p>Nice to have: Docker, Kubernetes, React.</p>",
};

/** A date `days` from `now` as YYYY-MM-DD (local). */
export function isoDateIn(days: number, now = new Date()): string {
  const d = new Date(now.getFullYear(), now.getMonth(), now.getDate() + days);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** Escapes a term for use inside a RegExp. */
export const escapeRegExp = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Splits text into plain and keyword parts (case-insensitive, longest keywords first) for highlighting. */
export function highlightParts(text: string, keywords: string[]): { text: string; hit: boolean }[] {
  const terms = [...new Set(keywords.map((k) => k.trim()).filter(Boolean))].sort((a, b) => b.length - a.length);
  if (!terms.length) return [{ text, hit: false }];
  const re = new RegExp(`(${terms.map(escapeRegExp).join("|")})`, "gi");
  const parts: { text: string; hit: boolean }[] = [];
  let last = 0;
  for (const m of text.matchAll(re)) {
    const at = m.index ?? 0;
    if (at > last) parts.push({ text: text.slice(last, at), hit: false });
    parts.push({ text: m[0], hit: true });
    last = at + m[0].length;
  }
  if (last < text.length) parts.push({ text: text.slice(last), hit: false });
  return parts;
}

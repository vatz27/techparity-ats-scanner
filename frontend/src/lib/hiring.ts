/** Hiring hub helpers (employer side). Pure functions only, so they are easy to test. */
import type { HiringJob, JobStatus, Severity } from "./hiringTypes";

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

/** Plain text from simple rich-text HTML: block ends and <br> become new lines, list items get a bullet. */
export function htmlToText(html: string): string {
  return html
    .replace(/<\s*br\s*\/?>/gi, "\n")
    .replace(/<\s*li[^>]*>/gi, "• ")
    .replace(/<\/\s*(p|div|li|h[1-6]|ul|ol)\s*>/gi, "\n")
    .replace(/<[^>]+>/g, "")
    .replace(/&(amp|lt|gt|quot|#39|nbsp);/g, (m) => ENTITIES[m] ?? m)
    .replace(/[ \t]+\n/g, "\n")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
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

export const STATUS_TONE: Record<JobStatus, "neutral" | "good" | "indigo" | "fair"> = {
  Draft: "neutral",
  Open: "good",
  "In Progress": "indigo",
  Completed: "neutral",
};

export const SEVERITY_LABEL: Record<Severity, string> = { high: "High", med: "Medium", low: "Low" };
export const SEVERITY_TONE: Record<Severity, "poor" | "fair" | "neutral"> = { high: "poor", med: "fair", low: "neutral" };
export const SEVERITY_BORDER: Record<Severity, string> = { high: "border-l-rose-500", med: "border-l-amber-500", low: "border-l-slate-500" };

export const jobLocation = (country: string, city?: string | null) => (city?.trim() ? `${city.trim()}, ${country}` : country);

export interface HiringStats {
  openJobs: number;
  strong: number;
}

/** Open jobs = anything not Completed; strong = sum of 80%+ profiles across jobs. */
export function hiringStats(jobs: Pick<HiringJob, "status" | "strong">[]): HiringStats {
  return {
    openJobs: jobs.filter((j) => j.status !== "Completed").length,
    strong: jobs.reduce((n, j) => n + (j.strong || 0), 0),
  };
}

export const qualityTone = (q: number): "good" | "fair" | "poor" => (q >= 75 ? "good" : q >= 50 ? "fair" : "poor");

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
    first_name: firstName(v.candidate),
    candidate: v.candidate,
    role: v.role,
    company: v.company,
    location: v.location,
    matched_skills: joinList(v.matched.slice(0, 3)),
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

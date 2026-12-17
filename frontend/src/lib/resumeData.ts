// Resume data helpers: blank and sample content, plain-text rendering and the local completeness / ATS checks.
// Ported from Profiletemplate (web/app/lib/resume.ts and api/app/engine/python_engine.py).

import { atsResumeBlocks } from "./export";
import type { AtsReport, Experience, ImproveKind, ImproveOut, Project, ResumeData } from "./resumeTypes";

export const DOMAINS = [
  "Technology",
  "Engineering",
  "Finance",
  "Healthcare",
  "Creative & Design",
  "Sales & Marketing",
  "HR & Operations",
  "Academic",
  "Legal & Consulting",
  "Education",
] as const;
export const LEVELS = ["Fresher", "Experienced", "Manager", "Director & Executive"] as const;

/** Career levels are stored as one string, "Experienced, Manager" when several are picked. */
export const levelsOf = (level: string | null | undefined): string[] =>
  (level ?? "")
    .split(",")
    .map((x) => x.trim())
    .filter((x): x is string => (LEVELS as readonly string[]).includes(x));

/** The most senior picked level ("" when none): what matching and template picks use. */
export const primaryLevel = (level: string | null | undefined): string => {
  const picked = levelsOf(level);
  return [...LEVELS].reverse().find((l) => picked.includes(l)) ?? "";
};

export const isFresher = (d: { level: string }) => levelsOf(d.level).includes("Fresher");

export const BUILDER_STEPS = [
  "Personal info",
  "Summary",
  "Experience",
  "Education",
  "Skills",
  "Projects",
  "Certs & languages",
  "Review & done",
] as const;

/** Plain text from the small rich-text subset (b/i/u/lists) imported resumes may contain. */
export function stripTags(html: string | null | undefined): string {
  if (!html) return "";
  if (!/[<&]/.test(html)) return html;
  return html
    .replace(/<\s*(br|\/li|\/p|\/div)\s*\/?>/gi, " ")
    .replace(/<[^>]*>/g, "")
    .replace(/&nbsp;/g, " ")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&amp;/g, "&")
    .replace(/[ \t]{2,}/g, " ")
    .trim();
}

export const isBlank = (text: string | null | undefined) => !stripTags(text ?? "").trim();

const INLINE_TAG = /<\/?(b|strong|i|em|u)>/gi;
/** Tags removed and entities decoded, spacing kept (stripTags trims, which would glue "<b>X</b> by" together). */
const untag = (s: string) =>
  s
    .replace(/<[^>]*>/g, "")
    .replace(/&nbsp;/g, " ")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&amp;/g, "&");
const escapeText = (s: string) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c] ?? c);

/**
 * A line from the editor as safe HTML: bold, italic and underline kept (balanced), everything else as text. Works
 * without a DOM, so the print view (rendered to a string) shows the same as the screen.
 */
export function inlineHtml(text: string | null | undefined): string {
  const src = String(text ?? "").replace(/<\s*(br|\/li|\/p|\/div)\s*\/?>/gi, " ");
  const open: string[] = [];
  let out = "";
  let at = 0;
  for (const m of src.matchAll(INLINE_TAG)) {
    out += escapeText(untag(src.slice(at, m.index)));
    at = m.index + m[0].length;
    const tag = m[1]!.toLowerCase();
    if (!m[0].startsWith("</")) {
      open.push(tag);
      out += `<${tag}>`;
    } else if (open.includes(tag)) {
      while (open.length) {
        const top = open.pop()!;
        out += `</${top}>`;
        if (top === tag) break;
      }
    }
  }
  out += escapeText(untag(src.slice(at)));
  while (open.length) out += `</${open.pop()}>`;
  return out.replace(/\s{2,}/g, " ").trim();
}

/** A list field as its stored lines, formatting kept: non-empty by their text. */
export const richLines = (value: unknown): string[] =>
  (Array.isArray(value) ? value : typeof value === "string" ? value.split("\n") : [])
    .map((x) => String(x ?? "").trim())
    .filter((x) => stripTags(x).trim());

/** A list (or newline-separated string) as trimmed, non-empty plain lines. */
export const lines = (value: unknown): string[] =>
  (Array.isArray(value) ? value : typeof value === "string" ? value.split("\n") : [])
    .map((x) => stripTags(String(x ?? "")).trim())
    .filter(Boolean);

/** Comma- or newline-separated text as a de-duplicated list. */
export function splitList(text: string): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const raw of text.split(/[,\n]/)) {
    const item = raw.trim();
    if (item && !seen.has(item.toLowerCase())) {
      seen.add(item.toLowerCase());
      out.push(item);
    }
  }
  return out;
}

export function uniqueMerge(base: string[], extra: string[]): string[] {
  return splitList([...base, ...extra].join("\n"));
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "2020-04" -> "Apr 2020"; "2020" stays "2020". */
export function ym(value?: string): string {
  if (!value) return "";
  const [y, m] = value.split("-");
  return m ? `${MONTHS[Number(m) - 1] ?? ""} ${y}`.trim() : (y ?? "");
}

export function range(e: { start?: string; end?: string; current?: boolean }): string {
  const end = e.current || /present/i.test(e.end ?? "") ? "Present" : ym(e.end);
  return `${ym(e.start)}${e.start && end ? " – " : ""}${end}`;
}

/** Recruiters scan a skills list in seconds; past this many, the strong ones get lost. */
export const MAX_SKILLS = 15;

export const blankExperience = (): Experience => ({ role: "", company: "", location: "", start: "", end: "", current: false, bullets: [] });
export const blankEducation = () => ({ degree: "", school: "", start: "", end: "", score: "" });
export const blankProject = (): Project => ({
  name: "",
  org: "",
  link: "",
  desc: "",
  role: "",
  start: "",
  end: "",
  current: false,
  responsibilities: [],
  skills: [],
});
export const blankCertification = () => ({ name: "", issuer: "", year: "" });

export function blankData(personal: Partial<ResumeData["personal"]> = {}): ResumeData {
  return {
    domain: "Technology",
    level: "",
    personal: { name: "", headline: "", email: "", phone: "", location: "", website: "", linkedin: "", github: "", ...personal },
    summary: "",
    experience: [],
    education: [],
    skills: [],
    projects: [],
    certifications: [],
    languages: [],
    achievements: [],
    skillRatings: {},
    showSkillRatings: false,
  };
}

const str = (v: unknown) => (typeof v === "string" ? v : v === null || v === undefined ? "" : String(v));
const arr = <T>(v: unknown): T[] => (Array.isArray(v) ? (v as T[]) : []);

/** Fills every missing field, so data from the API or an import is always safe to render and edit. */
export function normalize(input: Partial<ResumeData> | null | undefined): ResumeData {
  const d = (input ?? {}) as Partial<ResumeData> & Record<string, unknown>;
  const base = blankData();
  const p = (d.personal ?? {}) as Partial<ResumeData["personal"]>;
  return {
    domain: str(d.domain) || base.domain,
    level: str(d.level),
    personal: {
      name: str(p.name),
      headline: str(p.headline),
      email: str(p.email),
      phone: str(p.phone),
      location: str(p.location),
      website: str(p.website),
      linkedin: str(p.linkedin),
      github: str(p.github),
    },
    summary: str(d.summary),
    experience: arr<Partial<Experience>>(d.experience).map((e) => ({
      ...blankExperience(),
      role: str(e.role),
      company: str(e.company),
      location: str(e.location),
      start: str(e.start),
      end: str(e.end),
      current: !!e.current,
      bullets: richLines(e.bullets),
    })),
    education: arr<Partial<ReturnType<typeof blankEducation>>>(d.education).map((e) => ({
      degree: str(e.degree),
      school: str(e.school),
      start: str(e.start),
      end: str(e.end),
      score: str(e.score),
    })),
    skills: lines(d.skills),
    moreSkills: lines(d.moreSkills),
    projects: arr<Partial<Project>>(d.projects).map((x) => ({
      ...blankProject(),
      name: str(x.name),
      org: str(x.org),
      link: str(x.link),
      desc: str(x.desc),
      role: str(x.role),
      start: str(x.start),
      end: str(x.end),
      current: !!x.current,
      responsibilities: richLines(x.responsibilities),
      skills: lines(x.skills),
    })),
    certifications: arr<Partial<ReturnType<typeof blankCertification>>>(d.certifications).map((c) => ({
      name: str(c.name),
      issuer: str(c.issuer),
      year: str(c.year),
    })),
    languages: lines(d.languages),
    achievements: richLines(d.achievements),
    skillRatings: d.skillRatings && typeof d.skillRatings === "object" ? d.skillRatings : {},
    showSkillRatings: !!d.showSkillRatings,
  };
}

/** The existing Skora sample (lib/samples.ts) as structured resume data. */
export function sampleData(): ResumeData {
  return normalize({
    domain: "Technology",
    level: "Experienced",
    personal: {
      name: "Priya Raman",
      headline: "Senior Build & Release Engineer",
      email: "priya.raman@example.com",
      phone: "+91 98765 43210",
      location: "Bengaluru, India",
      website: "",
      linkedin: "linkedin.com/in/priya-raman-example",
      github: "",
    },
    summary:
      "Build and release engineer with 10 years in CI/CD, cloud migration and platform operations. Runs Jenkins and OpenShift for 40 services, led a team of 4 and owns a 99.95% uptime SLA. Moving into DevOps leadership on AWS and Kubernetes.",
    experience: [
      {
        role: "Build & Release Lead",
        company: "Fabrikam Retail",
        location: "Bengaluru",
        start: "2020",
        end: "",
        current: true,
        bullets: [
          "Maintained Jenkins pipelines for 40 services across 3 enviroments",
          "Led the Azure migration, cutting hosting costs by 35%",
          "Ran containers on OpenShift, provisioned with ARM templates",
          "Worked on Python tooling for release automation",
          "Led a team of 4 engineers and owned a 99.95% uptime SLA",
        ],
      },
      {
        role: "Systems Engineer",
        company: "Litware",
        location: "Chennai",
        start: "2016",
        end: "2020",
        current: false,
        bullets: ["Responsible for Active Directory and Splunk for 2,000 users", "Helped with patching of Windows servers"],
      },
    ],
    education: [{ degree: "B.E. Computer Science", school: "Anna University", start: "2012", end: "2016", score: "8.1 CGPA" }],
    skills: ["Jenkins", "Azure DevOps", "OpenShift", "Python", "PowerShell", "Splunk"],
    certifications: [{ name: "Microsoft Certified: Azure Administrator", issuer: "Microsoft", year: "2022" }],
    languages: ["English", "Tamil"],
  });
}

/**
 * A phone number worth printing: at least 7 digits and not a year range ("2014 - 2019"), which older imports could
 * save as the phone.
 */
export function printablePhone(phone: string | null | undefined): string {
  const p = (phone ?? "").trim();
  if (/^(19|20)\d{2}\s*[-–]\s*((19|20)\d{2}|present|now)$/i.test(p)) return "";
  return (p.match(/\d/g)?.length ?? 0) >= 7 ? p : "";
}

/** "[X%]", "[metric]", "[N users]": blanks the writing help leaves for the person's own numbers. */
const PLACEHOLDER = /\[[^\]\n]{1,40}\]/g;

/** How many [placeholders] are still in the text a recruiter reads (summary, job and project lines, achievements). */
export function countPlaceholders(d: ResumeData): number {
  const texts = [
    stripTags(d.summary ?? ""),
    ...d.experience.flatMap((e) => lines(e.bullets)),
    ...d.projects.flatMap((x) => [stripTags(x.desc ?? ""), ...lines(x.responsibilities)]),
    ...lines(d.achievements),
  ];
  return texts.reduce((n, t) => n + (t.match(PLACEHOLDER)?.length ?? 0), 0);
}

/**
 * What a recruiter expects on a resume that this one is missing, in reading order. Checked before "Download PDF",
 * so a resume isn't printed without a way to contact the person or a summary at the top.
 */
export function resumeGaps(d: ResumeData): string[] {
  const out: string[] = [];
  const P = d.personal;
  const placeholders = countPlaceholders(d);
  if (placeholders > 0)
    out.push(`${placeholders} ${placeholders === 1 ? "placeholder" : "placeholders"} to fill in, such as [X%] or [metric]: replace each with your real number`);
  if (!(P.email ?? "").trim() && !printablePhone(P.phone)) out.push("Contact details: an email or a phone number");
  if (isBlank(d.summary)) out.push("A 2–3 line summary at the top");
  if (!d.experience.some((e) => lines(e.bullets).length > 0)) out.push("Achievements under your jobs");
  if (!d.education.some((e) => e.degree || e.school)) out.push("Education");
  if (!lines(d.skills).length) out.push("Skills");
  return out;
}

/** Default resume title: "Name – Headline" (or "– Resume"). */
export function defaultTitle(d: ResumeData, fallbackName = ""): string {
  const name = d.personal.name.trim() || fallbackName.trim() || "My";
  return `${name} – ${d.personal.headline.trim() || "Resume"}`;
}

/** A resume's title once its content is `next`: a name given automatically (from `was`, or the sample's) follows the new
 * person, one the user typed stays. */
export function namedFor(title: string, was: ResumeData | null, next: ResumeData, fallbackName = ""): string {
  const auto = !title || title === defaultTitle(sampleData()) || (was !== null && title === defaultTitle(was, fallbackName));
  return auto && title ? defaultTitle(next, fallbackName) : title;
}

/** The resume as plain text, one line per item: what New Audit and the scanner read. */
export function toPlainText(d: ResumeData): string {
  const p = d.personal;
  const out: string[] = [];
  const push = (...xs: string[]) => out.push(...xs);
  if (p.name.trim()) push(p.name.trim());
  if (p.headline.trim()) push(p.headline.trim());
  const contact = [p.email, p.phone, p.location, p.linkedin, p.github, p.website].map((x) => x.trim()).filter(Boolean);
  if (contact.length) push(contact.join(" · "));

  const section = (title: string, body: string[]) => {
    if (!body.length) return;
    if (out.length) push("");
    push(title, ...body);
  };

  if (!isBlank(d.summary)) section("SUMMARY", [stripTags(d.summary)]);

  // A role with bullets or dates but no title or company (a half-parsed import) still reaches the scan.
  const exp = d.experience.filter((e) => e.role.trim() || e.company.trim() || lines(e.bullets).length || range(e));
  section(
    "EXPERIENCE",
    exp.flatMap((e, i) => {
      const dates = range(e).replace(" – ", " - ");
      const name = [e.role.trim(), e.company.trim()].filter(Boolean).join(", ");
      const head = name && dates ? `${name} (${dates})` : name || dates;
      const block = [...(head ? [head] : []), ...(e.location.trim() ? [e.location.trim()] : []), ...lines(e.bullets).map((b) => `• ${b}`)];
      return i < exp.length - 1 ? [...block, ""] : block;
    }),
  );

  const edu = d.education.filter((e) => e.degree.trim() || e.school.trim());
  section(
    "EDUCATION",
    edu.map((e) => {
      const years = [ym(e.start), ym(e.end)].filter(Boolean).join(" - ");
      return [e.degree.trim(), e.school.trim()].filter(Boolean).join(", ") + (years ? ` (${years})` : "") + (e.score ? ` · ${e.score}` : "");
    }),
  );

  const skills = lines(d.skills);
  if (skills.length) {
    if (out.length) push("");
    push(`SKILLS: ${skills.join(", ")}`);
  }

  const projects = d.projects.filter((x) => x.name.trim());
  section(
    "PROJECTS",
    projects.flatMap((x) => [
      [x.name.trim(), (x.org ?? "").trim(), x.role.trim()].filter(Boolean).join(" – ") +
        (x.link ? ` (${x.link})` : "") +
        (range(x) ? ` (${range(x).replace(" – ", " - ")})` : ""),
      ...(isBlank(x.desc) ? [] : [stripTags(x.desc)]),
      ...lines(x.responsibilities).map((b) => `• ${b}`),
      ...(lines(x.skills).length ? [`Skills used: ${lines(x.skills).join(", ")}`] : []),
    ]),
  );

  section(
    "CERTIFICATIONS",
    d.certifications.filter((c) => c.name.trim()).map((c) => c.name.trim() + ([c.issuer, c.year].some(Boolean) ? ` (${[c.issuer, c.year].filter(Boolean).join(", ")})` : "")),
  );

  const langs = lines(d.languages);
  if (langs.length) {
    if (out.length) push("");
    push(`LANGUAGES: ${langs.join(", ")}`);
  }
  section("ACHIEVEMENTS", lines(d.achievements).map((a) => `• ${a}`));
  return out.join("\n");
}

/** Share (0-100) of the ten resume parts that are filled in. Same rule as the backend's completeness. */
export function completeness(d: ResumeData): number {
  const p = d.personal;
  const parts = [
    p.name.trim(),
    p.email.trim(),
    p.phone.trim(),
    p.headline.trim(),
    stripTags(d.summary).trim(),
    d.experience.length || (isFresher(d) && d.projects.length),
    d.education.length,
    lines(d.skills).length >= 5,
    d.projects.length || d.certifications.length,
    lines(d.languages).length,
  ];
  return Math.round((parts.filter(Boolean).length / parts.length) * 100);
}

/** Whether a builder step has the minimum it needs (drives the green dots in the step list). */
export function stepDone(d: ResumeData, step: number): boolean {
  const p = d.personal;
  switch (step) {
    case 0:
      return !!(p.name.trim() && p.email.trim() && p.phone.trim() && p.location.trim());
    case 1:
      return wordCount(d.summary) >= 35;
    case 2:
      return d.experience.some((e) => (e.role.trim() || e.company.trim()) && lines(e.bullets).length > 0);
    case 3:
      return d.education.some((e) => e.degree.trim() || e.school.trim());
    case 4:
      return lines(d.skills).length >= 5;
    case 5:
      return d.projects.some((x) => x.name.trim());
    case 6:
      return d.certifications.some((c) => c.name.trim()) || lines(d.languages).length > 0;
    default:
      return false;
  }
}

export const wordCount = (text: string) => stripTags(text).split(/\s+/).filter(Boolean).length;

const TYPOS = new Set([
  "experiance",
  "managment",
  "developement",
  "recieve",
  "acheive",
  "acheived",
  "sucessfully",
  "succesful",
  "teh",
  "responsiblity",
  "seperate",
  "occured",
  "enviroment",
  "enviroments",
  "comunication",
  "knowlege",
  "proffesional",
  "buisness",
  "begining",
  "accomodate",
  "maintainance",
]);

const STRONG_VERBS = new Set(
  (
    "achieved architected automated built championed contributed created cut delivered designed developed directed drove engineered " +
    "established expanded generated grew implemented improved increased introduced launched led managed mentored negotiated optimized " +
    "optimised orchestrated owned pioneered reduced redesigned scaled secured spearheaded streamlined trained transformed won accelerated " +
    "boosted coordinated conducted analyzed analysed authored published taught supervised resolved closed migrated modernised modernized " +
    "integrated deployed configured administered partnered upgraded refactored standardised standardized enabled replaced tested wrote " +
    "maintained supported collaborated documented provided planned organised organized prepared handled"
  ).split(" "),
);

const firstWord = (text: string) => (text.match(/[A-Za-z']+/)?.[0] ?? "").toLowerCase();

// Mirrors backend/app/studio/readiness.py: weak -ed openers, irregular action verbs, label lines and [placeholders].
const WEAK_PAST = new Set(["worked", "helped", "involved", "tasked", "participated", "assisted", "needed", "required"]);
const STRONG_IRREGULAR = new Set("built led ran drove grew won wrote cut set sold taught brought troubleshot".split(" "));
const LABEL_LINE = /^(client|project( name)?|domain|environment|tech(nologies| stack)?|tools|team size|role|duration)\s*:|:\s*$|\s\|\s/i;

/** Starts with an action verb: a listed one, an irregular past tense, or any -ed verb that isn't a weak one. */
export function isStrong(bullet: string): boolean {
  const w = firstWord(bullet);
  return STRONG_VERBS.has(w) || STRONG_IRREGULAR.has(w) || (w.length >= 5 && w.endsWith("ed") && !WEAK_PAST.has(w));
}

/** A role's bullets without label lines such as "Client: Acme". */
export const achievementLines = (e: Experience): string[] => lines(e.bullets).filter((b) => !LABEL_LINE.test(b));

/** Words in the resume's prose that are common misspellings. */
export function typos(d: ResumeData): string[] {
  const texts = [
    d.summary,
    ...d.experience.flatMap((e) => [e.role, e.company, ...e.bullets]),
    ...d.projects.flatMap((x) => [x.name, x.desc, x.role, ...x.responsibilities]),
    ...d.achievements,
  ];
  return texts.flatMap((t) => (stripTags(t).match(/[A-Za-z']+/g) ?? []).filter((w) => TYPOS.has(w.toLowerCase())));
}

/**
 * ATS readiness of the resume itself (no job description), the same ten weighted checks as the backend's analyze.
 * Used while the API answer is on its way, or when it can't be reached.
 */
export function localAts(d: ResumeData): AtsReport {
  const p = d.personal;
  const bullets = d.experience.flatMap(achievementLines);
  const quantified = bullets.filter((b) => /\d/.test(b) || /\[[^\]\n]{1,40}\]/.test(b));
  const blanks = bullets.reduce((n, b) => n + (b.match(PLACEHOLDER)?.length ?? 0), 0);
  const toFill = blanks ? `: fill in the ${blanks} [placeholder${blanks === 1 ? "" : "s"}] with your real numbers` : "";
  const strong = bullets.filter(isStrong);
  const words = wordCount(d.summary);
  const skills = lines(d.skills);
  const found = typos(d);
  const fresher = isFresher(d);
  const checks: [string, boolean, number, string][] = [
    ["contact", [p.name, p.email, p.phone, p.location].every((x) => x.trim()), 10, "Contact details complete (name, email, phone, location)"],
    ["linkedin", !!p.linkedin.trim(), 5, "LinkedIn URL included"],
    ["summary", words >= 35 && words <= 110, 12, `Summary is 35–110 words (now ${words})`],
    ["experience", d.experience.length > 0 || (fresher && d.projects.length > 0), 12, "At least one work experience (or projects for freshers)"],
    ["bullets_count", d.experience.length > 0 && d.experience.every((e) => achievementLines(e).length >= 3), 10, "Every role has 3+ bullet points"],
    ["quantified", bullets.length > 0 && quantified.length / bullets.length >= 0.6, 14, `60%+ bullets show measurable impact (${quantified.length}/${bullets.length})${toFill}`],
    ["verbs", bullets.length > 0 && strong.length === bullets.length, 12, `Bullets start with strong action verbs (${strong.length}/${bullets.length})`],
    ["spelling", found.length === 0, 10, found.length ? `${found.length} spelling issue${found.length === 1 ? "" : "s"} found` : "No spelling issues found"],
    ["skills", skills.length >= 8, 8, `8+ relevant skills listed (now ${skills.length})`],
    ["education", d.education.length > 0, 7, "Education included"],
  ];
  const score = checks.reduce((sum, [, ok, w]) => sum + (ok ? w : 0), 0);
  return {
    score,
    grade: readinessGrade(score),
    checks: checks.map(([id, ok, weight, label]) => ({ id, ok, weight, label })),
    stats: { bullets: bullets.length, quantified: quantified.length, strong: strong.length, typos: found, summary_words: words, skills: skills.length },
  };
}

export function readinessGrade(score: number): string {
  return score >= 80 ? "Strong — ready to send" : score >= 60 ? "Good — a few fixes will help" : "Needs work — apply the suggestions";
}

export function readinessColor(score: number): string {
  return score >= 80 ? "#34d399" : score >= 60 ? "#fbbf24" : "#fb7185";
}

export interface ImproveDiff {
  title: string;
  before: string[];
  after: string[];
  /** The resume with the suggestion applied. */
  next: ResumeData;
}

const asLines = (v: unknown): string[] => (typeof v === "string" ? [stripTags(v)].filter(Boolean) : lines(v));
const isResume = (v: unknown): v is Partial<ResumeData> => !!v && typeof v === "object" && !Array.isArray(v);
const allBullets = (d: ResumeData) => d.experience.flatMap((e) => lines(e.bullets));

/**
 * Turns an /ai/improve answer into a before/after diff and the resume it would produce.
 * `after` is a string (summary), a list (bullets, skills) or a whole resume (fix_all); unknown shapes give null.
 */
export function applyImprove(kind: ImproveKind, data: ResumeData, out: ImproveOut, index?: number): ImproveDiff | null {
  if (kind === "summary") {
    const after = typeof out.after === "string" ? out.after : isResume(out.after) ? str(out.after.summary) : "";
    if (!after.trim() || stripTags(after).trim() === stripTags(data.summary).trim()) return null;
    return { title: "Professional summary", before: asLines(data.summary), after: [stripTags(after)], next: { ...data, summary: after } };
  }
  if (kind === "skills") {
    const extra = isResume(out.after) ? lines(out.after.skills) : asLines(out.after);
    const next = uniqueMerge(data.skills, extra).slice(0, Math.max(MAX_SKILLS, data.skills.length));
    if (next.length === data.skills.length) return null;
    return { title: "Suggested skills (keep only the ones you have)", before: lines(data.skills), after: next, next: { ...data, skills: next } };
  }
  if (kind === "bullets" && index !== undefined && data.experience[index]) {
    const target = data.experience[index] as Experience;
    const after = isResume(out.after) ? lines(normalize(out.after).experience[index]?.bullets) : asLines(out.after);
    if (!after.length) return null;
    const experience = data.experience.map((e, i) => (i === index ? { ...e, bullets: after } : e));
    return { title: `Improve bullets · ${target.role || target.company || "this role"}`, before: lines(target.bullets), after, next: { ...data, experience } };
  }
  // fix_all (and "bullets" for every role): a whole resume, or every bullet in order.
  let next: ResumeData;
  if (isResume(out.after)) {
    const fixed = normalize({ ...data, ...out.after, personal: { ...data.personal, ...(out.after.personal ?? {}) } });
    next = fixed;
  } else {
    const flat = asLines(out.after);
    if (!flat.length) return null;
    let k = 0;
    next = {
      ...data,
      experience: data.experience.map((e) => ({ ...e, bullets: lines(e.bullets).map((b) => flat[k++] ?? b) })),
    };
  }
  const before = [...(isBlank(data.summary) ? [] : [stripTags(data.summary)]), ...allBullets(data)];
  const after = [...(isBlank(next.summary) ? [] : [stripTags(next.summary)]), ...allBullets(next)];
  if (before.join("\n") === after.join("\n")) return null;
  return { title: "Fix the flagged items", before, after, next };
}

// ---------------------------------------------------------------- saved resume text into the builder, locally

const EMAIL = /[\w.+-]+@[\w-]+\.[\w.-]+/;
const PHONE = /\+?\d[\d ().-]{6,}\d/;
const DATES = /\s*\(([^)]*)\)\s*$/;
const INLINE_LIST = /^(skills|technical skills|tech stack|languages)\s*:\s*(.+)$/i;

function contactInto(p: ResumeData["personal"], line: string): boolean {
  const parts = line.split(/\s*[|·•]\s*/).filter(Boolean);
  if (!parts.some((x) => EMAIL.test(x) || PHONE.test(x) || /linkedin|github|https?:|www\./i.test(x))) return false;
  for (const x of parts) {
    if (EMAIL.test(x)) p.email ||= x.match(EMAIL)![0];
    else if (/linkedin/i.test(x)) p.linkedin ||= x;
    else if (/github/i.test(x)) p.github ||= x;
    else if (/https?:|www\./i.test(x)) p.website ||= x;
    else if (PHONE.test(x)) p.phone ||= x;
    else p.location ||= x;
  }
  return true;
}

/** "Role, Company (2020-01 - Present)" as a role; dates and company are optional. */
function roleOf(head: string): Experience {
  const dates = DATES.exec(head);
  const [start = "", end = ""] = dates ? dates[1]!.split(/\s+[-–]\s+/) : [];
  const [role = "", ...company] = head.replace(DATES, "").split(/,\s+|\s+\|\s+|\s+at\s+/);
  const current = /present|current|now/i.test(end);
  return { ...blankExperience(), role: role.trim(), company: company.join(", ").trim(), start: start.trim(), end: current ? "" : end.trim(), current };
}

function bodyInto(d: ResumeData, section: string, text: string, bullet: boolean) {
  const lastRole = d.experience[d.experience.length - 1];
  const lastProject = d.projects[d.projects.length - 1];
  if (section === "Summary") d.summary = [d.summary, text].filter(Boolean).join(" ");
  else if (section === "Experience" && bullet && lastRole) lastRole.bullets.push(text);
  else if (section === "Experience" && lastRole && !lastRole.bullets.length && !lastRole.location) lastRole.location = text;
  else if (section === "Experience") d.experience.push(bullet ? { ...blankExperience(), bullets: [text] } : roleOf(text));
  else if (section === "Projects" && bullet && lastProject) lastProject.responsibilities.push(text);
  else if (section === "Projects") {
    // "Name · Org" as the scan text writes a project for a client.
    const [name = "", org = ""] = text.split(/\s+·\s+/);
    d.projects.push({ ...blankProject(), name, org });
  }
  else if (section === "Education") {
    const [degree = "", ...school] = text.replace(DATES, "").split(/,\s+/);
    d.education.push({ ...blankEducation(), degree, school: school.join(", ") });
  } else if (section === "Certifications") d.certifications.push({ ...blankCertification(), name: text });
  else if (/skills/i.test(section)) d.skills = uniqueMerge(d.skills, splitList(text));
  else if (section === "Languages") d.languages = uniqueMerge(d.languages, splitList(text));
  else d.achievements.push(text);
}

/**
 * A resume's plain text (a saved audit version) as builder data, read here in the browser: no AI and no API call,
 * so it works when the trial has ended. Every line lands somewhere; the builder lets the person tidy it.
 */
export function textToResumeData(text: string): ResumeData {
  const d = blankData();
  let section: string | null = null;
  for (const block of atsResumeBlocks(text)) {
    if (block.kind === "blank") continue;
    if (block.kind === "title") d.personal.name ||= block.text;
    else if (block.kind === "heading") section = block.text;
    else {
      const inline = block.kind === "text" ? INLINE_LIST.exec(block.text) : null;
      if (inline) bodyInto(d, /lang/i.test(inline[1]!) ? "Languages" : "Skills", inline[2]!, false);
      else if (section) bodyInto(d, section, block.text, block.kind === "bullet");
      else if (!contactInto(d.personal, block.text)) {
        if (d.personal.headline) d.summary = [d.summary, block.text].filter(Boolean).join(" ");
        else d.personal.headline = block.text;
      }
    }
  }
  return d;
}

/** Audits with no builder resume behind them; the others are already listed as that resume. */
export const unlinkedAudits = <T extends { resume_id?: number | null }>(audits: T[]): T[] => audits.filter((a) => !a.resume_id);

// Jobs marked as applied live in their own module, so the auth store can clear them without loading this one.
export { appliedKey, clearSeekerStorage, readApplied, writeApplied } from "./appliedJobs";

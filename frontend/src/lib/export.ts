// Report exporters (FR-REP-02..04): TXT download, Word-compatible .doc download, and a print view for PDF.
// Resume exporters: any version, edits included, as plain .txt or as an ATS-safe .docx; what changed since v1.0.
// Cover letter: the edited draft as .txt or .docx.

import { liftView } from "@/components/LiftPlan";

import { buildDocx, DOCX_TYPE, type DocxParagraph } from "./docx";
import { bulletId, bulletStatus, engineName, importanceLabel, resumeLines, viewsOf } from "./evidence";
import { interviewTxt } from "./interview";
import { progressHtml, progressTxt } from "./progress";
import type { Audit, AuditVersion, HealthCheck, JdTerm, Metrics } from "./types";
import { addedLines, formatDate, slugify, statusLabel } from "./utils";

const RULE = "=".repeat(64);

// Resume health, as the report shows it: problems first, then passes.
const HEALTH_GROUPS: [HealthCheck["group"], string][] = [
  ["parse", "Parse check"],
  ["title", "Job title match"],
  ["bullets", "Bullet strength"],
];
const HEALTH_STATUS = { pass: "Pass", warn: "Check", fail: "Fix" } as const;
const HEALTH_RANK = { fail: 0, warn: 1, pass: 2 } as const;
const HEALTH_TITLE = "Resume health (advice only, never part of a score)";
const NOT_FILE_CHECKED = "Layout (tables, columns, images, header and footer) wasn't checked: the resume was pasted or is a text file.";

function healthGroups(m: Metrics): { title: string; checks: HealthCheck[] }[] {
  const checks = m.health?.checks ?? [];
  return HEALTH_GROUPS.map(([group, title]) => ({
    title,
    checks: checks.filter((c) => c.group === group).sort((a, b) => HEALTH_RANK[a.status] - HEALTH_RANK[b.status]),
  })).filter((g) => g.checks.length);
}

function bulletsLine(m: Metrics): string | null {
  const b = m.health?.bullets;
  return b?.total ? `Bullets with a number: ${b.with_numbers} of ${b.total}` : null;
}

/** metrics.health as report lines; nothing for versions saved before it. */
export function healthTxt(m: Metrics): string[] {
  if (!m.health) return [];
  const bullets = bulletsLine(m);
  return [
    HEALTH_TITLE.toUpperCase(),
    ...healthGroups(m).flatMap((g) => [
      `  ${g.title}`,
      ...g.checks.flatMap((c) => [
        `    [${HEALTH_STATUS[c.status]}] ${c.label}: ${c.detail}`,
        ...(c.status !== "pass" && c.fix ? [`           Fix: ${c.fix}`] : []),
      ]),
    ]),
    ...(bullets ? [`  ${bullets}`] : []),
    ...(m.health.file_checked ? [] : [`  ${NOT_FILE_CHECKED}`]),
    "",
  ];
}

function healthHtml(m: Metrics, e: (value: string) => string): string {
  if (!m.health) return "";
  const bullets = bulletsLine(m);
  const rows = healthGroups(m).flatMap((g) =>
    g.checks.map(
      (c) =>
        `<tr><td>${g.title}</td><td>${e(c.label)}</td><td>${HEALTH_STATUS[c.status]}</td><td>${e(c.detail)}${
          c.status !== "pass" && c.fix ? `<br><i>Fix:</i> ${e(c.fix)}` : ""
        }</td></tr>`,
    ),
  );
  return `<h2>${HEALTH_TITLE}</h2>
  <table><tr><th>Group</th><th>Check</th><th>Status</th><th>Detail</th></tr>${rows.join("")}</table>
  ${bullets ? `<p>${bullets}</p>` : ""}${m.health.file_checked ? "" : `<p class="muted">${NOT_FILE_CHECKED}</p>`}`;
}

function termLine(term: JdTerm): string {
  if (term.status === "implicit") return term.via_term ? `${term.name} (via ${term.via_term})` : term.name;
  if (term.listed) return `${term.name} (listed, no proof in a role)`;
  if (term.via_alias) return `${term.name} (as "${term.found_as}")`;
  return term.name;
}

function scoreRows(m: Metrics): [string, string][] {
  const views = viewsOf(m);
  return [
    ["Overall match", `${m.overall}%`],
    ["Recruiter view", `${views.recruiter}%`],
    ["Keyword ATS view", `${views.ats}%`],
    ["Must-have coverage", `${views.must_met}/${views.must_total}`],
    ["Experience fit", `${m.seniority}%`],
  ];
}

/** Requirements the resume meets but a keyword ATS can't see, by name. */
function wordingRisk(m: Metrics): string[] {
  const risk = new Set(m.wording_risk ?? []);
  return m.bullets.filter((b, i) => risk.has(bulletId(b, i))).map((b) => b.terms[0]?.name ?? b.text);
}

/** Path to 85% as the report shows it (steps the user said No to in Check-in left out); null without a plan. */
function liftLines(audit: Audit, m: Metrics): { head: string; steps: string[] } | null {
  const view = liftView(m, new Set(audit.answers.filter((a) => a.answer === "no").map((a) => a.requirement_id)));
  if (!view) return null;
  const head = view.already
    ? `Now ${view.now}%, already at the ${view.target}% target.`
    : `Now ${view.now}%, target ${view.target}%. ${view.steps.length ? `These steps take it to ~${view.projected}% (estimate).` : "No wording fix left moves the score."}`;
  const steps = view.steps.map(
    (step, i) => `${i + 1}. ${step.label} (${importanceLabel(step.importance).toLowerCase()}) +${step.gain} -> ~${step.projected}%: ${step.action_label}. ${step.detail}`,
  );
  return { head, steps };
}

export function liftTxt(audit: Audit, m: Metrics): string[] {
  const lift = liftLines(audit, m);
  if (!lift || !m.lift) return [];
  return [`PATH TO ${m.lift.target}%`, `  ${lift.head}`, ...(m.lift.note ? [`  ${m.lift.note}`] : []), ...lift.steps.map((line) => `  ${line}`), ""];
}

function liftHtml(audit: Audit, m: Metrics, e: (value: string) => string): string {
  const lift = liftLines(audit, m);
  if (!lift || !m.lift) return "";
  return `<h2>Path to ${m.lift.target}%</h2><p>${e(lift.head)}</p>${m.lift.note ? `<p class="muted">${e(m.lift.note)}</p>` : ""}${
    lift.steps.length ? `<ol>${lift.steps.map((line) => `<li>${e(line.replace(/^\d+\. /, ""))}</li>`).join("")}</ol>` : ""
  }`;
}

export function buildTxtReport(audit: Audit, version: AuditVersion): string {
  const m = version.metrics;
  const risk = wordingRisk(m);
  const lines = [
    "TECHPARITY AI - AUDIT REPORT",
    RULE,
    `Target role:  ${audit.title}`,
    `Candidate:    ${audit.owner_name}`,
    `Version:      ${version.label} (${version.note})`,
    `Generated:    ${formatDate(version.created_at, true)}`,
    `Engine:       ${engineName(m)}`,
    ...(m.domain ? [`Domain fit:   ${m.domain.fit} (${m.domain.jd_domain} vs ${m.domain.resume_domain})`] : []),
    ...(m.domain?.explanation ? [`              ${m.domain.explanation}`] : []),
    "",
    "SCORES",
    ...scoreRows(m).map(([label, value]) => `  ${label.padEnd(20)}${value}`),
    "",
    ...liftTxt(audit, m),
    ...progressTxt(audit, version),
    `WORDING RISK: YOU MEET THESE BUT A KEYWORD ATS CAN'T SEE THEM (${risk.length})`,
    ...risk.map((name) => `  ! ${name}`),
    "",
    "COMPETENCIES",
    ...m.competencies.map((c) => `  ${c.category.padEnd(26)} ${String(c.score).padStart(3)}%`),
    "",
    `MATCHED (${m.matched.length})`,
    ...m.matched.map((t) => `  + ${termLine(t)}`),
    "",
    `IMPLICIT, NAME THESE EXPLICITLY (${m.implicit.length})`,
    ...m.implicit.map((t) => `  ~ ${termLine(t)}`),
    "",
    `MISSING (${m.missing.length})`,
    ...m.missing.map((t) => `  - ${termLine(t)}`),
    "",
    "REQUIREMENT BREAKDOWN",
    ...m.bullets.flatMap((b, i) => [
      `  ${bulletId(b, i)} [${String(b.score).padStart(3)}%] ${b.text}`,
      `         ${b.terms.map((t) => `${t.name}: ${b.ai_status ?? statusLabel[t.status]}`).join(" | ")}`,
      ...(b.evidence ?? []).map(
        (quote, q) => `         evidence${q === 0 && b.evidence_line != null ? ` (resume line ${b.evidence_line + 1})` : ""}: "${quote}"`,
      ),
    ]),
    "",
    "RECOMMENDATIONS",
    ...m.recommendations.flatMap((r) => [`  * ${r.title}`, `    ${r.detail}`]),
    "",
    ...healthTxt(m),
    ...interviewTxt(m),
    RULE,
  ];
  return lines.join("\n");
}

const escapeHtml = (value: string) =>
  value.replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch]!);

export function buildReportHtml(audit: Audit, version: AuditVersion): string {
  const m = version.metrics;
  const e = escapeHtml;
  const list = (terms: JdTerm[]) =>
    terms.length ? `<ul>${terms.map((t) => `<li>${e(termLine(t))}</li>`).join("")}</ul>` : "<p class=muted>None</p>";
  const scores = scoreRows(m);
  const risk = wordingRisk(m);

  return `<!doctype html>
<html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word">
<head><meta charset="utf-8"><title>${e(audit.title)} - ${e(version.label)}</title>
<style>
  body { font-family: Calibri, Arial, sans-serif; color: #0f172a; margin: 32px; font-size: 11pt; }
  h1 { font-size: 20pt; margin: 0 0 4px; } h2 { font-size: 13pt; margin: 22px 0 8px; border-bottom: 1px solid #cbd5e1; }
  .muted { color: #475569; } table { border-collapse: collapse; width: 100%; }
  td, th { border: 1px solid #cbd5e1; padding: 6px 8px; text-align: left; vertical-align: top; }
  th { background: #eef2ff; } .score { font-size: 16pt; font-weight: bold; }
  @media print { body { margin: 12mm; } h2 { break-after: avoid; } tr { break-inside: avoid; } }
</style></head>
<body>
  <h1>Skora audit: ${e(audit.title)}</h1>
  <p class="muted">${e(audit.owner_name)} · ${e(version.label)} (${e(version.note)}) · ${e(formatDate(version.created_at, true))} · ${e(engineName(m))}</p>
  <h2>Scores</h2>
  <table><tr>${scores.map(([label]) => `<th>${label}</th>`).join("")}</tr>
  <tr>${scores.map(([, value]) => `<td class="score">${value}</td>`).join("")}</tr></table>
  ${m.domain?.explanation ? `<p class="muted">${e(m.domain.explanation)}</p>` : ""}
  ${liftHtml(audit, m, e)}
  ${progressHtml(audit, version, e)}
  <h2>Wording risk: you meet these but a keyword ATS can't see them (${risk.length})</h2>
  ${risk.length ? `<ul>${risk.map((name) => `<li>${e(name)}</li>`).join("")}</ul>` : "<p class=muted>None</p>"}
  <h2>Competencies</h2>
  <table><tr><th>Category</th><th>Score</th><th>Terms in JD</th></tr>
  ${m.competencies.map((c) => `<tr><td>${e(c.category)}</td><td>${c.score}%</td><td>${c.terms}</td></tr>`).join("")}</table>
  <h2>Matched (${m.matched.length})</h2>${list(m.matched)}
  <h2>Implicit: name these explicitly (${m.implicit.length})</h2>${list(m.implicit)}
  <h2>Missing (${m.missing.length})</h2>${list(m.missing)}
  <h2>Requirement breakdown</h2>
  <table><tr><th>Requirement</th><th>Status</th><th>Evidence</th></tr>
  ${m.bullets
    .map(
      (b, i) =>
        `<tr><td>${bulletId(b, i)}: ${e(b.text)}</td><td>${bulletStatus(b)} (${b.score}%)<br>${b.terms
          .map((t) => `${e(t.name)}: ${statusLabel[t.status]}`)
          .join("<br>")}</td><td>${(b.evidence ?? []).map((quote) => `“${e(quote)}”`).join("<br>")}</td></tr>`,
    )
    .join("")}</table>
  <h2>Recommendations</h2>
  <ul>${m.recommendations.map((r) => `<li><b>${e(r.title)}</b><br>${e(r.detail)}</li>`).join("")}</ul>
  ${healthHtml(m, e)}
</body></html>`;
}

export function download(filename: string, content: BlobPart, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = Object.assign(document.createElement("a"), { href: url, download: filename });
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

export function reportFilename(audit: Audit, version: AuditVersion, ext: string): string {
  return `skora-${slugify(audit.title)}-${version.label}.${ext}`;
}

export function exportTxt(audit: Audit, version: AuditVersion) {
  download(reportFilename(audit, version, "txt"), buildTxtReport(audit, version), "text/plain;charset=utf-8");
}

export function exportDoc(audit: Audit, version: AuditVersion) {
  download(reportFilename(audit, version, "doc"), buildReportHtml(audit, version), "application/msword");
}

// ---- ATS-safe resume ----

// A line's leading bullet: glyphs (•, ➢, ✓ ...) with or without a space; -, *, + and numbers only before a space.
const BULLET_LINE = /^\s*(?:[•▪◦·‣●○■□►▶➢➤✓✔→]\s*|[-*+–]\s+|\d{1,2}[.)]\s+)/u;
// Icon-font glyphs, symbols, dingbats and emoji: ATS parsers drop or garble them. Bullets are read before this runs.
const ICONS = /[\u{E000}-\u{F8FF}\u{2600}-\u{27BF}\u{1F300}-\u{1FAFF}\u{FE0F}\u{FFFD}]/gu;
// The section heading words Resume health reads, with up to two qualifiers ("Professional Experience").
const SECTION = new RegExp(
  "^(?<qualifier>(?:(?:professional|work|technical|key|core|relevant|career|selected|personal|academic|additional|" +
    "ats-aligned|research|internship|volunteer|industry|leadership|freelance|consulting|other)\\s+){0,2})" +
    "(?:(?<summary>summary|profile|objective|about me)|(?<experience>experience|employment(?: history)?|work history|" +
    "career history)|(?<projects>projects?)|(?<skills>skills|competencies|technologies|tech stack)|" +
    "(?<education>education|academics?|qualifications)|(?<certifications>certifications?|licen[cs]es?)|" +
    "(?<awards>awards|achievements)|(?<languages>languages)|(?<publications>publications)|" +
    "(?<volunteering>volunteering)|(?<interests>interests|hobbies)|(?<references>references))" +
    "(?<more>(?:\\s*(?:&|and|/|,)\\s*[a-z]+){0,2})\\s*:?$",
  "i",
);
const SECTION_NAMES: Record<string, string> = {
  summary: "Summary",
  experience: "Experience",
  projects: "Projects",
  skills: "Skills",
  education: "Education",
  certifications: "Certifications",
  awards: "Awards",
  languages: "Languages",
  publications: "Publications",
  volunteering: "Volunteering",
  interests: "Interests",
  references: "References",
};
const CONTACT = /@|https?:\/\/|www\.|linkedin|github|gitlab|\+?\d[\d ().-]{6,}\d/i;
const LOCATION = /^(?:[A-Z][a-z]+(?: [A-Z][a-z]+){0,2}, [A-Z][A-Za-z]+(?: [A-Z][a-z]+)?|Remote)$/;
const CONTACT_SPLIT = /\s*[|•·;]\s*|\t+|\s{3,}/;
// Without headings, only the first few lines can be the name and contact block.
const HEADER_LINES = 4;
const MAX_NAME_WORDS = 6;

const squash = (text: string) => text.replace(/\s+/g, " ").trim();
const titleCase = (text: string) => text.toLowerCase().replace(/(^|[\s/&-])([a-z])/g, (_, gap, ch) => gap + ch.toUpperCase());

/** "PROFESSIONAL EXPERIENCE:" -> "Experience"; null when the line isn't a section heading. */
export function sectionHeading(line: string): string | null {
  const match = SECTION.exec(line.trim());
  if (!match?.groups) return null;
  const { qualifier, more } = match.groups;
  // "Education & Certifications" keeps both words; Auto-Merge's "ATS-ALIGNED SKILLS" stays apart from Skills.
  if (more) return titleCase(line.trim().replace(/\s*:$/, "")).replace(/ And /g, " and ");
  const section = Object.keys(SECTION_NAMES).find((key) => match.groups![key]);
  if (section === "skills" && /additional|ats-aligned/i.test(qualifier ?? "")) return "Additional Skills";
  return section ? SECTION_NAMES[section]! : null;
}

/** A line's text with its leading bullet marker removed, or null when it has none. */
export function bulletText(line: string): string | null {
  const match = BULLET_LINE.exec(line);
  return match ? line.slice(match[0].length) : null;
}

/** Name, one contact line, then any headline, from the lines above the first heading. */
function headerBlock(lines: string[]): DocxParagraph[] {
  let name: string | null = null;
  const contact: string[] = [];
  const rest: string[] = [];
  for (const line of lines.filter((l) => l.trim())) {
    const segments = line.split(CONTACT_SPLIT).map(squash).filter(Boolean);
    const other: string[] = [];
    for (const segment of segments) {
      if (name === null && !CONTACT.test(segment) && segment.split(" ").length <= MAX_NAME_WORDS) name = segment;
      else if (CONTACT.test(segment) || LOCATION.test(segment)) contact.push(segment);
      else other.push(segment);
    }
    if (other.length) rest.push(other.join(" | "));
  }
  return [
    ...(name ? [{ kind: "title" as const, text: name }] : []),
    ...(contact.length ? [{ kind: "text" as const, text: contact.join(" | ") }] : []),
    ...rest.map((text) => ({ kind: "text" as const, text })),
  ];
}

function bodyBlock(line: string): DocxParagraph {
  if (!line.trim()) return { kind: "blank" };
  const heading = sectionHeading(line);
  if (heading) return { kind: "heading", text: heading };
  const bullet = bulletText(line);
  if (bullet !== null) return { kind: "bullet", text: squash(bullet) };
  // Tabs and wide gaps are what is left of columns ("Acme Corp      2019 - 2024").
  return { kind: "text", text: squash(line.trim().replace(/\t+|\s{3,}/g, " | ")) };
}

/** The resume as ATS-safe paragraphs: contact line at the top, standard headings, one bullet marker, no icons.
 * Every line's words are kept as written; only markers, icons, separators and spacing change. */
export function atsResumeBlocks(resumeText: string): DocxParagraph[] {
  const lines = resumeLines(resumeText).map((line) => {
    const bullet = bulletText(line);
    // The marker is read before icons are stripped, so a ✓ or ➢ bullet stays a bullet.
    return bullet === null ? line.replace(ICONS, "") : `• ${bullet.replace(ICONS, "")}`;
  });
  const first = lines.findIndex((line) => sectionHeading(line));
  const top = first >= 0 ? first : Math.min(HEADER_LINES, lines.length);
  const blocks = [...headerBlock(lines.slice(0, top)), ...lines.slice(top).map(bodyBlock)];
  // No empty bullets, no blank paragraph first, after a heading or after another blank, and none at the end.
  const out = blocks.filter((b, i) => {
    if (b.kind === "bullet" && !b.text) return false;
    if (b.kind !== "blank") return true;
    const previous = blocks[i - 1];
    return i > 0 && previous?.kind !== "blank" && previous?.kind !== "heading";
  });
  while (out[out.length - 1]?.kind === "blank") out.pop();
  return out;
}

export function buildAtsResumeDocx(version: AuditVersion): Uint8Array {
  return buildDocx(atsResumeBlocks(version.resume_text));
}

export function resumeFilename(audit: Audit, version: AuditVersion, ext: string): string {
  return `resume-${slugify(audit.title)}-${version.label}.${ext}`;
}

export function exportResumeTxt(audit: Audit, version: AuditVersion) {
  download(resumeFilename(audit, version, "txt"), version.resume_text, "text/plain;charset=utf-8");
}

/** The version's resume (Auto-Merge, Check-in, Bridge and Truth Guard edits included) as an ATS-safe .docx. */
export function exportResumeDocx(audit: Audit, version: AuditVersion) {
  download(resumeFilename(audit, version, "docx"), buildAtsResumeDocx(version), DOCX_TYPE);
}

/** Lines added and removed between the first version and this one, with the note of each version in between. */
export function buildChangesTxt(audit: Audit, version: AuditVersion): string {
  const first = audit.versions[0]!;
  const added = [...addedLines(first.resume_text, version.resume_text)];
  const removed = [...addedLines(version.resume_text, first.resume_text)];
  const between = audit.versions.slice(1, audit.versions.indexOf(version) + 1);
  return [
    `CHANGES VS ORIGINAL: ${first.label} -> ${version.label}`,
    RULE,
    `Target role:  ${audit.title}`,
    "",
    `VERSIONS (${between.length})`,
    ...between.map((v) => `  ${v.label}  ${v.note}`),
    "",
    `ADDED LINES (${added.length})`,
    ...added.map((line) => `  + ${line}`),
    "",
    `REMOVED LINES (${removed.length})`,
    ...removed.map((line) => `  - ${line}`),
    "",
    RULE,
  ].join("\n");
}

export function exportChangesTxt(audit: Audit, version: AuditVersion) {
  download(resumeFilename(audit, version, "changes.txt"), buildChangesTxt(audit, version), "text/plain;charset=utf-8");
}

// ---- Cover letter ----

export function coverLetterFilename(audit: Audit, version: AuditVersion, ext: string): string {
  return `cover-letter-${slugify(audit.title)}-${version.label}.${ext}`;
}

/** One paragraph per line of the (edited) letter, blank lines kept as spacing. */
export function coverLetterParagraphs(text: string): DocxParagraph[] {
  return resumeLines(text.trim()).map((line) => (line.trim() ? { kind: "text", text: line.trim() } : { kind: "blank" }));
}

export function exportCoverLetterTxt(audit: Audit, version: AuditVersion, text: string) {
  download(coverLetterFilename(audit, version, "txt"), text, "text/plain;charset=utf-8");
}

export function exportCoverLetterDocx(audit: Audit, version: AuditVersion, text: string) {
  download(coverLetterFilename(audit, version, "docx"), buildDocx(coverLetterParagraphs(text)), DOCX_TYPE);
}

/** Opens a print-optimized copy of the report and the browser's print dialog ("Save as PDF"). */
export function exportPdf(audit: Audit, version: AuditVersion): boolean {
  const win = window.open("", "_blank", "width=900,height=1000");
  if (!win) return false;
  win.document.write(buildReportHtml(audit, version));
  win.document.close();
  win.focus();
  // document.write content has no load event to wait for; a short delay lets the new window lay out first.
  setTimeout(() => win.print(), 300);
  return true;
}

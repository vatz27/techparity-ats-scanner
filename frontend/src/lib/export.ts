// Report exporters (FR-REP-02..04): TXT download, Word-compatible .doc download, and a print view for PDF.
// Resume exporters: the text of any version, edits included, as .txt or Word-compatible .doc.

import { bulletId, bulletStatus, engineName, resumeLines, viewsOf } from "./evidence";
import { progressHtml, progressTxt } from "./progress";
import type { Audit, AuditVersion, JdTerm, Metrics } from "./types";
import { formatDate, slugify, statusLabel } from "./utils";

const RULE = "=".repeat(64);

function termLine(term: JdTerm): string {
  if (term.status === "implicit") return term.via_term ? `${term.name} (via ${term.via_term})` : term.name;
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
    ...m.missing.map((t) => `  - ${t.name}`),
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
  <h1>TechParity AI audit: ${e(audit.title)}</h1>
  <p class="muted">${e(audit.owner_name)} · ${e(version.label)} (${e(version.note)}) · ${e(formatDate(version.created_at, true))} · ${e(engineName(m))}</p>
  <h2>Scores</h2>
  <table><tr>${scores.map(([label]) => `<th>${label}</th>`).join("")}</tr>
  <tr>${scores.map(([, value]) => `<td class="score">${value}</td>`).join("")}</tr></table>
  ${m.domain?.explanation ? `<p class="muted">${e(m.domain.explanation)}</p>` : ""}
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
</body></html>`;
}

function download(filename: string, content: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = Object.assign(document.createElement("a"), { href: url, download: filename });
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 0);
}

export function reportFilename(audit: Audit, version: AuditVersion, ext: string): string {
  return `techparity-${slugify(audit.title)}-${version.label}.${ext}`;
}

export function exportTxt(audit: Audit, version: AuditVersion) {
  download(reportFilename(audit, version, "txt"), buildTxtReport(audit, version), "text/plain;charset=utf-8");
}

export function exportDoc(audit: Audit, version: AuditVersion) {
  download(reportFilename(audit, version, "doc"), buildReportHtml(audit, version), "application/msword");
}

/** The resume as Word opens it: one paragraph per line, so every bullet stays on its own line. */
export function buildResumeHtml(audit: Audit, version: AuditVersion): string {
  const paragraphs = resumeLines(version.resume_text).map((line) => (line.trim() ? `<p>${escapeHtml(line)}</p>` : "<p>&nbsp;</p>"));
  return `<!doctype html>
<html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word">
<head><meta charset="utf-8"><title>${escapeHtml(audit.owner_name)} - ${escapeHtml(version.label)}</title>
<style>body { font-family: Calibri, Arial, sans-serif; font-size: 11pt; } p { margin: 0 0 4pt; }</style></head>
<body>${paragraphs.join("\n")}</body></html>`;
}

export function resumeFilename(audit: Audit, version: AuditVersion, ext: string): string {
  return `resume-${slugify(audit.title)}-${version.label}.${ext}`;
}

export function exportResumeTxt(audit: Audit, version: AuditVersion) {
  download(resumeFilename(audit, version, "txt"), version.resume_text, "text/plain;charset=utf-8");
}

export function exportResumeDoc(audit: Audit, version: AuditVersion) {
  download(resumeFilename(audit, version, "doc"), buildResumeHtml(audit, version), "application/msword");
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

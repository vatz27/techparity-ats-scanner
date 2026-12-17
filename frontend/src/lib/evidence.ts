// The evidence map's logic, kept apart from the components so it can be tested without a DOM.

import type { AiStatus, Bridge, BulletResult, Importance, Metrics, ResumeEdit, Views } from "./types";

/** Split exactly like Python's str.splitlines(), which the backend uses to number evidence_line. */
export function resumeLines(text: string): string[] {
  const lines = text.split(/\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/);
  if (lines.length > 1 && lines[lines.length - 1] === "") lines.pop();
  return lines;
}

export const bulletId = (bullet: BulletResult, index: number) => bullet.id ?? `R${index + 1}`;

/** The resume line a requirement's evidence is on; older versions fall back to finding the quote in the text. */
export function evidenceLine(bullet: BulletResult, lines: string[]): number | null {
  if (bullet.evidence_line != null) return bullet.evidence_line < lines.length ? bullet.evidence_line : null;
  const quote = bullet.evidence?.[0]?.replace(/…$/, "").trim().toLowerCase();
  if (!quote) return null;
  const index = lines.findIndex((line) => line.toLowerCase().includes(quote));
  return index >= 0 ? index : null;
}

/** Rule engine rows have no requirement status, so derive one from their term chips. */
export function bulletStatus(bullet: BulletResult): AiStatus {
  if (bullet.ai_status) return bullet.ai_status;
  if (bullet.score >= 100) return "met";
  if (bullet.score <= 0) return "missing";
  return bullet.terms.every((t) => t.status === "implicit") ? "equivalent" : "partial";
}

const IMPORTANCE_LABEL: Record<Importance, string> = { must: "Must-have", duty: "Responsibility", nice: "Nice to have" };

export const importanceLabel = (importance: Importance): string => IMPORTANCE_LABEL[importance];

/** Older versions have no views: rebuild them from the scores they do have. */
export function viewsOf(m: Metrics): Views {
  if (m.views) return m.views;
  const musts = m.bullets.filter((b) => b.ai_status && b.importance === "must");
  return {
    ats: m.keyword_exactness,
    recruiter: Math.min(m.domain?.cap ?? 100, m.stack_parity),
    must_met: musts.length ? musts.filter((b) => b.ai_status === "met" || b.ai_status === "equivalent").length : m.matched.length + m.implicit.length,
    must_total: musts.length || m.jd_term_count,
  };
}

export function engineName(m: Metrics): string {
  if (m.engine === "ai") return m.model ? `Claude (${m.model})` : "Claude";
  if (m.engine === "semantic") return "Local semantic";
  return "Rule engine";
}

/** Ids of the requirements whose evidence is on a resume line (clicking a line lists these). */
export function supportedBy(line: number, bullets: BulletResult[], lines: string[]): string[] {
  return bullets.filter((b) => bulletStatus(b) !== "missing" && evidenceLine(b, lines) === line).map(bulletId);
}

/** Parity Bridge reasons are labelled with what backs them. */
export const BRIDGE_SOURCE: Record<Bridge["source"], string> = { parity: "Tech KB", onet_category: "O*NET" };

/** The line edit that accepts a bridge. */
export const bridgeEdit = (bridge: Bridge): ResumeEdit => ({ type: "replace_line", line: bridge.line, old: bridge.old, text: bridge.new });

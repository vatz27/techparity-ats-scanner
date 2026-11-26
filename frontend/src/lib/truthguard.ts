// Truth Guard's "Remove line": cut a skill the resume lists but never shows in a role from the line it was flagged on.
// The API accepts only this edit for source "truthguard": the same words minus the skill, or "" to delete the line.

import type { CredibilityFlag, ResumeEdit } from "./types";

const escapeRegExp = (value: string) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** The backend's keyword_pattern: whole term, case-insensitive unless it is 3 characters or fewer ("Go", "C#"). */
const termPattern = (term: string) =>
  new RegExp(`(?<![A-Za-z0-9+#])${escapeRegExp(term)}(?![A-Za-z0-9+#])`, term.length <= 3 ? "g" : "gi");

/** "Kubernetes, Terraform" without Kubernetes -> "Terraform": drop the separators the cut leaves behind. */
function tidy(rest: string): string {
  return rest
    .replace(/\(\s*\)|\[\s*\]/g, " ")
    .replace(/\s*([,;|/·•])(?:\s*[,;|/·•])+/g, "$1")
    .replace(/(^\s*[-*•]?|:)\s*[,;|/]\s*/g, "$1 ")
    .replace(/\(\s*[,;|/]\s*/g, "(")
    .replace(/[\s,;|/]+$/, "")
    .replace(/\s+/g, " ")
    .replace(/ ([,;])/g, "$1")
    .trim();
}

/** The edit that removes an unsupported_claim flag's skill from its line, or null when the line doesn't name the term
 * as written (it was matched by a synonym or meaning) or the flag has no line. */
export function removeSkillEdit(flag: CredibilityFlag, lines: string[]): ResumeEdit | null {
  if (flag.kind !== "unsupported_claim" || !flag.term || flag.line === null) return null;
  const old = lines[flag.line];
  const pattern = termPattern(flag.term);
  if (old === undefined || !old.match(pattern)) return null;
  const rest = old.replace(pattern, " ");
  // A line that held only the skill (and a bullet or separators) is deleted.
  const text = /[\p{L}\p{N}_]/u.test(rest) ? tidy(rest) : "";
  return { type: "replace_line", line: flag.line, old, text, requirement_id: flag.requirement_id ?? undefined };
}

/** Skills the user answered No to in Skill Check-in that the resume still lists, each with the edit that removes it. */
export function listedAfterNo(
  flags: CredibilityFlag[],
  saidNo: Set<string>,
  lines: string[],
): { flag: CredibilityFlag; edit: ResumeEdit }[] {
  return flags.flatMap((flag) => {
    const edit = flag.requirement_id && saidNo.has(flag.requirement_id) ? removeSkillEdit(flag, lines) : null;
    return edit ? [{ flag, edit }] : [];
  });
}

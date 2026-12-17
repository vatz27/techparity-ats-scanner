// Skill Check-in: ask "Have you done this?" for each gap, and turn a Yes or Some into one bullet of the user's own
// words under the role they pick. Kept apart from the component so it can be tested without a DOM.

import { bulletId, bulletStatus, viewsOf } from "./evidence";
import type { BulletResult, GapEstimate, Importance, Metrics, ResumeEdit, ResumeMap, SkillAnswer } from "./types";

export const MAX_CHECKIN_CARDS = 10;
export const WHAT_MIN = 15;
export const WHAT_MAX = 200;
/** The API's limit for an inserted line. */
export const BULLET_MAX = 300;

export interface CheckinCard {
  id: string;
  /** The requirement's name, e.g. "Kubernetes". */
  label: string;
  /** The JD's word for it, which every bullet must contain. */
  term: string;
  /** The JD line it comes from. */
  text: string;
  importance?: Importance;
  /** Named in the resume only in a skills list or summary (Truth Guard). */
  unsupported: boolean;
  kind?: BulletResult["kind"];
  /** The scorecard category the gap is in; missing on versions saved before the Category Scorecard. */
  category?: string;
  /** The engine's estimate of what meeting it adds; missing on versions saved before it. */
  gain?: GapEstimate;
}

export interface CheckinDraft {
  answer?: SkillAnswer["answer"];
  /** Index into resume_map.roles. */
  role: number;
  what: string;
  result: string;
  /** The user's edit of the bullet; undefined shows the template. */
  bullet?: string;
  /** Also add the JD's term to the resume's skills line; on unless unticked. */
  skills?: boolean;
}

export const emptyDraft: CheckinDraft = { role: 0, what: "", result: "" };

/** Gaps a bullet can close: missing or partial named terms (not experience, education or licences), and skills listed
 * but never shown in a role. Largest estimated gain first (must-haves first on versions without estimates); answered
 * gaps are never asked again. `first` goes to the front. */
export function checkinCards(m: Metrics, answers: SkillAnswer[], first?: string): CheckinCard[] {
  // A "No" is final; an answered Yes or Some is asked again only when the user asks for that card.
  const skip = new Set(answers.filter((a) => a.answer === "no" || a.requirement_id !== first).map((a) => a.requirement_id));
  const gains = new Map((m.gaps ?? []).map((gap) => [gap.id, gap]));
  const unsupported = new Set(
    (m.credibility?.flags ?? []).filter((f) => f.kind === "unsupported_claim" && f.requirement_id).map((f) => f.requirement_id!),
  );
  const nice = (card: CheckinCard) => Number(card.importance === "nice");
  const order = (a: CheckinCard, b: CheckinCard) =>
    Number(b.id === first) - Number(a.id === first) || (b.gain?.gain_overall ?? 0) - (a.gain?.gain_overall ?? 0) || nice(a) - nice(b);
  const gap = (b: Metrics["bullets"][number]) => b.mergeable !== false && ["missing", "partial"].includes(bulletStatus(b));
  return m.bullets
    .map((b, i) => ({ b, id: bulletId(b, i) }))
    .filter(({ b, id }) => !skip.has(id) && (gap(b) || unsupported.has(id)))
    .map(({ b, id }): CheckinCard => {
      const label = b.terms[0]?.name ?? b.text;
      const gain = gains.get(id);
      return {
        id,
        label,
        term: b.literal || b.keywords?.[0] || label,
        text: b.text,
        importance: b.importance,
        unsupported: unsupported.has(id),
        kind: b.kind,
        category: gain?.category ?? b.category,
        gain,
      };
    })
    .sort(order)
    .slice(0, MAX_CHECKIN_CARDS);
}

/** "+6 overall · Tools & platforms 40 → 62 (estimate, the rescan confirms)"; null on versions without estimates. */
export function gainLine(card: CheckinCard): string | null {
  const g = card.gain;
  if (!g) return null;
  return `+${g.gain_overall} overall · ${g.category} ${g.category_before} → ${g.category_after} (estimate, the rescan confirms)`;
}

const ACTION_VERBS = ["Built", "Automated", "Migrated", "Deployed", "Optimised"];
const LEADING_VERBS = ["Led", "Owned", "Mentored", "Delivered", "Coordinated"];
const TESTING_VERBS = ["Tested", "Wrote", "Automated", "Debugged", "Validated"];
/** Testing skills and tools: "Unit testing", "xUnit", "JUnit", "pytest", "QA", "Selenium", "Playwright"... */
const TESTING = /test|unit\b|\bqa\b|selenium|cypress|playwright|jest/i;

/** Verbs to start "What did you do?" with: testing words for testing skills, doing words for other tools and
 * skills, leading words for experience. */
export function verbsFor(kind?: BulletResult["kind"], term = ""): string[] {
  if (kind === "experience" || kind === "soft_skill") return LEADING_VERBS;
  return TESTING.test(term) ? TESTING_VERBS : ACTION_VERBS;
}

/** "What did you do?" starting with `verb`, replacing a verb chip picked before. */
export function withVerb(what: string, verb: string): string {
  const chips = new Set([...ACTION_VERBS, ...LEADING_VERBS, ...TESTING_VERBS].map((v) => v.toLowerCase()));
  const words = what.trim().split(/\s+/).filter(Boolean);
  if (words[0] && chips.has(words[0].toLowerCase())) words.shift();
  return [verb, ...words].join(" ") + (words.length ? "" : " ");
}

export const NUMBER_NUDGE = "Add a number: %, count, time or money";
export const hasNumber = (text: string) => /\d/.test(text);

const escapeRegExp = (value: string) => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

/** Whether the text names the term as a word: "Kubernetes" in "on Kubernetes," but not "Java" in "JavaScript". */
export function namesTerm(text: string, term: string): boolean {
  return new RegExp(`(?<![\\w])${escapeRegExp(term.trim())}(?![\\w])`, "i").test(text);
}

const tidy = (value: string) => value.replace(/\s+/g, " ").trim().replace(/[.;,\s]+$/, "");

/** The term as the job writes it, wherever the user typed it in another case: "xunit" -> "xUnit". */
const withTermCasing = (text: string, term: string) =>
  term.trim() ? text.replace(new RegExp(`(?<![\\w])${escapeRegExp(term.trim())}(?![\\w])`, "gi"), term.trim()) : text;

/** Lower-case a leading ordinary word ("Cut release time" after a comma); acronyms ("SLA"), product names with inner
 * capitals ("xUnit", "GitHub") and the job's term keep their casing. */
function lowerFirst(text: string, term: string): string {
  const first = text.split(" ")[0] ?? "";
  if (!/^[A-Z][a-z]+$/.test(first) || first.toLowerCase() === term.trim().split(" ")[0]?.toLowerCase()) return text;
  return text.charAt(0).toLowerCase() + text.slice(1);
}

/** The marker the resume's own bullets use ("-", "•", "*"...): its most common one, else "•". */
export function bulletMarker(lines: string[]): string {
  const counts = new Map<string, number>();
  for (const line of lines) {
    const marker = /^\s*([-*•▪◦·‣●○■►➢✓–])\s+\S/.exec(line)?.[1];
    if (marker) counts.set(marker, (counts.get(marker) ?? 0) + 1);
  }
  return [...counts].sort((a, b) => b[1] - a[1])[0]?.[0] ?? "•";
}

/** One bullet from the user's answer, always naming the job's term in the job's casing:
 * ("Kubernetes", "Deployed 40 services", "cut release time 30%") -> "• Deployed 40 services using Kubernetes, cut release time 30%".
 * A "Some" claims hands-on use, not ownership: "• Hands-on with Kubernetes: deployed staging services". */
export function buildCheckinBullet(term: string, what: string, result = "", answer: SkillAnswer["answer"] = "yes", marker = "•"): string {
  let text = withTermCasing(tidy(what), term);
  if (answer === "some") {
    text = `Hands-on with ${term.trim()}: ${lowerFirst(text, term)}`;
  } else {
    if (!text.startsWith(term.trim())) text = text.charAt(0).toUpperCase() + text.slice(1);
    if (!namesTerm(text, term)) text += ` using ${term.trim()}`;
  }
  const outcome = withTermCasing(tidy(result), term);
  // "Cut release time" reads as a new sentence after a comma.
  if (outcome) text += `, ${lowerFirst(outcome, term)}`;
  return `${marker} ${text}`;
}

export const bulletOf = (card: CheckinCard, draft: CheckinDraft, marker = "•") =>
  draft.bullet ?? buildCheckinBullet(card.term, draft.what, draft.result, draft.answer, marker);

const said = (draft?: CheckinDraft) => draft?.answer === "yes" || draft?.answer === "some";

/** What still stops a Yes or Some card from being applied; null when it is ready (or the card needs no bullet). */
export function draftProblem(card: CheckinCard, draft: CheckinDraft | undefined, roles: ResumeMap["roles"], marker = "•"): string | null {
  if (!said(draft)) return null;
  const what = draft!.what.trim();
  if (!roles[draft!.role]) return "Pick the role where you did it";
  if (what.length < WHAT_MIN) return `Say what you did in at least ${WHAT_MIN} characters`;
  if (what.length > WHAT_MAX) return `Keep "What did you do?" to ${WHAT_MAX} characters`;
  const bullet = bulletOf(card, draft!, marker).trim();
  if (!bullet) return "The bullet is empty";
  if (bullet.length > BULLET_MAX) return `Keep the bullet to ${BULLET_MAX} characters`;
  return null;
}

/** The JD terms of ready Yes or Some cards, on the resume's first skills line, or in a new SKILLS section at the end
 * when it has none. Terms the skills lines already name are left out. */
function skillsEdits(ready: CheckinCard[], drafts: Record<string, CheckinDraft>, lines: string[], skillsLines: number[]): ResumeEdit[] {
  const listed = skillsLines.map((index) => lines[index] ?? "");
  const adding = ready.filter((card) => drafts[card.id]!.skills !== false && !listed.some((line) => namesTerm(line, card.term)));
  const terms = [...new Set(adding.map((card) => card.term.trim()))].join(", ");
  const requirement_id = adding[0]?.id;
  if (!requirement_id) return [];
  const at = skillsLines[0];
  if (at !== undefined && lines[at] !== undefined) {
    const old = lines[at]!;
    return [{ type: "replace_line", line: at, old, text: `${old}${/[:,]\s*$/.test(old) ? " " : ", "}${terms}`, requirement_id }];
  }
  const last = lines.length - 1;
  return ["SKILLS", terms].map((text) => ({ type: "insert_after_line", line: last, old: lines[last] ?? "", text, requirement_id }));
}

/** Answers for every card the user answered, an insert after the chosen role's last line for each Yes or Some, and
 * (unless unticked) its JD term on the skills line. Unanswered cards send nothing; "No" sends an answer and never an edit. */
export function checkinSubmission(
  cards: CheckinCard[],
  drafts: Record<string, CheckinDraft>,
  lines: string[],
  roles: ResumeMap["roles"],
  skillsLines: number[] = [],
): { answers: SkillAnswer[]; edits: ResumeEdit[] } {
  const answered = cards.filter((card) => drafts[card.id]?.answer);
  const marker = bulletMarker(lines);
  const ready = answered.filter((card) => said(drafts[card.id]) && !draftProblem(card, drafts[card.id], roles, marker));
  const bullets = ready.map((card): ResumeEdit => {
    const draft = drafts[card.id]!;
    const end = roles[draft.role]!.end_line;
    return { type: "insert_after_line", line: end, old: lines[end] ?? "", text: bulletOf(card, draft, marker).trim(), requirement_id: card.id };
  });
  return {
    answers: answered.map((card) => ({ requirement_id: card.id, label: card.label, answer: drafts[card.id]!.answer! })),
    edits: [...bullets, ...skillsEdits(ready, drafts, lines, skillsLines)],
  };
}

/** Bullets a Check-in adds: one per requirement, whatever skills-line edits go with them. */
export const bulletCount = (edits: ResumeEdit[]) => new Set(edits.map((e) => e.requirement_id)).size;

/** "Overall 55 → 68 · Recruiter 62 → 78 · ATS 40 → 70 · 0 unsupported skills added" after a Check-in, from the rescan. */
export function checkinDelta(before: Metrics, after: Metrics, added: string[]): string {
  const [b, a] = [viewsOf(before), viewsOf(after)];
  const ids = new Set(added);
  const unsupported = (after.credibility?.flags ?? []).filter((f) => f.kind === "unsupported_claim" && f.requirement_id && ids.has(f.requirement_id)).length;
  return `Overall ${before.overall} → ${after.overall} · Recruiter ${b.recruiter} → ${a.recruiter} · ATS ${b.ats} → ${a.ats} · ${unsupported} unsupported ${unsupported === 1 ? "skill" : "skills"} added`;
}

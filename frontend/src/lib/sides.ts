/** Which side(s) of Skora an account uses: job seeker, employer, or both. Pure helpers, easy to test. */
import type { User } from "./types";

export type Side = "seeker" | "employer";

type SideFields = Pick<User, "is_admin"> & {
  is_job_seeker?: boolean | null;
  is_recruiter?: boolean | null;
  employer_request_pending?: boolean | null;
};

export const SIDE_LABEL: Record<Side, string> = { seeker: "Job seeker", employer: "Employer" };

/** Home page of each side. */
export const SIDE_HOME: Record<Side, string> = { seeker: "/dashboard", employer: "/hiring" };

/** Admins always have both sides. A missing `is_job_seeker` (older session) counts as a job seeker, like the API default. */
export function userSides(user: SideFields | null | undefined): Side[] {
  if (!user) return [];
  if (user.is_admin) return ["seeker", "employer"];
  const sides: Side[] = [];
  if (user.is_job_seeker !== false) sides.push("seeker");
  if (user.is_recruiter) sides.push("employer");
  return sides;
}

export const hasSide = (user: SideFields | null | undefined, side: Side) => userSides(user).includes(side);

/** An account that asked to be an employer and is waiting for an administrator: it has no side yet, and lives on the
 * employer pages (which show the request's status) until it's approved. */
export const isPendingEmployer = (user: SideFields | null | undefined) =>
  Boolean(user?.employer_request_pending) && !hasSide(user, "employer");

/** The side the app shows: the stored mode when the user has it, otherwise their only (or first) side. */
export function activeSide(user: SideFields | null | undefined, stored: Side): Side {
  const sides = userSides(user);
  if (sides.includes(stored)) return stored;
  if (sides.length === 0 && isPendingEmployer(user)) return "employer";
  return sides[0] ?? "seeker";
}

/** Where "home" is for this user right now. */
export const homeFor = (user: SideFields | null | undefined, stored: Side = "seeker") => SIDE_HOME[activeSide(user, stored)];

/** Which side a path belongs to, or null for shared pages (profile, admin, home). */
export function sideOfPath(pathname: string): Side | null {
  if (/^\/(hiring|hire)(\/|$)/.test(pathname)) return "employer";
  if (/^\/(dashboard|resumes|audits|triage|openings)(\/|$)/.test(pathname)) return "seeker";
  return null;
}

/** The side picked on the sign-in page ("I'm looking for a job" | "I'm hiring"). It's kept for this tab while the
 * browser goes to Google and back, so the welcome step of a new account starts on that choice. */
const SIGN_UP_SIDE_KEY = "skora.sign-up-side";

export function rememberSignUpSide(side: Side): void {
  try {
    sessionStorage.setItem(SIGN_UP_SIDE_KEY, side);
  } catch {
    // Storage blocked: the welcome step then just starts on "Find a job".
  }
}

/** The side picked on the sign-in page, read once. */
export function takeSignUpSide(): Side | null {
  try {
    const side = sessionStorage.getItem(SIGN_UP_SIDE_KEY);
    sessionStorage.removeItem(SIGN_UP_SIDE_KEY);
    return side === "seeker" || side === "employer" ? side : null;
  } catch {
    return null;
  }
}

export const SIDES_REQUIRED_MESSAGE = "Choose For job seekers, For employers, or both";

/** Admin user form check: a non-admin needs at least one side. Returns the message to show, or null. */
export function sidesError(form: { is_admin: boolean; is_job_seeker: boolean; is_recruiter: boolean }): string | null {
  return form.is_admin || form.is_job_seeker || form.is_recruiter ? null : SIDES_REQUIRED_MESSAGE;
}

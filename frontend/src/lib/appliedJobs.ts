/** Jobs a job seeker marked as applied: per account, in this browser only. */

const APPLIED_PREFIX = "techparity-applied-jobs";

/** The storage key for one account's applied jobs, so a shared browser never mixes two people's marks. */
export const appliedKey = (userId: number) => `${APPLIED_PREFIX}:${userId}`;

/** Job id -> the resume title it was applied with ("" when unknown). */
export function readApplied(userId: number | undefined): Record<string, string> {
  if (userId === undefined) return {};
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(appliedKey(userId)) ?? "{}");
    return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? (parsed as Record<string, string>) : {};
  } catch {
    return {};
  }
}

export function writeApplied(userId: number | undefined, applied: Record<string, string>) {
  if (userId === undefined) return;
  try {
    localStorage.setItem(appliedKey(userId), JSON.stringify(applied));
  } catch {
    // Private mode: the mark lasts for this visit only.
  }
}

/** Forgets every account's job-seeker data kept in this browser (applied jobs, and the old shared key). Call on
 * sign-out. */
export function clearSeekerStorage() {
  try {
    const keys = Array.from({ length: localStorage.length }, (_, i) => localStorage.key(i));
    for (const key of keys) if (key?.startsWith(APPLIED_PREFIX)) localStorage.removeItem(key);
  } catch {
    // Storage is blocked, so nothing was kept there.
  }
}

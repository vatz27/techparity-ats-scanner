/**
 * After a new release, a tab opened earlier still points at the old build's page files, which no longer exist. Loading
 * one fails ("Failed to fetch dynamically imported module"). Reloading once picks up the new build; the timestamp in
 * session storage stops a loop if the reload doesn't help (a real outage), and the error screen shows instead.
 */
const KEY = "skora-release-reload";
const WINDOW_MS = 60_000;

const CHUNK_ERROR =
  /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module|Loading (CSS )?chunk .* failed|Unable to preload CSS/i;

export function isNewReleaseError(error: unknown): boolean {
  const message = error instanceof Error ? error.message : typeof error === "string" ? error : "";
  return CHUNK_ERROR.test(message);
}

// Set once this page has asked for its reload, which only takes effect when the browser gets to it.
let reloading = false;

/**
 * Reloads the page unless it already did so in the last minute. Returns whether a reload is under way, including one
 * this page already started: the "vite:preloadError" listener reloads first, then the same failure reaches the
 * router's error screen, which should keep saying it is updating rather than show an error.
 */
export function reloadForNewRelease(now: number = Date.now()): boolean {
  if (reloading) return true;
  try {
    const last = Number(window.sessionStorage.getItem(KEY) ?? 0);
    if (now - last < WINDOW_MS) return false;
    window.sessionStorage.setItem(KEY, String(now));
  } catch {
    // No session storage (private mode, blocked): still try the one reload.
  }
  reloading = true;
  window.location.reload();
  return true;
}

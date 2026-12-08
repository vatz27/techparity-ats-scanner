import { afterEach, describe, expect, it, vi } from "vitest";

import { isNewReleaseError, reloadForNewRelease } from "./newRelease";

describe("isNewReleaseError", () => {
  it("recognises a missing page file in each browser's wording", () => {
    expect(isNewReleaseError(new TypeError("Failed to fetch dynamically imported module: https://x/assets/Report-lDhe2kE1.js"))).toBe(true);
    expect(isNewReleaseError(new TypeError("Importing a module script failed."))).toBe(true);
    expect(isNewReleaseError(new Error("error loading dynamically imported module"))).toBe(true);
  });

  it("ignores ordinary errors", () => {
    expect(isNewReleaseError(new Error("Cannot read properties of undefined"))).toBe(false);
    expect(isNewReleaseError(null)).toBe(false);
  });
});

describe("reloadForNewRelease", () => {
  const reload = vi.fn();
  const store = new Map<string, string>();
  vi.stubGlobal("window", {
    location: { reload },
    sessionStorage: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => store.set(k, v) },
  });

  // The module as a freshly loaded page has it (a reload starts the module over).
  const freshPage = async () => {
    vi.resetModules();
    return (await import("./newRelease")).reloadForNewRelease;
  };

  afterEach(() => {
    reload.mockClear();
    store.clear();
  });

  it("reloads once, and while that reload is pending reports it without reloading again", () => {
    // The vite:preloadError listener reloads first; the same failure then reaches RouteError, which must keep its
    // "Updating" screen instead of falling through to "Something went wrong".
    expect(reloadForNewRelease(1_000_000)).toBe(true);
    expect(reloadForNewRelease(1_000_050)).toBe(true);
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it("after the reload, does not reload again within a minute", async () => {
    (await freshPage())(1_000_000);
    const reloaded = await freshPage();
    expect(reloaded(1_030_000)).toBe(false);
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it("reloads again after the minute has passed", async () => {
    (await freshPage())(1_000_000);
    expect((await freshPage())(1_061_000)).toBe(true);
    expect(reload).toHaveBeenCalledTimes(2);
  });
});

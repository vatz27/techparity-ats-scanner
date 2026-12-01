import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import type { User } from "@/lib/types";
import { useAudits } from "@/store/audits";
import { useAuth } from "@/store/auth";

const user = { id: 1, name: "Asha Rao", email: "asha@example.com", role: "user", avatar_url: null } as User;

const reply = (status: number, body?: unknown) =>
  new Response(body === undefined ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

/** Answers each request by "METHOD path"; anything unlisted is a 404. */
function serve(routes: Record<string, () => Response>) {
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    const handler = routes[`${init?.method ?? "GET"} ${path}`];
    return handler ? handler() : reply(404, { detail: "Not found" });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const state = () => useAuth.getState();

beforeEach(() => useAuth.setState({ user: null, status: "unknown", users: [] }));
afterEach(() => vi.unstubAllGlobals());

describe("auth store", () => {
  it("starts unknown, with no token anywhere in its state", () => {
    expect(state().status).toBe("unknown");
    expect(state().user).toBeNull();
    expect(Object.keys(state())).not.toContain("token");
  });

  it("is signed in when /me answers", async () => {
    serve({ "GET /api/auth/me": () => reply(200, user) });
    await state().refreshMe();
    expect(state().status).toBe("signed_in");
    expect(state().user).toEqual(user);
  });

  it("is signed out when /me says 401, without the session-ended toast path", async () => {
    serve({ "GET /api/auth/me": () => reply(401, { detail: "Not authenticated" }) });
    await state().refreshMe();
    expect(state().status).toBe("signed_out");
    expect(state().user).toBeNull();
  });

  it("is signed out when /me refuses an inactive account", async () => {
    serve({ "GET /api/auth/me": () => reply(403, { detail: "This account is inactive" }) });
    await state().refreshMe();
    expect(state().status).toBe("signed_out");
  });

  it("stops waiting when the API can't be reached on first load, but keeps a known session through a blip", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new TypeError("offline"))));
    await state().refreshMe();
    expect(state().status).toBe("signed_out");

    useAuth.setState({ user, status: "signed_in" });
    await state().refreshMe();
    expect(state().status).toBe("signed_in");
    expect(state().user).toEqual(user);
  });

  it("signs in through the dev login, then reads /me", async () => {
    const fetchMock = serve({
      "POST /api/auth/dev/login": () => new Response(null, { status: 204 }),
      "GET /api/auth/me": () => reply(200, user),
    });
    await expect(state().devLogin("asha@example.com", "Asha Rao")).resolves.toEqual({ user, created: false });
    expect(state().status).toBe("signed_in");
    expect(fetchMock.mock.calls.map(([path]) => path)).toEqual(["/api/auth/dev/login", "/api/auth/me"]);
  });

  it("passes on the dev login's created flag for a new account", async () => {
    serve({
      "POST /api/auth/dev/login": () => reply(200, { created: true }),
      "GET /api/auth/me": () => reply(200, user),
    });
    await expect(state().devLogin("asha@example.com", "Asha Rao")).resolves.toEqual({ user, created: true });
  });

  it("logs out on the server, then clears the user and the audits", async () => {
    const fetchMock = serve({ "POST /api/auth/logout": () => new Response(null, { status: 204 }) });
    useAuth.setState({ user, status: "signed_in" });
    useAudits.setState({ summariesLoaded: true });
    await state().logout();
    expect(fetchMock).toHaveBeenCalledWith("/api/auth/logout", expect.objectContaining({ method: "POST" }));
    expect(state().status).toBe("signed_out");
    expect(state().user).toBeNull();
    expect(useAudits.getState().summariesLoaded).toBe(false);
  });

  it("forgets this person's applied jobs and outreach draft on sign-out, and nothing else", async () => {
    const store = new Map<string, string>([
      ["techparity-applied-jobs:1", "{}"],
      ["techparity-applied-jobs", "{}"],
      ["techparity-outreach-email", "{}"],
      ["techparity-mode", "employer"],
    ]);
    vi.stubGlobal("localStorage", {
      get length() {
        return store.size;
      },
      key: (i: number) => Array.from(store.keys())[i] ?? null,
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => store.set(k, v),
      removeItem: (k: string) => store.delete(k),
    });
    serve({ "POST /api/auth/logout": () => new Response(null, { status: 204 }) });
    useAuth.setState({ user, status: "signed_in" });
    await state().logout();
    expect(Array.from(store.keys())).toEqual(["techparity-mode"]);
  });

  it("stays signed in when the server couldn't end the session, so the caller can say so", async () => {
    serve({ "POST /api/auth/logout": () => reply(500, { detail: "Database unavailable" }) });
    useAuth.setState({ user, status: "signed_in" });
    await expect(state().logout()).rejects.toMatchObject({ status: 500 });
    expect(state().status).toBe("signed_in");
  });

  it("signs out when any signed-in request comes back 401", async () => {
    serve({ "GET /api/audits": () => reply(401, { detail: "Not authenticated" }) });
    useAuth.setState({ user, status: "signed_in" });
    await expect(api.listAudits()).rejects.toMatchObject({ status: 401 });
    expect(state().status).toBe("signed_out");
    expect(state().user).toBeNull();
  });

  it("swaps the cached audits when /me reports a different account", async () => {
    serve({ "GET /api/auth/me": () => reply(200, { ...user, id: 2 }) });
    useAuth.setState({ user, status: "signed_in" });
    useAudits.setState({ summariesLoaded: true });
    await state().refreshMe();
    expect(state().user?.id).toBe(2);
    expect(useAudits.getState().summariesLoaded).toBe(false);
  });
});

describe("legacy token cleanup", () => {
  it("removes the old bearer token from localStorage on load", async () => {
    const removeItem = vi.fn();
    vi.stubGlobal("localStorage", { removeItem });
    vi.resetModules();
    await import("@/store/auth");
    expect(removeItem).toHaveBeenCalledWith("techparity-auth");
  });
});

import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, SESSION_ENDED, api, registerAuthHooks, safeNext, signInUrl } from "./api";

const reply = (status: number, body?: unknown) =>
  new Response(body === undefined ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

function stubFetch(response: Response | (() => Response)) {
  const fetchMock = vi.fn(async (_path: string, _init?: RequestInit) => (typeof response === "function" ? response() : response));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function hooks(signedIn: boolean) {
  const spies = { onSessionEnded: vi.fn(), onAccessDenied: vi.fn() };
  registerAuthHooks({ isSignedIn: () => signedIn, ...spies });
  return spies;
}

afterEach(() => {
  vi.unstubAllGlobals();
  registerAuthHooks({ isSignedIn: () => false, onSessionEnded: () => undefined, onAccessDenied: () => undefined });
});

describe("api requests", () => {
  it("sends the session cookie (same-origin) and never an Authorization header", async () => {
    const fetchMock = stubFetch(reply(200, { id: 1 }));
    hooks(true);
    await api.me();
    const [path, init] = fetchMock.mock.calls[0]!;
    expect(path).toBe("/api/auth/me");
    expect(init?.credentials).toBe("same-origin");
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
  });

  it("reads the dev login's created flag", async () => {
    stubFetch(() => reply(200, { created: true }));
    await expect(api.devLogin("a@b.io", "Asha")).resolves.toEqual({ created: true });
  });

  it("posts the dev login and the logout, both answered with 204 by an older server", async () => {
    const fetchMock = stubFetch(() => new Response(null, { status: 204 }));
    await expect(api.devLogin("a@b.io", "Asha")).resolves.toBeUndefined();
    await api.logout();
    expect(fetchMock.mock.calls[0]![0]).toBe("/api/auth/dev/login");
    expect(fetchMock.mock.calls[0]![1]).toMatchObject({ method: "POST", body: JSON.stringify({ email: "a@b.io", name: "Asha" }) });
    expect(fetchMock.mock.calls[1]![0]).toBe("/api/auth/logout");
    expect(fetchMock.mock.calls[1]![1]?.method).toBe("POST");
  });

  it("ends the session on a 401 only when the store thinks someone is signed in", async () => {
    stubFetch(() => reply(401, { detail: "Not authenticated" }));
    const signedIn = hooks(true);
    await expect(api.listAudits()).rejects.toMatchObject({ status: 401 });
    expect(signedIn.onSessionEnded).toHaveBeenCalledWith(SESSION_ENDED);

    const signedOut = hooks(false);
    await expect(api.me()).rejects.toBeInstanceOf(ApiError);
    expect(signedOut.onSessionEnded).not.toHaveBeenCalled();
  });

  it("ends the session on an inactive-account 403 with the API's message, but not on other 403s", async () => {
    stubFetch(() => reply(403, { detail: "This account is inactive" }));
    const spies = hooks(true);
    await expect(api.listAudits()).rejects.toMatchObject({ status: 403 });
    expect(spies.onSessionEnded).toHaveBeenCalledWith("This account is inactive");

    stubFetch(() => reply(403, { detail: "Admins only" }));
    const other = hooks(true);
    await expect(api.listUsers()).rejects.toMatchObject({ status: 403 });
    expect(other.onSessionEnded).not.toHaveBeenCalled();
  });

  it("refreshes access on a 402", async () => {
    stubFetch(() => reply(402, { detail: "Your trial ended" }));
    const spies = hooks(true);
    await expect(api.rescan(3)).rejects.toMatchObject({ status: 402, message: "Your trial ended" });
    expect(spies.onAccessDenied).toHaveBeenCalledOnce();
  });
});

describe("sign-in navigation", () => {
  it("keeps same-site paths and drops everything else", () => {
    expect(safeNext("/audits/7?tab=map")).toBe("/audits/7?tab=map");
    expect(safeNext(null)).toBe("/dashboard");
    expect(safeNext("https://evil.example/")).toBe("/dashboard");
    expect(safeNext("//evil.example/")).toBe("/dashboard");
    expect(safeNext("/\\evil.example")).toBe("/dashboard");
    expect(safeNext("/login?error=failed")).toBe("/dashboard");
    expect(safeNext("/register")).toBe("/dashboard");
    expect(safeNext("/loginsomething")).toBe("/loginsomething");
  });

  it("builds the provider's login URL with an encoded next", () => {
    const google = { login_url: "/api/auth/google/login" };
    expect(signInUrl(google, "/audits/7?tab=map")).toBe("/api/auth/google/login?next=%2Faudits%2F7%3Ftab%3Dmap");
    expect(signInUrl(google, "//evil.example")).toBe("/api/auth/google/login?next=%2Fdashboard");
    expect(signInUrl({ login_url: "/api/auth/x/login?prompt=select" }, "/triage")).toBe("/api/auth/x/login?prompt=select&next=%2Ftriage");
  });
});

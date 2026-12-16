import type {
  AdminUser,
  AdminUserCreate,
  AdminUserInput,
  AppSettings,
  Audit,
  AuditInput,
  AuditSummary,
  AuthProvider,
  AuthProviders,
  CoverLetter,
  EditSource,
  FileText,
  HelpReply,
  Plans,
  ProfileInput,
  ResumeEdit,
  ResumeTechnologies,
  SkillAnswer,
  TechInsights,
  TriageInput,
  TriageResult,
  User,
} from "./types";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface AuthHooks {
  /** Whether the auth store thinks someone is signed in; a 401 while signed out is just "not signed in yet". */
  isSignedIn: () => boolean;
  onSessionEnded: (reason: string) => void;
  /** A 402: the trial ended or membership changed, so the stored access (banner, Profile) is stale. */
  onAccessDenied: () => void;
}

// The auth store registers these at startup, so this module never imports the store (no cycle).
let hooks: AuthHooks = { isSignedIn: () => false, onSessionEnded: () => undefined, onAccessDenied: () => undefined };

export function registerAuthHooks(next: AuthHooks) {
  hooks = next;
}

export const SESSION_ENDED = "Your session ended. Sign in again to continue.";

function detailOf(body: unknown, fallback: string): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    // FastAPI validation errors: [{ loc, msg }, ...]
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  }
  return fallback;
}

// The session is the httpOnly tp_session cookie the API sets; the browser sends it on these same-origin calls, and no
// script can read it. There is no token here and no Authorization header.
export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");

  let response: Response;
  try {
    response = await fetch(path, { ...init, headers, credentials: "same-origin" });
  } catch {
    throw new ApiError(0, "Can't reach the server. Check that the API is running");
  }

  if (response.status === 204) return undefined as T;
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const message = detailOf(body, `Request failed (${response.status})`);
    // A signed-in request rejected as unauthenticated or inactive means the session is over.
    const signedIn = hooks.isSignedIn();
    if (signedIn && response.status === 401) hooks.onSessionEnded(SESSION_ENDED);
    if (signedIn && response.status === 403 && /inactive/i.test(message)) hooks.onSessionEnded(message);
    if (signedIn && response.status === 402) hooks.onAccessDenied();
    throw new ApiError(response.status, message);
  }
  return body as T;
}

export const json = (method: string, data?: unknown): RequestInit => ({
  method,
  body: data === undefined ? undefined : JSON.stringify(data),
});

export const api = {
  providers: () => request<AuthProviders>("/api/auth/providers"),
  /** Local dev and QA only (providers.dev_login): sets the session cookie for this email. `created` is true for a new
   * account; an older server answers 204 with no body (undefined). */
  devLogin: (email: string, name: string) => request<{ created: boolean } | undefined>("/api/auth/dev/login", json("POST", { email, name })),
  /** keepalive: the sign-out still reaches the server when the tab is closed or reloaded right after the click. */
  logout: () => request<void>("/api/auth/logout", { ...json("POST"), keepalive: true }),
  me: () => request<User>("/api/auth/me"),
  updateMe: (data: ProfileInput) => request<User>("/api/auth/me", json("PUT", data)),
  requestEmployerAccess: (company: string) => request<User>("/api/auth/me/employer-request", json("POST", { company })),
  plans: () => request<Plans>("/api/auth/plans"),
  askHelp: (question: string) => request<HelpReply>("/api/help/ask", json("POST", { question })),

  listAudits: () => request<AuditSummary[]>("/api/audits"),
  getAudit: (id: number) => request<Audit>(`/api/audits/${id}`),
  createAudit: (data: AuditInput) => request<Audit>("/api/audits", json("POST", data)),
  autoMerge: (id: number) => request<{ audit: Audit; added: string[] }>(`/api/audits/${id}/auto-merge`, json("POST")),
  rescan: (id: number) => request<Audit>(`/api/audits/${id}/rescan`, json("POST")),
  applyEdits: (id: number, edits: ResumeEdit[], source: EditSource) =>
    request<Audit>(`/api/audits/${id}/edits`, json("POST", { edits, source })),
  saveAnswers: (id: number, answers: SkillAnswer[]) => request<Audit>(`/api/audits/${id}/answers`, json("PUT", answers)),
  deleteAudit: (id: number) => request<void>(`/api/audits/${id}`, json("DELETE")),
  coverLetter: (id: number, label: string) =>
    request<CoverLetter>(`/api/audits/${id}/versions/${encodeURIComponent(label)}/cover-letter`),
  triageScan: (input: TriageInput) => request<TriageResult>("/api/triage/scan", json("POST", input)),
  health: () =>
    request<{
      status: string;
      scan_engine: string;
      ai_model: string | null;
      ai_second_look: boolean;
      ai_writing: boolean;
      demo_mode: boolean;
    }>("/api/health"),

  listUsers: () => request<AdminUser[]>("/api/admin/users"),
  getUser: (id: number) => request<AdminUser>(`/api/admin/users/${id}`),
  createUser: (data: AdminUserCreate) => request<AdminUser>("/api/admin/users", json("POST", data)),
  updateUser: (id: number, data: AdminUserInput) => request<AdminUser>(`/api/admin/users/${id}`, json("PATCH", data)),
  decideEmployerRequest: (id: number, decision: "approve" | "decline") =>
    request<AdminUser>(`/api/admin/users/${id}/employer-request/${decision}`, json("POST")),
  deleteUser: (id: number) => request<void>(`/api/admin/users/${id}`, json("DELETE")),
  userAudits: (id: number) => request<AuditSummary[]>(`/api/admin/users/${id}/audits`),
  getSettings: () => request<AppSettings>("/api/admin/settings"),
  saveSettings: (data: AppSettings) => request<AppSettings>("/api/admin/settings", json("PUT", data)),

  techInsights: () => request<TechInsights>("/api/tech/insights"),
  /** Names only, no live facts and no daily quota: Job openings searches with them when it opens. */
  techMine: () => request<ResumeTechnologies>("/api/tech/mine"),
  techLookup: (q: string) => request<TechInsights>(`/api/tech/lookup?${new URLSearchParams({ q })}`),
  fileText: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<FileText>("/api/files/text", { method: "POST", body: form });
  },
};

/** A same-site path to return to after sign-in; anything else (another origin, //host, the login page) is ignored. */
export function safeNext(next: string | null | undefined, fallback = "/dashboard"): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) return fallback;
  if (/^\/(login|register)(?:[/?#]|$)/.test(next)) return fallback;
  return next;
}

/** Where "Continue with <provider>" navigates: the API's login URL, told where to come back to. */
export function signInUrl(provider: Pick<AuthProvider, "login_url">, next: string): string {
  const separator = provider.login_url.includes("?") ? "&" : "?";
  return `${provider.login_url}${separator}next=${encodeURIComponent(safeNext(next))}`;
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong";
}

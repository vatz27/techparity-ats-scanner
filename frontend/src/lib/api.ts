import type {
  AdminUser,
  AdminUserCreate,
  AdminUserInput,
  AppSettings,
  Audit,
  AuditInput,
  AuditSummary,
  EditSource,
  FileText,
  HelpReply,
  KbResult,
  Plans,
  ProfileInput,
  RegisterInput,
  ResumeEdit,
  Session,
  SkillAnswer,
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
  getToken: () => string | null;
  onSessionEnded: (reason: string) => void;
}

// The auth store registers these at startup, so this module never imports the store (no cycle).
let hooks: AuthHooks = { getToken: () => null, onSessionEnded: () => undefined };

export function registerAuthHooks(next: AuthHooks) {
  hooks = next;
}

function detailOf(body: unknown, fallback: string): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    // FastAPI validation errors: [{ loc, msg }, ...]
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  }
  return fallback;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = hooks.getToken();
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");

  let response: Response;
  try {
    response = await fetch(path, { ...init, headers });
  } catch {
    throw new ApiError(0, "Can't reach the server. Check that the API is running");
  }

  if (response.status === 204) return undefined as T;
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const message = detailOf(body, `Request failed (${response.status})`);
    // A signed-in request rejected as unauthenticated or inactive means the session is over.
    if (token && (response.status === 401 || (response.status === 403 && /inactive/i.test(message)))) {
      hooks.onSessionEnded(message);
    }
    throw new ApiError(response.status, message);
  }
  return body as T;
}

const json = (method: string, data?: unknown): RequestInit => ({
  method,
  body: data === undefined ? undefined : JSON.stringify(data),
});

export const api = {
  login: (email: string, password: string) => request<Session>("/api/auth/login", json("POST", { email, password })),
  register: (data: RegisterInput) => request<Session>("/api/auth/register", json("POST", data)),
  me: () => request<User>("/api/auth/me"),
  updateMe: (data: ProfileInput) => request<User>("/api/auth/me", json("PUT", data)),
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
  triageScan: (input: TriageInput) => request<TriageResult>("/api/triage/scan", json("POST", input)),
  health: () =>
    request<{ status: string; scan_engine: string; ai_model: string | null; demo_mode: boolean }>("/api/health"),

  listUsers: () => request<AdminUser[]>("/api/admin/users"),
  getUser: (id: number) => request<AdminUser>(`/api/admin/users/${id}`),
  createUser: (data: AdminUserCreate) => request<AdminUser>("/api/admin/users", json("POST", data)),
  updateUser: (id: number, data: AdminUserInput) => request<AdminUser>(`/api/admin/users/${id}`, json("PATCH", data)),
  deleteUser: (id: number) => request<void>(`/api/admin/users/${id}`, json("DELETE")),
  userAudits: (id: number) => request<AuditSummary[]>(`/api/admin/users/${id}/audits`),
  getSettings: () => request<AppSettings>("/api/admin/settings"),
  saveSettings: (data: AppSettings) => request<AppSettings>("/api/admin/settings", json("PUT", data)),

  searchKb: (q: string, category?: string) => {
    const params = new URLSearchParams({ q });
    if (category) params.set("category", category);
    return request<KbResult>(`/api/kb?${params}`);
  },
  fileText: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<FileText>("/api/files/text", { method: "POST", body: form });
  },
};

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong";
}

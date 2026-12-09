import { toast } from "sonner";
import { create } from "zustand";

import { ApiError, api, registerAuthHooks } from "@/lib/api";
import { clearSeekerStorage } from "@/lib/appliedJobs";
import type { AdminUser, AdminUserCreate, AdminUserInput, ProfileInput, User } from "@/lib/types";
import { useAudits } from "@/store/audits";
import { useTalent } from "@/store/talent";

/** unknown until the first GET /api/auth/me answers; route guards wait on it so a signed-in user never sees Login. */
export type AuthStatus = "unknown" | "signed_in" | "signed_out";

interface AuthState {
  user: User | null;
  status: AuthStatus;
  users: AdminUser[];
  /** Asks the API who the session cookie belongs to. Never throws: a network failure keeps a known status. */
  refreshMe: () => Promise<void>;
  /** `created`: a new account, which gets the welcome step like a first Google sign-in. */
  devLogin: (email: string, name: string) => Promise<{ user: User; created: boolean }>;
  /** Ends the session on the server (the cookie is httpOnly, so only the API can clear it), then here. */
  logout: () => Promise<void>;
  /** Forgets the account here without calling the API (the session already ended there). */
  clearSession: () => void;
  updateMe: (data: ProfileInput) => Promise<User>;
  requestEmployerAccess: (company: string) => Promise<User>;
  loadUsers: () => Promise<void>;
  createUser: (data: AdminUserCreate) => Promise<AdminUser>;
  updateUser: (id: number, data: AdminUserInput) => Promise<AdminUser>;
  deleteUser: (id: number) => Promise<void>;
}

/** The old sign-in kept a bearer token under this localStorage key. Nothing is stored now, so drop it. */
const LEGACY_KEY = "techparity-auth";
/** The Hiring Hub's outreach email draft (JobReview). Per person, so it goes on sign-out. */
const OUTREACH_DRAFT_KEY = "techparity-outreach-email";

/** Forgets what one person kept in this browser (applied jobs, the outreach draft), so the next account starts clean. */
function clearUserStorage() {
  clearSeekerStorage();
  try {
    globalThis.localStorage?.removeItem(OUTREACH_DRAFT_KEY);
  } catch {
    // Storage is blocked, so nothing was kept there.
  }
}

function dropLegacyToken() {
  try {
    globalThis.localStorage?.removeItem(LEGACY_KEY);
  } catch {
    // Storage is blocked (private mode, sandboxed frame), so nothing was stored there either.
  }
}

const isSignedOut = (error: unknown) => error instanceof ApiError && (error.status === 401 || error.status === 403);

// Nothing is persisted: the httpOnly session cookie is the only credential, and /me says whose it is.
export const useAuth = create<AuthState>()((set, get) => ({
  user: null,
  status: "unknown",
  users: [],

  refreshMe: async () => {
    try {
      const user = await api.me();
      if (get().user && get().user?.id !== user.id) {
        useAudits.getState().reset();
        useTalent.getState().reset();
      }
      set({ user, status: "signed_in" });
    } catch (error) {
      if (isSignedOut(error)) get().clearSession();
      // The API is unreachable. On first load count that as signed out (Login says the server can't be reached)
      // rather than keep the guards waiting; later, keep the current state and let the next focus try again.
      else if (get().status === "unknown") set({ status: "signed_out" });
    }
  },

  devLogin: async (email, name) => {
    const out = await api.devLogin(email, name);
    useAudits.getState().reset();
    useTalent.getState().reset();
    const user = await api.me();
    set({ user, status: "signed_in" });
    return { user, created: !!out?.created };
  },

  logout: async () => {
    try {
      await api.logout();
    } catch (error) {
      // A 401 means the session had already ended. Anything else: the cookie may still be live, so the caller says so.
      if (!(error instanceof ApiError && error.status === 401)) throw error;
    }
    get().clearSession();
  },

  clearSession: () => {
    clearUserStorage();
    useAudits.getState().reset();
    useTalent.getState().reset();
    set({ user: null, status: "signed_out", users: [] });
  },

  updateMe: async (data) => {
    const user = await api.updateMe(data);
    set({ user });
    return user;
  },

  requestEmployerAccess: async (company) => {
    const user = await api.requestEmployerAccess(company);
    set({ user });
    return user;
  },

  loadUsers: async () => set({ users: await api.listUsers() }),

  createUser: async (data) => {
    const created = await api.createUser(data);
    set({ users: [...get().users, created] });
    return created;
  },

  updateUser: async (id, data) => {
    const updated = await api.updateUser(id, data);
    set({ users: get().users.map((u) => (u.id === id ? updated : u)) });
    // An admin editing their own row sees the change in the navbar and profile at once.
    if (get().user?.id === id) set({ user: await api.me() });
    return updated;
  },

  deleteUser: async (id) => {
    await api.deleteUser(id);
    set({ users: get().users.filter((u) => u.id !== id) });
  },
}));

dropLegacyToken();

registerAuthHooks({
  isSignedIn: () => useAuth.getState().status === "signed_in",
  onSessionEnded: (reason) => {
    if (useAuth.getState().status !== "signed_in") return;
    useAuth.getState().clearSession();
    toast.error(reason);
  },
  onAccessDenied: () => {
    void useAuth.getState().refreshMe();
  },
});

export const useIsAdmin = () => useAuth((s) => s.user?.role === "admin");

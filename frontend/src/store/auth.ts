import { toast } from "sonner";
import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

import { api, registerAuthHooks } from "@/lib/api";
import type { User } from "@/lib/types";
import { useAudits } from "@/store/audits";

interface AuthState {
  token: string | null;
  user: User | null;
  users: User[];
  login: (email: string, password: string) => Promise<User>;
  register: (data: { name: string; email: string; password: string; target_role?: string }) => Promise<User>;
  logout: () => void;
  refreshMe: () => Promise<void>;
  loadUsers: () => Promise<void>;
  setUserActive: (id: number, isActive: boolean) => Promise<User>;
}

// Only the session is persisted (localStorage key "techparity-auth"); accounts and audits live in the API.
export const useAuth = create<AuthState>()(
  persist(
    (set, get) => ({
      token: null,
      user: null,
      users: [],

      login: async (email, password) => {
        const session = await api.login(email, password);
        useAudits.getState().reset();
        set({ token: session.token, user: session.user });
        return session.user;
      },

      register: async (data) => {
        const session = await api.register(data);
        useAudits.getState().reset();
        set({ token: session.token, user: session.user });
        return session.user;
      },

      logout: () => {
        useAudits.getState().reset();
        set({ token: null, user: null, users: [] });
      },

      refreshMe: async () => {
        if (!get().token) return;
        set({ user: await api.me() });
      },

      loadUsers: async () => set({ users: await api.listUsers() }),

      setUserActive: async (id, isActive) => {
        const updated = await api.setUserActive(id, isActive);
        set({ users: get().users.map((u) => (u.id === id ? updated : u)) });
        return updated;
      },
    }),
    {
      name: "techparity-auth",
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({ token: state.token, user: state.user }),
    },
  ),
);

registerAuthHooks({
  getToken: () => useAuth.getState().token,
  onSessionEnded: (reason) => {
    if (!useAuth.getState().token) return;
    useAuth.getState().logout();
    toast.error(reason);
  },
});

export const useIsAdmin = () => useAuth((s) => s.user?.role === "admin");

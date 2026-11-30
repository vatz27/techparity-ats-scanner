import { toast } from "sonner";
import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

import { api, registerAuthHooks } from "@/lib/api";
import type { AdminUser, AdminUserCreate, AdminUserInput, ProfileInput, RegisterInput, User } from "@/lib/types";
import { useAudits } from "@/store/audits";
import { useTalent } from "@/store/talent";

interface AuthState {
  token: string | null;
  user: User | null;
  users: AdminUser[];
  login: (email: string, password: string) => Promise<User>;
  register: (data: RegisterInput) => Promise<User>;
  logout: () => void;
  refreshMe: () => Promise<void>;
  updateMe: (data: ProfileInput) => Promise<User>;
  loadUsers: () => Promise<void>;
  createUser: (data: AdminUserCreate) => Promise<AdminUser>;
  updateUser: (id: number, data: AdminUserInput) => Promise<AdminUser>;
  deleteUser: (id: number) => Promise<void>;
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
        useTalent.getState().reset();
        set({ token: session.token, user: session.user });
        return session.user;
      },

      register: async (data) => {
        const session = await api.register(data);
        useAudits.getState().reset();
        useTalent.getState().reset();
        set({ token: session.token, user: session.user });
        return session.user;
      },

      logout: () => {
        useAudits.getState().reset();
        useTalent.getState().reset();
        set({ token: null, user: null, users: [] });
      },

      refreshMe: async () => {
        if (!get().token) return;
        set({ user: await api.me() });
      },

      updateMe: async (data) => {
        const user = await api.updateMe(data);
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

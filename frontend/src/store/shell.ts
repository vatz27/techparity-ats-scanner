import { create } from "zustand";

const COLLAPSED_KEY = "techparity-sidebar-collapsed";
const GROUPS_KEY = "techparity-sidebar-closed-groups";

function read<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw === null ? fallback : (JSON.parse(raw) as T);
  } catch {
    return fallback;
  }
}

function write(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // blocked storage: the choice holds for this visit
  }
}

/** App shell UI state: the desktop sidebar's icon-rail mode, the phone drawer, and which nav groups are folded. */
interface ShellState {
  /** Desktop (lg and up): the sidebar shows icons only. Remembered. */
  collapsed: boolean;
  /** Below lg: the sidebar is open as a drawer. */
  drawerOpen: boolean;
  /** Titles of the nav groups the person folded. Remembered. */
  closedGroups: string[];
  toggleCollapsed: () => void;
  setDrawerOpen: (open: boolean) => void;
  toggleGroup: (title: string) => void;
}

export const useShell = create<ShellState>()((set, get) => ({
  collapsed: read(COLLAPSED_KEY, false),
  drawerOpen: false,
  closedGroups: read<string[]>(GROUPS_KEY, []),
  toggleCollapsed: () => {
    const collapsed = !get().collapsed;
    write(COLLAPSED_KEY, collapsed);
    set({ collapsed });
  },
  setDrawerOpen: (drawerOpen) => set({ drawerOpen }),
  toggleGroup: (title) => {
    const closed = get().closedGroups;
    const closedGroups = closed.includes(title) ? closed.filter((t) => t !== title) : [...closed, title];
    write(GROUPS_KEY, closedGroups);
    set({ closedGroups });
  },
}));

/** True at the lg breakpoint and up, where the sidebar is docked rather than a drawer. */
export const isDesktop = () => typeof window !== "undefined" && window.matchMedia("(min-width: 1024px)").matches;

/** The sidebar toggle (button and Cmd/Ctrl+B): fold to icons on a desktop, open or close the drawer on a phone. */
export function toggleSidebar() {
  const shell = useShell.getState();
  if (isDesktop()) shell.toggleCollapsed();
  else shell.setDrawerOpen(!shell.drawerOpen);
}

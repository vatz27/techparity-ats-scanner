import { create } from "zustand";

/** Light or dark UI. Light is the default; a first visit follows the OS setting until the person picks one. */
export type Theme = "light" | "dark";

/** localStorage key; index.html reads the same key before first paint so the page never flashes the other theme. */
export const THEME_KEY = "techparity-theme";

function systemTheme(): Theme {
  try {
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  } catch {
    return "light";
  }
}

/** The stored choice, else the OS preference. */
export function initialTheme(): Theme {
  try {
    const stored = localStorage.getItem(THEME_KEY);
    if (stored === "light" || stored === "dark") return stored;
  } catch {
    // blocked storage: fall through to the OS preference
  }
  return typeof window === "undefined" ? "light" : systemTheme();
}

function apply(theme: Theme) {
  if (typeof document !== "undefined") document.documentElement.dataset.theme = theme;
}

interface ThemeState {
  theme: Theme;
  setTheme: (theme: Theme) => void;
  toggle: () => void;
}

export const useTheme = create<ThemeState>()((set, get) => ({
  theme: initialTheme(),
  setTheme: (theme) => {
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      // the choice still holds for this tab
    }
    apply(theme);
    set({ theme });
  },
  toggle: () => get().setTheme(get().theme === "dark" ? "light" : "dark"),
}));

apply(useTheme.getState().theme);

import { create } from "zustand";

import { SIDE_HOME, type Side } from "@/lib/sides";

/** Which side of the product the app shows: a job seeker building and checking resumes, or an employer hiring. */
export type Mode = Side;

const KEY = "techparity-mode";

/** The home page of each mode; switching mode goes there. */
export const MODE_HOME: Record<Mode, string> = SIDE_HOME;

function readMode(): Mode {
  try {
    return localStorage.getItem(KEY) === "employer" ? "employer" : "seeker";
  } catch {
    return "seeker"; // private window or blocked storage: start as a seeker
  }
}

interface ModeState {
  mode: Mode;
  setMode: (mode: Mode) => void;
}

export const useMode = create<ModeState>()((set) => ({
  mode: readMode(),
  setMode: (mode) => {
    try {
      localStorage.setItem(KEY, mode);
    } catch {
      // the choice still holds for this tab
    }
    set({ mode });
  },
}));

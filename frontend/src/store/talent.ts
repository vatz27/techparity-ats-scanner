import { create } from "zustand";

import type { Threshold } from "@/lib/talent";
import { talentApi } from "@/lib/talentApi";
import type { CandidateDetail, CandidateStatus, MatchOut, PoolOut, PoolResume, UploadOut } from "@/lib/talentTypes";

const BLIND_KEY = "techparity-talent-blind";

function readBlind(): boolean {
  try {
    return localStorage.getItem(BLIND_KEY) !== "off";
  } catch {
    return true;
  }
}

function writeBlind(on: boolean) {
  try {
    localStorage.setItem(BLIND_KEY, on ? "on" : "off");
  } catch {
    // storage blocked: the toggle still works for this session
  }
}

export interface MatchJd {
  title: string;
  jd_text: string;
  /** the job's location, when matching a Hiring Hub job */
  location?: string;
}

interface TalentState {
  pool: PoolOut | null;
  poolLoading: boolean;
  /** last JD that was matched, kept so the page can come back to its results */
  lastJd: MatchJd | null;
  result: MatchOut | null;
  matching: boolean;
  /** detail cache for the last JD, by resume id */
  details: Record<number, CandidateDetail>;
  /** names hidden as "Candidate #id" until shortlisted; ON by default */
  blind: boolean;
  threshold: Threshold;

  loadPool: () => Promise<PoolOut>;
  upload: (files: File[], origin: string, consent: boolean, jobId?: number | null) => Promise<UploadOut>;
  updateResume: (id: number, patch: { status?: CandidateStatus; notes?: string }) => Promise<PoolResume>;
  removeResume: (id: number) => Promise<void>;
  removeAll: () => Promise<void>;
  runMatch: (jd: MatchJd) => Promise<MatchOut>;
  loadDetail: (id: number) => Promise<CandidateDetail>;
  clearResult: () => void;
  setBlind: (on: boolean) => void;
  setThreshold: (t: Threshold) => void;
  reset: () => void;
}

const initial = {
  pool: null,
  poolLoading: false,
  lastJd: null,
  result: null,
  matching: false,
  details: {},
  threshold: 80 as Threshold,
};

// All Talent Match reads and writes go through this store; pages never call talentApi directly.
export const useTalent = create<TalentState>()((set, get) => ({
  ...initial,
  blind: readBlind(),

  loadPool: async () => {
    set({ poolLoading: true });
    try {
      const pool = await talentApi.pool();
      set({ pool });
      return pool;
    } finally {
      set({ poolLoading: false });
    }
  },

  upload: async (files, origin, consent, jobId) => {
    const out = await talentApi.upload(files, origin, consent, jobId);
    // New or updated resumes change every ranking, so the old match result is stale.
    set({ result: null, details: {} });
    await get().loadPool().catch(() => undefined);
    return out;
  },

  updateResume: async (id, patch) => {
    const updated = await talentApi.update(id, patch);
    const { pool, result, details } = get();
    set({
      pool: pool && { ...pool, resumes: pool.resumes.map((r) => (r.id === id ? updated : r)) },
      result: result && {
        ...result,
        candidates: result.candidates.map((c) => (c.resume_id === id ? { ...c, status: updated.status } : c)),
      },
      details: details[id] ? { ...details, [id]: { ...details[id], resume: updated } } : details,
    });
    return updated;
  },

  removeResume: async (id) => {
    await talentApi.remove(id);
    const { pool, result, details } = get();
    const rest = { ...details };
    delete rest[id];
    set({
      pool: pool && {
        ...pool,
        total: Math.max(0, pool.total - 1),
        resumes: pool.resumes.filter((r) => r.id !== id),
      },
      result: result && { ...result, candidates: result.candidates.filter((c) => c.resume_id !== id) },
      details: rest,
    });
  },

  removeAll: async () => {
    await talentApi.removeAll();
    const pool = get().pool;
    set({ pool: pool && { ...pool, total: 0, by_origin: {}, resumes: [] }, result: null, details: {} });
  },

  runMatch: async (jd) => {
    set({ matching: true, lastJd: jd });
    try {
      const result = await talentApi.match({ jd_text: jd.jd_text, title: jd.title.trim() || undefined, location: jd.location || undefined });
      set({ result, details: {} });
      return result;
    } finally {
      set({ matching: false });
    }
  },

  loadDetail: async (id) => {
    const cached = get().details[id];
    if (cached) return cached;
    const jd = get().lastJd;
    if (!jd) throw new Error("Run a match first");
    const detail = await talentApi.detail(id, jd.jd_text);
    set({ details: { ...get().details, [id]: detail } });
    return detail;
  },

  clearResult: () => set({ result: null, details: {} }),

  setBlind: (on) => {
    writeBlind(on);
    set({ blind: on });
  },

  setThreshold: (threshold) => set({ threshold }),

  reset: () => set({ ...initial }),
}));

import { create } from "zustand";

import { api } from "@/lib/api";
import type { Audit, AuditInput, AuditSummary, CoverLetter, EditSource, ResumeEdit, SkillAnswer } from "@/lib/types";

interface AuditsState {
  summaries: AuditSummary[];
  summariesLoaded: boolean;
  byId: Record<number, Audit>;
  loadSummaries: () => Promise<void>;
  loadAudit: (id: number) => Promise<Audit>;
  createAudit: (input: AuditInput) => Promise<Audit>;
  autoMerge: (id: number) => Promise<{ audit: Audit; added: string[] }>;
  rescan: (id: number) => Promise<Audit>;
  applyEdits: (id: number, edits: ResumeEdit[], source: EditSource) => Promise<Audit>;
  saveAnswers: (id: number, answers: SkillAnswer[]) => Promise<Audit>;
  deleteAudit: (id: number) => Promise<void>;
  /** A cover letter draft from a version's saved evidence; read-only, so nothing in the store changes. */
  coverLetter: (id: number, label: string) => Promise<CoverLetter>;
  reset: () => void;
}

const initial = { summaries: [], summariesLoaded: false, byId: {} };

// All audit reads and writes go through this store (NFR-MAINT-01); pages never call the API for audits directly.
export const useAudits = create<AuditsState>()((set, get) => ({
  ...initial,

  loadSummaries: async () => {
    // Always the signed-in user's own audits: resumes are private, admins included.
    const summaries = await api.listAudits();
    set({ summaries, summariesLoaded: true });
  },

  loadAudit: async (id) => {
    const audit = await api.getAudit(id);
    set({ byId: { ...get().byId, [id]: audit } });
    return audit;
  },

  createAudit: async (input) => {
    const audit = await api.createAudit(input);
    set({ byId: { ...get().byId, [audit.id]: audit }, summariesLoaded: false });
    return audit;
  },

  autoMerge: async (id) => {
    const result = await api.autoMerge(id);
    set({ byId: { ...get().byId, [id]: result.audit }, summariesLoaded: false });
    return result;
  },

  rescan: async (id) => {
    const audit = await api.rescan(id);
    set({ byId: { ...get().byId, [id]: audit }, summariesLoaded: false });
    return audit;
  },

  applyEdits: async (id, edits, source) => {
    const audit = await api.applyEdits(id, edits, source);
    set({ byId: { ...get().byId, [id]: audit }, summariesLoaded: false });
    return audit;
  },

  saveAnswers: async (id, answers) => {
    const audit = await api.saveAnswers(id, answers);
    set({ byId: { ...get().byId, [id]: audit } });
    return audit;
  },

  deleteAudit: async (id) => {
    await api.deleteAudit(id);
    const { [id]: _removed, ...rest } = get().byId;
    set({ byId: rest, summaries: get().summaries.filter((s) => s.id !== id) });
  },

  coverLetter: (id, label) => api.coverLetter(id, label),

  reset: () => set(initial),
}));

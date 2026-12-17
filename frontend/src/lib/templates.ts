// The 28 resume templates and the ATS-aware recommendation, ported from Profiletemplate (web/app/lib/templates.ts).
import { primaryLevel, type DOMAINS, type LEVELS } from "./resumeData";
import type { ResumeData } from "./resumeTypes";

export type Layout = "side" | "sideR" | "band" | "single";
export type SkillStyle = "pills" | "list" | "inline";
export type Domain = (typeof DOMAINS)[number];
export type Level = (typeof LEVELS)[number];

/**
 * A template is a combination of design tokens:
 *  layout – page structure; hd – header style; hs – section heading style; sb – sidebar style; bx – body extras.
 * `ats` is the template's ATS-friendliness (single column, plain headings and no graphics score highest).
 */
export interface Template {
  id: string;
  name: string;
  tag: string;
  layout: Layout;
  hd: string;
  hs: string;
  sb?: string;
  bx?: string;
  skills: SkillStyle;
  accent: string;
  font: string;
  ats: number;
  avatar?: boolean;
  kpis?: boolean;
  domains: Domain[] | "all";
  levels: Level[] | "all";
}

export const TEMPLATES: Template[] = [
  { id: "clarity", name: "Clarity ATS", tag: "Clean single column · 100% ATS-safe", layout: "single", hd: "hd-plain", hs: "hs-rule", skills: "inline", accent: "#1F2A44", font: "Inter", ats: 100, domains: "all", levels: "all" },
  { id: "nimbus", name: "Nimbus", tag: "Clean modern · ATS-friendly", layout: "single", hd: "hd-plain", hs: "hs-line", skills: "pills", accent: "#4f46e5", font: "Inter", ats: 93, domains: ["Technology", "Engineering"], levels: ["Fresher", "Experienced"] },
  { id: "aurora", name: "Aurora", tag: "Gradient sidebar · modern tech", layout: "side", hd: "", hs: "hs-line", sb: "sb-night", skills: "pills", accent: "#7c6cff", font: "Inter", ats: 76, avatar: true, domains: ["Technology"], levels: ["Experienced", "Manager"] },
  { id: "quantum", name: "Quantum", tag: "Bold header band · two column", layout: "band", hd: "hd-gradient", hs: "hs-under", skills: "pills", accent: "#2563eb", font: "Space Grotesk", ats: 82, domains: ["Technology", "Engineering"], levels: ["Experienced"] },
  { id: "atlas", name: "Atlas", tag: "Technical · monospace accents", layout: "side", hd: "", hs: "hs-mono", sb: "sb-slate", skills: "list", accent: "#f59e0b", font: "Inter", ats: 74, domains: ["Engineering", "Technology"], levels: ["Experienced", "Manager"] },
  { id: "orbit", name: "Orbit", tag: "Teal night sidebar · product teams", layout: "side", hd: "", hs: "hs-bar", sb: "sb-night", skills: "pills", accent: "#14b8a6", font: "Poppins", ats: 75, domains: ["Technology", "Creative & Design"], levels: ["Manager"] },
  { id: "summit", name: "Summit", tag: "Executive split header · tech leaders", layout: "single", hd: "hd-split", hs: "hs-bar", skills: "inline", accent: "#1d4ed8", font: "Inter", ats: 92, domains: ["Technology", "Engineering"], levels: ["Director & Executive", "Manager"] },
  { id: "ledger", name: "Ledger", tag: "Compact · numbers-first", layout: "single", hd: "hd-split", hs: "hs-under", skills: "inline", accent: "#047857", font: "Lora", ats: 94, domains: ["Finance", "Legal & Consulting"], levels: ["Experienced", "Manager"] },
  { id: "meridian", name: "Meridian", tag: "Consulting · right rail", layout: "sideR", hd: "", hs: "hs-bar", sb: "sb-grey", skills: "list", accent: "#0e7490", font: "Inter", ats: 84, domains: ["Finance", "Legal & Consulting"], levels: ["Manager", "Director & Executive"] },
  { id: "monolith", name: "Monolith", tag: "Luxury serif · gold rules", layout: "single", hd: "hd-center", hs: "hs-serif", skills: "inline", accent: "#a07c2c", font: "Playfair Display", ats: 90, domains: ["Finance", "Legal & Consulting", "HR & Operations"], levels: ["Director & Executive"] },
  { id: "boardroom", name: "Boardroom", tag: "Navy header · career timeline", layout: "band", hd: "hd-navy", hs: "hs-bar", bx: "bx-timeline", skills: "list", accent: "#c9a227", font: "Inter", ats: 80, domains: ["Sales & Marketing", "Finance", "Technology"], levels: ["Director & Executive", "Manager"] },
  { id: "regent", name: "Regent", tag: "Burgundy band · classic authority", layout: "band", hd: "hd-navy", hs: "hs-serif", skills: "inline", accent: "#9f1239", font: "Lora", ats: 85, domains: ["Legal & Consulting", "Finance"], levels: ["Director & Executive"] },
  { id: "pulse", name: "Pulse", tag: "Calm teal · clinical clarity", layout: "side", hd: "", hs: "hs-dot", sb: "sb-tint", skills: "list", accent: "#0d9488", font: "Inter", ats: 80, avatar: true, domains: ["Healthcare"], levels: ["Experienced", "Fresher"] },
  { id: "sage", name: "Sage", tag: "Soft serif sidebar · care & research", layout: "side", hd: "", hs: "hs-caps", sb: "sb-grey", skills: "list", accent: "#15803d", font: "Lora", ats: 85, domains: ["Healthcare", "Academic"], levels: ["Experienced", "Manager"] },
  { id: "compass", name: "Compass", tag: "Right rail · team leads", layout: "sideR", hd: "", hs: "hs-dot", sb: "sb-tint", skills: "list", accent: "#0284c7", font: "Inter", ats: 82, domains: ["Healthcare", "Education", "HR & Operations"], levels: ["Manager"] },
  { id: "canvas", name: "Canvas", tag: "Statement type · colour stripe", layout: "single", hd: "hd-statement", hs: "hs-period", bx: "bx-stripe", skills: "pills", accent: "#ff5a36", font: "Space Grotesk", ats: 70, domains: ["Creative & Design"], levels: ["Experienced", "Manager"] },
  { id: "prism", name: "Prism", tag: "Gradient · rounded cards", layout: "band", hd: "hd-rainbow", hs: "hs-gradtext", bx: "bx-cards", skills: "pills", accent: "#8b5cf6", font: "Poppins", ats: 68, domains: ["Creative & Design"], levels: ["Fresher", "Experienced"] },
  { id: "bloom", name: "Bloom", tag: "Playful right rail · portfolios", layout: "sideR", hd: "", hs: "hs-gradtext", sb: "sb-blush", skills: "pills", accent: "#db2777", font: "Poppins", ats: 72, domains: ["Creative & Design", "Education"], levels: ["Fresher"] },
  { id: "spark", name: "Spark", tag: "KPI tiles · impact-led", layout: "single", hd: "hd-card", hs: "hs-ink", skills: "pills", accent: "#f97316", font: "Poppins", ats: 86, kpis: true, domains: ["Sales & Marketing"], levels: ["Experienced", "Manager"] },
  { id: "catalyst", name: "Catalyst", tag: "Solid band + KPI tiles · revenue leaders", layout: "band", hd: "hd-band", hs: "hs-ink", skills: "pills", accent: "#ea580c", font: "Poppins", ats: 80, kpis: true, domains: ["Sales & Marketing"], levels: ["Manager", "Director & Executive"] },
  { id: "vertex", name: "Vertex", tag: "Bold colour sidebar · sales", layout: "side", hd: "", hs: "hs-under", sb: "sb-accent", skills: "pills", accent: "#be123c", font: "Inter", ats: 74, domains: ["Sales & Marketing"], levels: ["Experienced", "Manager"] },
  { id: "apex", name: "Apex", tag: "Results header · sales directors", layout: "single", hd: "hd-split", hs: "hs-ink", skills: "inline", accent: "#c2410c", font: "Inter", ats: 90, kpis: true, domains: ["Sales & Marketing", "Finance"], levels: ["Director & Executive"] },
  { id: "harbor", name: "Harbor", tag: "Soft cards · people-first", layout: "sideR", hd: "", hs: "hs-line", sb: "sb-blush", bx: "bx-boxed", skills: "pills", accent: "#e11d48", font: "Inter", ats: 79, domains: ["HR & Operations"], levels: ["Experienced", "Manager"] },
  { id: "metro", name: "Metro", tag: "Gradient band · operations", layout: "band", hd: "hd-gradient", hs: "hs-bar", skills: "list", accent: "#0f766e", font: "Inter", ats: 81, domains: ["HR & Operations", "Engineering"], levels: ["Manager"] },
  { id: "linen", name: "Linen", tag: "Centered serif · calm & classic", layout: "single", hd: "hd-center", hs: "hs-under", skills: "inline", accent: "#57534e", font: "Lora", ats: 95, domains: ["HR & Operations", "Education", "Legal & Consulting"], levels: ["Experienced"] },
  { id: "scholar", name: "Scholar", tag: "Classic CV · research", layout: "single", hd: "hd-center", hs: "hs-caps", skills: "inline", accent: "#7f1d1d", font: "Lora", ats: 96, domains: ["Academic", "Education"], levels: ["Experienced", "Manager", "Fresher"] },
  { id: "fresh", name: "Fresh", tag: "Friendly header · timeline", layout: "band", hd: "hd-soft", hs: "hs-plain", bx: "bx-timeline", skills: "pills", accent: "#0ea5e9", font: "Poppins", ats: 83, avatar: true, domains: ["Technology", "Engineering", "Creative & Design", "Sales & Marketing"], levels: ["Fresher"] },
  { id: "graduate", name: "Graduate", tag: "Projects-first · ATS-safe for freshers", layout: "single", hd: "hd-card", hs: "hs-dot", skills: "pills", accent: "#7c3aed", font: "Inter", ats: 93, domains: "all", levels: ["Fresher"] },
];

const BY_ID: Record<string, Template> = Object.fromEntries(TEMPLATES.map((t) => [t.id, t]));

/** Templates are previewed in Clarity until the person picks one. */
export const DEFAULT_TEMPLATE = "clarity";

export function getTemplate(id: string | null | undefined): Template {
  return BY_ID[id ?? ""] ?? (BY_ID[DEFAULT_TEMPLATE] as Template);
}

export const hasTemplate = (id: string | null | undefined) => !!id && id in BY_ID;

/** Accent swatches offered after the template's own accent. */
export const ACCENTS = ["#5b4cf5", "#2563eb", "#0ea5e9", "#0d9488", "#047857", "#f59e0b", "#e11d48", "#db2777", "#111827"];
export const FONTS = ["Template default", "Inter", "Poppins", "Space Grotesk", "Lora", "Playfair Display", "Arial"];

export const fitsDomain = (t: Template, d?: string) => t.domains === "all" || (!!d && (t.domains as string[]).includes(d));
export const fitsLevel = (t: Template, l?: string) => t.levels === "all" || (!!l && (t.levels as string[]).includes(l));

/** Badge tone for a template's ATS score: 90+ good, 78+ fair, otherwise neutral. */
export const templateTone = (ats: number): "good" | "fair" | "neutral" => (ats >= 90 ? "good" : ats >= 78 ? "fair" : "neutral");

export interface TemplateRecommendation {
  id: string;
  template: Template;
  score: number;
  reasons: string[];
  atsPick: boolean;
}

/**
 * Ranks templates for a resume after the ATS check. The weaker the ATS score, the more the ranking favours ATS-safe
 * (single-column, plain) designs; the domain and career level then pick the best-suited look. The first three
 * templates scoring ATS 85+ within the top 12 are the "ATS picks".
 */
export function recommendTemplates(
  data: Pick<ResumeData, "domain" | "level">,
  analysis?: { level?: string; ats?: { score: number } } | null,
): TemplateRecommendation[] {
  const level = primaryLevel(data.level) || analysis?.level || "";
  const atsScore = analysis?.ats?.score ?? 70;
  const atsWeight = atsScore < 60 ? 0.7 : atsScore < 80 ? 0.5 : 0.3;
  const ranked = TEMPLATES.map((t) => {
    const reasons: string[] = [];
    let score = t.ats * atsWeight;
    if (t.domains !== "all" && fitsDomain(t, data.domain)) {
      score += 35;
      reasons.push(`Built for ${data.domain}`);
    } else if (t.domains === "all") {
      score += 18;
      reasons.push("Works for every domain");
    }
    if (t.levels !== "all" && fitsLevel(t, level)) {
      score += 28;
      reasons.push(`Suits ${level} profiles`);
    } else if (t.levels === "all") score += 12;
    if (t.ats >= 90) reasons.push(`ATS-safe layout (${t.ats}/100)`);
    else if (t.ats < 75) reasons.push("Design-forward — best for direct applications");
    if (atsScore < 70 && t.layout === "single") score += 8;
    return { id: t.id, template: t, score: Math.round(score * 10) / 10, reasons, atsPick: false };
  }).sort((a, b) => b.score - a.score);
  const picks = new Set(
    ranked
      .slice(0, 12)
      .filter((r) => r.template.ats >= 85)
      .slice(0, 3)
      .map((r) => r.id),
  );
  return ranked.map((r) => ({ ...r, atsPick: picks.has(r.id) }));
}

/** The (up to) three ATS picks, best first. */
export const atsPicks = (recs: TemplateRecommendation[]) => recs.filter((r) => r.atsPick);

export interface TemplateFilter {
  level: string;
  domain: string;
  atsOnly: boolean;
}

export function filterTemplates<T extends { template: Template }>(list: T[], f: TemplateFilter): T[] {
  return list.filter(
    ({ template: t }) =>
      (f.level === "All" || fitsLevel(t, f.level)) && (f.domain === "All" || fitsDomain(t, f.domain)) && (!f.atsOnly || t.ats >= 85),
  );
}

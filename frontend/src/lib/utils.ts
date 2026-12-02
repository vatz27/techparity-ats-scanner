import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

import type { TermStatus } from "./types";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export type Tone = "good" | "fair" | "poor";

export function scoreTone(score: number): Tone {
  if (score >= 75) return "good";
  if (score >= 50) return "fair";
  return "poor";
}

/** Fit bands shared by new seeker and employer views: strong >= 80, good >= 65, fair >= 50, low below. scoreTone keeps
 * its older 75/50 split for the existing colour scale. */
export const FIT_BANDS = { strong: 80, good: 65, fair: 50 } as const;

export type FitBand = "strong" | "good" | "fair" | "low";

export function fitBand(score: number): FitBand {
  if (score >= FIT_BANDS.strong) return "strong";
  if (score >= FIT_BANDS.good) return "good";
  if (score >= FIT_BANDS.fair) return "fair";
  return "low";
}

export const fitBandLabel: Record<FitBand, string> = { strong: "Strong fit", good: "Good fit", fair: "Fair fit", low: "Low fit" };

/** Badge tone for a fit band. */
export const fitBandTone: Record<FitBand, "good" | "indigo" | "fair" | "poor"> = { strong: "good", good: "indigo", fair: "fair", low: "poor" };

/** Text colour for a score, from the status tokens: AA on the surface and on its own tint, in both themes. */
export const toneText: Record<Tone, string> = {
  good: "text-success-fg",
  fair: "text-warning-fg",
  poor: "text-danger-fg",
};

/** Fill for a score (bars, rings), as a CSS colour for an inline style; follows the theme. */
export const toneHex: Record<Tone, string> = {
  good: "rgb(var(--tp-success))",
  fair: "rgb(var(--tp-warning))",
  poor: "rgb(var(--tp-danger))",
};

export const toneLabel: Record<Tone, string> = {
  good: "Strong alignment",
  fair: "Partial alignment",
  poor: "Weak alignment",
};

export const statusLabel: Record<TermStatus, string> = {
  exact: "Matched",
  implicit: "Implicit",
  missing: "Missing",
};

export function formatDate(iso: string, withTime = false): string {
  return new Date(iso).toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}),
  });
}

/** Lines present in `next` but not in `prev`, for highlighting what a version added. */
export function addedLines(prev: string | undefined, next: string): Set<string> {
  if (prev === undefined) return new Set();
  const before = new Set(prev.split("\n").map((line) => line.trim()));
  return new Set(
    next
      .split("\n")
      .map((line) => line.trim())
      .filter((line) => line && !before.has(line)),
  );
}

export function slugify(value: string): string {
  return value
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "")
    .slice(0, 60);
}

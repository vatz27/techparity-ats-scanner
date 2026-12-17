// Score colours for the audit report, from the design tokens so they read in the light and the dark theme.
// lib/utils' toneText/toneHex hold the same values; these names are the report's.

import { PASTEL_ROTATION, type Pastel } from "@/components/ui/pastel";

import type { Tone } from "./utils";

/** Text colour for a score: the status "ink", AA on the surface and on its own tint. */
export const toneInk: Record<Tone, string> = {
  good: "text-success-fg",
  fair: "text-warning-fg",
  poor: "text-danger-fg",
};

/** Bar and ring fill for a score, as a CSS colour (for an inline style). */
export const toneFill: Record<Tone, string> = {
  good: "rgb(var(--tp-success))",
  fair: "rgb(var(--tp-warning))",
  poor: "rgb(var(--tp-danger))",
};

/** SVG stroke class for a score ring. */
export const toneStroke: Record<Tone, string> = {
  good: "stroke-success",
  fair: "stroke-warning",
  poor: "stroke-danger",
};

export type { Pastel } from "@/components/ui/pastel";
export { pastelChip } from "@/components/ui/pastel";

/** A callout box on a pastel tint: soft border, tint, body text in the ink. */
export const pastelCallout: Record<Pastel, string> = {
  lavender: "border-pastel-lavender-ink/20 bg-pastel-lavender text-pastel-lavender-ink",
  mint: "border-pastel-mint-ink/20 bg-pastel-mint text-pastel-mint-ink",
  peach: "border-pastel-peach-ink/20 bg-pastel-peach text-pastel-peach-ink",
  sky: "border-pastel-sky-ink/20 bg-pastel-sky text-pastel-sky-ink",
  butter: "border-pastel-butter-ink/25 bg-pastel-butter text-pastel-butter-ink",
  rose: "border-pastel-rose-ink/20 bg-pastel-rose text-pastel-rose-ink",
};

/** Rotating pastels for a list of names (category chips), so neighbours differ. */
export const pastelAt = (index: number): Pastel => PASTEL_ROTATION[index % PASTEL_ROTATION.length]!;

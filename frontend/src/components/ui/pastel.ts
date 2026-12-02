/** TechParity's pastel palette as Tailwind class strings (full names, so Tailwind finds them). Tokens: index.css. */
export type Pastel = "lavender" | "mint" | "peach" | "sky" | "butter" | "rose";

/** Order for rotating accents (stat cards). */
export const PASTEL_ROTATION: Pastel[] = ["lavender", "mint", "peach", "sky", "butter", "rose"];

/** Tint with its ink: chips, pills, icon circles. */
export const pastelChip: Record<Pastel, string> = {
  lavender: "bg-pastel-lavender text-pastel-lavender-ink",
  mint: "bg-pastel-mint text-pastel-mint-ink",
  peach: "bg-pastel-peach text-pastel-peach-ink",
  sky: "bg-pastel-sky text-pastel-sky-ink",
  butter: "bg-pastel-butter text-pastel-butter-ink",
  rose: "bg-pastel-rose text-pastel-rose-ink",
};

/** Thin tint line (a nav group's sub-item rail). */
export const pastelStrip: Record<Pastel, string> = {
  lavender: "border-pastel-lavender-ink/30",
  mint: "border-pastel-mint-ink/30",
  peach: "border-pastel-peach-ink/30",
  sky: "border-pastel-sky-ink/30",
  butter: "border-pastel-butter-ink/30",
  rose: "border-pastel-rose-ink/30",
};

/** Solid ink, for a small dot. */
export const pastelDot: Record<Pastel, string> = {
  lavender: "bg-pastel-lavender-ink",
  mint: "bg-pastel-mint-ink",
  peach: "bg-pastel-peach-ink",
  sky: "bg-pastel-sky-ink",
  butter: "bg-pastel-butter-ink",
  rose: "bg-pastel-rose-ink",
};

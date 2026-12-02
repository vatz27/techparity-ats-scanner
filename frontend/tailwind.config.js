/** @type {import('tailwindcss').Config} */

/** A token from src/index.css as a Tailwind colour that keeps alpha support (bg-primary/10). */
const token = (name) => `rgb(var(--tp-${name}) / <alpha-value>)`;

/** Solid fill, text-on-tint and tint for one status: bg-success, text-success-fg, bg-success-soft. */
const status = (name) => ({ DEFAULT: token(name), fg: token(`${name}-fg`), soft: token(`${name}-soft`) });

export default {
  darkMode: ["selector", '[data-theme="dark"]'],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
        /** The "skora" wordmark only. */
        brand: ["Manrope", "Inter", "ui-sans-serif", "sans-serif"],
      },
      colors: {
        // Surfaces and lines
        canvas: token("canvas"),
        surface: token("surface"),
        subtle: token("subtle"),
        overlay: token("overlay"),
        line: { DEFAULT: token("line"), strong: token("line-strong") },
        // Text levels: text-fg (headings), text-body, text-muted, text-faint
        fg: token("fg"),
        body: token("body"),
        muted: { DEFAULT: token("muted"), foreground: token("muted") },
        faint: token("faint"),
        link: token("link"),
        // Brand
        primary: {
          DEFAULT: token("primary"),
          hover: token("primary-hover"),
          fg: token("on-primary"),
          foreground: token("on-primary"),
          soft: token("primary-soft"),
          "soft-fg": token("primary-soft-fg"),
        },
        // Skora pastels: bg-pastel-mint + text-pastel-mint-ink, and so on (index.css).
        pastel: Object.fromEntries(
          ["lavender", "mint", "peach", "sky", "butter", "rose"].flatMap((name) => [
            [name, token(`pastel-${name}`)],
            [`${name}-ink`, token(`pastel-${name}-ink`)],
          ]),
        ),
        // Status
        success: status("success"),
        warning: status("warning"),
        danger: status("danger"),
        info: status("info"),
        neutral: { fg: token("neutral-fg"), soft: token("subtle") },
        // Names older components still use, pointed at the new tokens.
        border: token("line"),
        input: token("line-strong"),
        ring: token("primary"),
        background: token("canvas"),
        foreground: token("fg"),
        card: { DEFAULT: token("surface"), foreground: token("fg") },
        destructive: { DEFAULT: token("danger"), foreground: token("on-primary") },
      },
      borderRadius: { xl: "0.75rem", lg: "0.625rem", md: "0.5rem", sm: "0.375rem" },
      boxShadow: {
        card: "var(--tp-shadow-card)",
        pop: "var(--tp-shadow-pop)",
      },
      keyframes: {
        shimmer: { "0%": { transform: "translateX(-100%)" }, "100%": { transform: "translateX(100%)" } },
        "gradient-x": { "0%, 100%": { backgroundPosition: "0% 50%" }, "50%": { backgroundPosition: "100% 50%" } },
        "blur-fade": {
          "0%": { opacity: "0", filter: "blur(6px)", transform: "translateY(8px)" },
          "100%": { opacity: "1", filter: "blur(0)", transform: "translateY(0)" },
        },
      },
      animation: {
        shimmer: "shimmer 2.4s ease-in-out infinite",
        "gradient-x": "gradient-x 6s ease infinite",
        "blur-fade": "blur-fade 0.6s ease-out both",
      },
    },
  },
  plugins: [],
};

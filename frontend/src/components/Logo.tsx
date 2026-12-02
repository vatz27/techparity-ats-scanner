import { Link } from "react-router-dom";

import { focusRing } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/** The four ring colours (index.css --tp-brand-*), clockwise from the top: a score gauge with one segment to fill. */
const RING = [
  { color: "rgb(var(--tp-brand-green))", length: 18, angle: -82 },
  { color: "rgb(var(--tp-brand-blue))", length: 18, angle: 8 },
  { color: "rgb(var(--tp-brand-pink))", length: 18, angle: 98 },
  { color: "rgb(var(--tp-brand-amber))", length: 11, angle: 188 },
];

/** Skora's mark: a four-colour score ring around a dot. Decorative unless given a label. */
export function SkoraMark({ size = 32, label }: { size?: number; label?: string }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      className="shrink-0"
    >
      {RING.map((s) => (
        <circle
          key={s.color}
          cx="32"
          cy="32"
          r="20"
          fill="none"
          stroke={s.color}
          strokeWidth="9"
          strokeLinecap="round"
          strokeDasharray={`${s.length} 200`}
          transform={`rotate(${s.angle} 32 32)`}
        />
      ))}
      <circle cx="32" cy="32" r="6" fill="rgb(var(--tp-brand-green))" />
    </svg>
  );
}

/** Skora's mark and name. `compact` shows the mark alone, for the folded sidebar on a desktop. */
export function Logo({ compact = false, nameFromSm = false }: { compact?: boolean; /** hide the name on a phone (busy top bar) */ nameFromSm?: boolean }) {
  return (
    <Link to="/" aria-label="Skora home" className={cn("flex items-center gap-2 rounded-md text-fg hover:no-underline", focusRing)}>
      <SkoraMark size={32} />
      <span
        className={cn(
          "font-brand text-[1.35rem] font-extrabold leading-none tracking-[-0.04em]",
          compact && "lg:sr-only",
          nameFromSm && "max-sm:sr-only",
        )}
      >
        skora
      </span>
    </Link>
  );
}

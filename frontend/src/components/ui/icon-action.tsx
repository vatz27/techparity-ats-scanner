import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { cn } from "@/lib/utils";

import { focusRing } from "./button";

const base =
  "inline-flex size-8 shrink-0 items-center justify-center rounded-md text-muted transition-colors hover:bg-subtle hover:text-fg " +
  `${focusRing} [&_svg]:size-4`;

const tones = {
  default: "",
  primary: "text-link hover:bg-primary-soft hover:text-primary-soft-fg",
  danger: "hover:bg-danger-soft hover:text-danger-fg",
} as const;

/** A tooltip shown on hover and keyboard focus. Decorative for screen readers: the control carries the aria-label. */
export function Tooltip({ label, children, align = "center" }: { label: string; children: ReactNode; align?: "center" | "end" }) {
  return (
    <span className="group/tip relative inline-flex">
      {children}
      <span
        aria-hidden
        className={cn(
          "pointer-events-none absolute bottom-full z-30 mb-1.5 whitespace-nowrap rounded-md bg-fg px-2 py-1 text-xs font-medium text-surface opacity-0 shadow-pop",
          "transition-opacity delay-150 group-focus-within/tip:opacity-100 group-hover/tip:opacity-100",
          align === "center" ? "left-1/2 -translate-x-1/2" : "right-0",
        )}
      >
        {label}
      </span>
    </span>
  );
}

type IconActionProps = {
  /** Read by screen readers and shown as the tooltip. */
  label: string;
  icon: ReactNode;
  tone?: keyof typeof tones;
  /** Small text after the icon, such as a count. */
  extra?: ReactNode;
  align?: "center" | "end";
} & ({ to: string; onClick?: never; disabled?: never } | { to?: never; onClick: () => void; disabled?: boolean });

/** An icon-only table action: a link (`to`) or a button (`onClick`), with a tooltip and aria-label. */
export function IconAction({ label, icon, tone = "default", extra, align, to, onClick, disabled }: IconActionProps) {
  const className = cn(base, tones[tone], extra != null && "w-auto gap-1 px-2 text-xs font-semibold tabular-nums", disabled && "opacity-40 hover:bg-transparent");
  const content = (
    <>
      {icon}
      {extra}
    </>
  );
  return (
    <Tooltip label={label} align={align}>
      {to ? (
        <Link to={to} aria-label={label} className={className}>
          {content}
        </Link>
      ) : (
        <button type="button" aria-label={label} aria-disabled={disabled || undefined} className={className} onClick={disabled ? undefined : onClick}>
          {content}
        </button>
      )}
    </Tooltip>
  );
}

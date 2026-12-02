import type { ReactNode } from "react";

import { CardDescription, CardHeader, CardTitle, Progress } from "@/components/ui/primitives";
import { pastelChip, toneFill, toneInk, type Pastel } from "@/lib/reportTone";
import { cn, scoreTone } from "@/lib/utils";

/** A small rounded tile holding a section's icon on its pastel tint. */
export function IconChip({ tone, children, className }: { tone: Pastel; children: ReactNode; className?: string }) {
  return (
    <span aria-hidden className={cn("flex size-9 shrink-0 items-center justify-center rounded-lg [&_svg]:size-[18px]", pastelChip[tone], className)}>
      {children}
    </span>
  );
}

/** The header every report section card uses: pastel icon chip, title, one-line description, actions on the right. */
export function SectionHeader({
  icon,
  tone,
  title,
  description,
  actions,
  className,
  iconClassName,
}: {
  icon: ReactNode;
  tone: Pastel;
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  className?: string;
  /** Extra classes for the icon tile, e.g. bg-surface on a card that is itself tinted. */
  iconClassName?: string;
}) {
  return (
    <CardHeader actions={actions} className={className}>
      <div className="flex min-w-0 items-start gap-3">
        <IconChip tone={tone} className={iconClassName}>
          {icon}
        </IconChip>
        <div className="min-w-0 space-y-1 pt-0.5">
          <CardTitle className="flex flex-wrap items-center gap-2">{title}</CardTitle>
          {description && <CardDescription>{description}</CardDescription>}
        </div>
      </div>
    </CardHeader>
  );
}

/** Label, score and a bar coloured by the score's tone. */
export function ScoreMeter({ label, value, display, pct, hint }: { label: ReactNode; value?: number; display?: string; pct?: number; hint?: ReactNode }) {
  const shown = pct ?? value ?? 0;
  const tone = scoreTone(shown);
  const text = display ?? `${value}%`;
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <span className="font-medium text-body">{label}</span>
        <span className={cn("font-semibold tabular-nums", toneInk[tone])}>{text}</span>
      </div>
      <Progress value={shown} color={toneFill[tone]} label={`${typeof label === "string" ? label : ""} ${text}`.trim()} />
      {hint && <p className="text-xs text-muted">{hint}</p>}
    </div>
  );
}

/** Small uppercase heading inside a card. */
export const Eyebrow = ({ children, className }: { children: ReactNode; className?: string }) => (
  <h3 className={cn("text-xs font-semibold uppercase tracking-wide text-muted", className)}>{children}</h3>
);

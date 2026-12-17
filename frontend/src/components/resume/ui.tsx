// Small building blocks shared by the resume builder, Resume review and the audit report's resume sections.
import { X } from "lucide-react";
import { useEffect, useId, useRef, type ButtonHTMLAttributes, type ReactNode } from "react";

import { Button, focusRing } from "@/components/ui/button";
import type { BadgeTone } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";

/** A toggle pill (a filter, a resume source, an ATS pick). */
export function Chip({ on, className, type = "button", ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { on?: boolean }) {
  return (
    <button
      type={type}
      aria-pressed={on}
      className={cn(
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-3 py-1.5 text-xs font-semibold transition-colors [&_svg]:size-3.5 [&_svg]:shrink-0",
        focusRing,
        on ? "border-primary/30 bg-primary-soft text-primary-soft-fg" : "border-line-strong bg-surface text-body hover:bg-subtle hover:text-fg",
        className,
      )}
      {...props}
    />
  );
}

type Band = "good" | "fair" | "poor";
type FitBand = Band | "info" | "none";
const BAND_STROKE: Record<FitBand, string> = {
  good: "stroke-success",
  fair: "stroke-warning",
  poor: "stroke-danger",
  info: "stroke-primary",
  none: "stroke-faint",
};

/** A score ring: a track, an arc for the score, and the number in the middle (so colour is never the only cue). */
function ScoreRing({ score, size, stroke, arc, children, label }: { score: number; size: number; stroke: number; arc: string; children: ReactNode; label: string }) {
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const v = Math.max(0, Math.min(100, score));
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }} role="img" aria-label={label}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" strokeWidth={stroke} className="stroke-subtle" />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - v / 100)}
          className={arc}
        />
      </svg>
      <div aria-hidden className="absolute inset-0 flex flex-col items-center justify-center text-center leading-tight">
        {children}
      </div>
    </div>
  );
}

/** ATS readiness band: 80+ strong, 60+ good, else needs work (the same cut-offs as readinessGrade). */
export const readinessBand = (n: number): Band => (n >= 80 ? "good" : n >= 60 ? "fair" : "poor");

/** The large ATS readiness ring. */
export function Ring({ score, label = "ATS readiness" }: { score: number; label?: string }) {
  return (
    <div className="mx-auto mb-2 mt-1 w-fit">
      <ScoreRing score={score} size={132} stroke={12} arc={BAND_STROKE[readinessBand(score)]} label={`${label} ${score} out of 100`}>
        <b className="text-3xl font-semibold tabular-nums text-fg">{score}</b>
        <span className="mt-0.5 text-[11px] text-muted">{label}</span>
      </ScoreRing>
    </div>
  );
}

/** Fit band for a job or role score: 80+ excellent, 65+ good, 50+ fair, else low. */
export const fitBand = (n: number): FitBand => (n >= 80 ? "good" : n >= 65 ? "info" : n >= 50 ? "fair" : "none");

/** Solid fill for a fit band (a dot, a bar segment). */
export const FIT_FILL: Record<FitBand, string> = {
  good: "bg-success",
  poor: "bg-danger",
  info: "bg-primary",
  fair: "bg-warning",
  none: "bg-faint",
};

/** Small fit ring with the score and a caption ("fit", "match"). `band` overrides the colour from the score. */
export function FitRing({ score, size = 58, band, caption = "fit" }: { score: number; size?: number; band?: Band; caption?: string }) {
  const big = size > 70;
  return (
    <ScoreRing score={score} size={size} stroke={big ? 8 : 6} arc={BAND_STROKE[band ?? fitBand(score)]} label={`${caption} ${score}`}>
      <b className={cn("font-semibold tabular-nums text-fg", big ? "text-xl" : "text-base")}>{score}</b>
      <span className={cn("max-w-[80%] text-muted", big ? "text-[10px]" : "text-[9px]")}>{caption}</span>
    </ScoreRing>
  );
}

const SIZES = { md: "max-w-[560px]", lg: "max-w-[760px]", xl: "max-w-[1120px]" } as const;
const FOCUSABLE = 'a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])';

/**
 * A modal with the shared Dialog's look (title, description, close, scrolling body, footer), in three widths. It is
 * not a native <dialog>, so toasts raised from inside it (a missing job title, a failed save) still show on top.
 * Esc, the close button or the scrim close it; Tab stays inside while it is open.
 */
export function Modal({
  open,
  onClose,
  title,
  description,
  titleExtra,
  size = "md",
  children,
  footer,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: ReactNode;
  /** Shown beside the title (a badge). */
  titleExtra?: ReactNode;
  size?: keyof typeof SIZES;
  children?: ReactNode;
  footer?: ReactNode;
}) {
  const titleId = useId();
  const panel = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  close.current = onClose;

  useEffect(() => {
    if (!open) return;
    const before = document.activeElement as HTMLElement | null;
    panel.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") return close.current();
      if (e.key !== "Tab" || !panel.current) return;
      const items = [...panel.current.querySelectorAll<HTMLElement>(FOCUSABLE)];
      const first = items[0];
      const last = items[items.length - 1];
      if (!first || !last) return;
      if (e.shiftKey && (document.activeElement === first || document.activeElement === panel.current)) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      before?.focus?.();
    };
  }, [open]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-[90] flex items-center justify-center bg-overlay/50 p-4" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        className={cn("flex max-h-[calc(100dvh-32px)] w-full flex-col rounded-xl border border-line bg-surface text-body shadow-pop focus:outline-none", SIZES[size])}
      >
        <div className="flex items-start justify-between gap-4 border-b border-line px-5 py-4">
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h2 id={titleId} className="text-base font-semibold text-fg">
                {title}
              </h2>
              {titleExtra}
            </div>
            {description && <p className="text-sm text-muted">{description}</p>}
          </div>
          <Button variant="ghost" size="icon-sm" aria-label="Close" onClick={onClose}>
            <X />
          </Button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto p-5">{children}</div>
        {footer && <div className="flex flex-wrap justify-end gap-2 rounded-b-xl border-t border-line bg-canvas/60 px-5 py-3">{footer}</div>}
      </div>
    </div>
  );
}

/** An inset box inside a card (a form entry, a side panel). */
export const insetBox = "rounded-lg border border-line bg-canvas p-3.5";

export const tone = (n: number) => (n >= 75 ? "good" : n >= 50 ? "fair" : "poor");

/** Badge tone for a template's ATS score: 90+ safe, 78+ fine, below that design-forward. */
export const tplTone = (n: number): BadgeTone => (n >= 90 ? "success" : n >= 78 ? "warning" : "neutral");

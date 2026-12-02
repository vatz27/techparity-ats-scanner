import { cva, type VariantProps } from "class-variance-authority";
import { ChevronDown, Search } from "lucide-react";
import {
  forwardRef,
  type HTMLAttributes,
  type InputHTMLAttributes,
  type LabelHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";

import { cn } from "@/lib/utils";

import { pastelChip, pastelDot, type Pastel } from "./pastel";

// ---------- Card / Panel ----------

export const Card = ({ className, ...props }: HTMLAttributes<HTMLDivElement>) => (
  <div className={cn("rounded-lg border border-line bg-surface text-body shadow-card", className)} {...props} />
);

/** Card header: title and description on the left, optional actions on the right. */
export const CardHeader = ({ className, actions, children, ...props }: HTMLAttributes<HTMLDivElement> & { actions?: ReactNode }) => (
  <div className={cn("flex flex-col gap-3 p-5 pb-4 sm:flex-row sm:items-start sm:justify-between", className)} {...props}>
    <div className="flex min-w-0 flex-1 flex-col gap-1">{children}</div>
    {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
  </div>
);

export const CardTitle = ({ className, ...props }: HTMLAttributes<HTMLHeadingElement>) => (
  <h2 className={cn("text-base font-semibold text-fg", className)} {...props} />
);

export const CardDescription = ({ className, ...props }: HTMLAttributes<HTMLParagraphElement>) => (
  <p className={cn("text-sm text-muted", className)} {...props} />
);

export const CardContent = ({ className, ...props }: HTMLAttributes<HTMLDivElement>) => (
  <div className={cn("p-5 pt-0", className)} {...props} />
);

// ---------- Form fields ----------

const field =
  "w-full rounded-lg border border-line-strong bg-surface px-3 text-sm text-fg placeholder:text-faint transition-colors " +
  "hover:border-faint focus-visible:border-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/25 " +
  "disabled:cursor-not-allowed disabled:opacity-50 aria-[invalid=true]:border-danger";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(({ className, ...props }, ref) => (
  <input ref={ref} className={cn(field, "h-10", className)} {...props} />
));
Input.displayName = "Input";

/** Search field with a leading magnifier. Give it an aria-label or a <Label>. */
export const SearchInput = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(({ className, ...props }, ref) => (
  <div className={cn("relative", className)}>
    <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-faint" aria-hidden />
    <input ref={ref} type="search" className={cn(field, "h-10 pl-9")} {...props} />
  </div>
));
SearchInput.displayName = "SearchInput";

/** Native select (keyboard and screen readers for free) with our chevron. */
export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(({ className, children, ...props }, ref) => (
  <div className={cn("relative", className)}>
    <select ref={ref} className={cn(field, "h-10 cursor-pointer appearance-none pr-9")} {...props}>
      {children}
    </select>
    <ChevronDown className="pointer-events-none absolute right-3 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
  </div>
));
Select.displayName = "Select";

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...props }, ref) => (
    <textarea ref={ref} className={cn(field, "min-h-[120px] py-2 font-mono text-xs leading-relaxed", className)} {...props} />
  ),
);
Textarea.displayName = "Textarea";

export const Label = ({ className, ...props }: LabelHTMLAttributes<HTMLLabelElement>) => (
  <label className={cn("text-sm font-medium text-fg", className)} {...props} />
);

export const FieldError = ({ message }: { message?: string }) =>
  message ? (
    <p role="alert" className="text-xs text-danger-fg">
      {message}
    </p>
  ) : null;

/** Checkbox with its label; the whole row is clickable. */
export const Checkbox = forwardRef<HTMLInputElement, Omit<InputHTMLAttributes<HTMLInputElement>, "type"> & { label: ReactNode }>(
  ({ className, label, ...props }, ref) => (
    <label className={cn("inline-flex cursor-pointer items-center gap-2 text-sm text-body", className)}>
      <input ref={ref} type="checkbox" className="size-4 cursor-pointer rounded border-line-strong accent-[rgb(var(--tp-primary))]" {...props} />
      {label}
    </label>
  ),
);
Checkbox.displayName = "Checkbox";

/** On/off switch: a checkbox with role="switch", so it stays a native, keyboard-operable control. */
export const Switch = forwardRef<HTMLInputElement, Omit<InputHTMLAttributes<HTMLInputElement>, "type"> & { label: ReactNode }>(
  ({ className, label, ...props }, ref) => (
    <label className={cn("inline-flex cursor-pointer items-center gap-2.5 text-sm text-body", className)}>
      <span className="relative inline-flex">
        <input ref={ref} type="checkbox" role="switch" className="peer sr-only" {...props} />
        <span
          aria-hidden
          className="h-5 w-9 rounded-full bg-line-strong transition-colors peer-checked:bg-primary peer-focus-visible:ring-2 peer-focus-visible:ring-primary peer-focus-visible:ring-offset-2 peer-focus-visible:ring-offset-surface peer-disabled:opacity-50"
        />
        <span aria-hidden className="absolute left-0.5 top-0.5 size-4 rounded-full bg-primary-fg shadow-card transition-transform peer-checked:translate-x-4" />
      </span>
      {label}
    </label>
  ),
);
Switch.displayName = "Switch";

// ---------- Badges ----------

const badgeVariants = cva("inline-flex items-center gap-1 whitespace-nowrap rounded-md px-2 py-0.5 text-xs font-medium tabular-nums", {
  variants: {
    tone: {
      neutral: "bg-subtle text-neutral-fg",
      success: "bg-success-soft text-success-fg",
      warning: "bg-warning-soft text-warning-fg",
      danger: "bg-danger-soft text-danger-fg",
      info: "bg-info-soft text-info-fg",
      primary: "bg-primary-soft text-primary-soft-fg",
      // Older tone names, kept so existing pages keep their meaning.
      good: "bg-success-soft text-success-fg",
      fair: "bg-warning-soft text-warning-fg",
      poor: "bg-danger-soft text-danger-fg",
      indigo: "bg-primary-soft text-primary-soft-fg",
      cyan: "bg-info-soft text-info-fg",
      // Pastel type badges ("string", "Remote", "Contract").
      lavender: pastelChip.lavender,
      mint: pastelChip.mint,
      peach: pastelChip.peach,
      sky: pastelChip.sky,
      butter: pastelChip.butter,
      rose: pastelChip.rose,
    },
  },
  defaultVariants: { tone: "neutral" },
});

export type BadgeTone = NonNullable<VariantProps<typeof badgeVariants>["tone"]>;

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

/** Small tinted label: a type ("string", "Remote"), a score, a count. */
export const Badge = ({ className, tone, ...props }: BadgeProps) => <span className={cn(badgeVariants({ tone }), className)} {...props} />;

const dotColor: Record<BadgeTone, string> = {
  neutral: "bg-faint",
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
  info: "bg-info",
  primary: "bg-primary",
  good: "bg-success",
  fair: "bg-warning",
  poor: "bg-danger",
  indigo: "bg-primary",
  cyan: "bg-info",
  ...pastelDot,
};

/** A status: a pill with a coloured dot, so the state reads without relying on colour alone. */
export const StatusChip = ({ tone = "neutral", className, children, ...props }: HTMLAttributes<HTMLSpanElement> & { tone?: BadgeTone }) => (
  <span className={cn(badgeVariants({ tone }), "rounded-full py-0.5 pl-2 pr-2.5", className)} {...props}>
    <span aria-hidden className={cn("size-1.5 rounded-full", dotColor[tone])} />
    {children}
  </span>
);

// ---------- Feedback ----------

export const Skeleton = ({ className, ...props }: HTMLAttributes<HTMLDivElement>) => (
  <div className={cn("animate-pulse rounded-md bg-subtle", className)} {...props} />
);

export const Progress = ({ value, color, label }: { value: number; color: string; label: string }) => (
  <div
    role="progressbar"
    aria-label={label}
    aria-valuenow={value}
    aria-valuemin={0}
    aria-valuemax={100}
    className="h-2 w-full overflow-hidden rounded-full bg-line"
  >
    <div className="h-full rounded-full transition-all" style={{ width: `${value}%`, backgroundColor: color }} />
  </div>
);

// ---------- Stat card ----------

/** Colours a score-like value: good, middling, poor. */
export type StatTone = "neutral" | "success" | "warning" | "danger";

const statValue: Record<StatTone, string> = {
  neutral: "text-fg",
  success: "text-success-fg",
  warning: "text-warning-fg",
  danger: "text-danger-fg",
};

/** One KPI: a pastel icon circle, label, big tabular number, optional hint. `valueTone` colours a score's value. */
export function StatCard({
  label,
  value,
  hint,
  icon,
  pastel = "lavender",
  valueTone = "neutral",
}: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  icon?: ReactNode;
  pastel?: Pastel;
  valueTone?: StatTone;
}) {
  return (
    <Card className="flex flex-col items-start gap-2.5 p-4 sm:flex-row sm:gap-3.5">
      {icon && <span className={cn("flex size-10 shrink-0 items-center justify-center rounded-full [&_svg]:size-[18px]", pastelChip[pastel])}>{icon}</span>}
      <div className="min-w-0">
        <p className="text-xs font-medium text-muted">{label}</p>
        <p className={cn("mt-0.5 text-2xl font-semibold leading-tight tabular-nums", statValue[valueTone])}>{value}</p>
        {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
      </div>
    </Card>
  );
}

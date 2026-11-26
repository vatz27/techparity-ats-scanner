import { cva, type VariantProps } from "class-variance-authority";
import {
  forwardRef,
  type HTMLAttributes,
  type InputHTMLAttributes,
  type LabelHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";

import { cn } from "@/lib/utils";

export const Card = ({ className, ...props }: HTMLAttributes<HTMLDivElement>) => (
  <div className={cn("rounded-lg border border-border bg-card text-card-foreground shadow-sm", className)} {...props} />
);

export const CardHeader = ({ className, ...props }: HTMLAttributes<HTMLDivElement>) => (
  <div className={cn("flex flex-col gap-1 p-5 pb-3", className)} {...props} />
);

export const CardTitle = ({ className, ...props }: HTMLAttributes<HTMLHeadingElement>) => (
  <h2 className={cn("text-base font-semibold text-white", className)} {...props} />
);

export const CardDescription = ({ className, ...props }: HTMLAttributes<HTMLParagraphElement>) => (
  <p className={cn("text-sm text-muted-foreground", className)} {...props} />
);

export const CardContent = ({ className, ...props }: HTMLAttributes<HTMLDivElement>) => (
  <div className={cn("p-5 pt-0", className)} {...props} />
);

const field =
  "w-full rounded-md border border-input bg-slate-950/70 px-3 text-sm text-slate-100 placeholder:text-slate-500 " +
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50 " +
  "aria-[invalid=true]:border-rose-500";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(({ className, ...props }, ref) => (
  <input ref={ref} className={cn(field, "h-10", className)} {...props} />
));
Input.displayName = "Input";

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className, ...props }, ref) => (
    <textarea ref={ref} className={cn(field, "min-h-[120px] py-2 font-mono text-xs leading-relaxed", className)} {...props} />
  ),
);
Textarea.displayName = "Textarea";

export const Label = ({ className, ...props }: LabelHTMLAttributes<HTMLLabelElement>) => (
  <label className={cn("text-xs font-semibold uppercase tracking-wide text-slate-300", className)} {...props} />
);

export const FieldError = ({ message }: { message?: string }) =>
  message ? (
    <p role="alert" className="text-xs text-rose-400">
      {message}
    </p>
  ) : null;

const badgeVariants = cva("inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-semibold", {
  variants: {
    tone: {
      neutral: "border-slate-700 bg-slate-800/80 text-slate-300",
      indigo: "border-indigo-800 bg-indigo-950/70 text-indigo-300",
      good: "border-emerald-800 bg-emerald-950/70 text-emerald-300",
      fair: "border-amber-800 bg-amber-950/60 text-amber-300",
      poor: "border-rose-800 bg-rose-950/60 text-rose-300",
      cyan: "border-cyan-800 bg-cyan-950/60 text-cyan-300",
    },
  },
  defaultVariants: { tone: "neutral" },
});

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

export const Badge = ({ className, tone, ...props }: BadgeProps) => (
  <span className={cn(badgeVariants({ tone }), className)} {...props} />
);

export const Skeleton = ({ className, ...props }: HTMLAttributes<HTMLDivElement>) => (
  <div className={cn("animate-pulse rounded-md bg-slate-800/80", className)} {...props} />
);

export const Progress = ({ value, color, label }: { value: number; color: string; label: string }) => (
  <div
    role="progressbar"
    aria-label={label}
    aria-valuenow={value}
    aria-valuemin={0}
    aria-valuemax={100}
    className="h-2 w-full overflow-hidden rounded-full bg-slate-800"
  >
    <div className="h-full rounded-full transition-all" style={{ width: `${value}%`, backgroundColor: color }} />
  </div>
);

import { cva, type VariantProps } from "class-variance-authority";
import { Loader2 } from "lucide-react";
import { forwardRef, type ButtonHTMLAttributes } from "react";

import { cn } from "@/lib/utils";

/** Shared focus ring: a 2px primary ring offset from the surface it sits on. */
export const focusRing =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-surface";

const buttonCva = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-full text-sm font-semibold transition-colors " +
    `${focusRing} disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0 hover:no-underline`,
  {
    variants: {
      variant: {
        /** Primary pill: one per view. */
        default: "bg-primary text-primary-fg hover:bg-primary-hover",
        secondary: "border border-line-strong bg-surface text-fg hover:bg-subtle",
        outline: "border border-line-strong bg-transparent text-fg hover:bg-subtle",
        ghost: "rounded-md text-body hover:bg-subtle hover:text-fg",
        /** Danger: destructive confirmations. */
        destructive: "bg-danger text-primary-fg hover:bg-danger/90",
        success: "bg-success text-primary-fg hover:bg-success/90",
        link: "h-auto px-0 text-link underline-offset-4 hover:underline",
      },
      size: {
        default: "h-10 px-5",
        sm: "h-8 px-3.5 text-xs",
        lg: "h-12 px-6 text-base",
        /** Square icon button; give it an aria-label. */
        icon: "size-9 rounded-md",
        "icon-sm": "size-8 rounded-md",
      },
    },
    // A link button sits flush with the text around it, whatever its size.
    compoundVariants: [{ variant: "link", class: "h-auto px-0" }],
    defaultVariants: { variant: "default", size: "default" },
  },
);

/** Button classes with conflicts resolved (a size's text-xs wins over the base text-sm), so callers can use it bare. */
export const buttonVariants = (...args: Parameters<typeof buttonCva>) => cn(buttonCva(...args));

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonCva> {
  loading?: boolean;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, loading, disabled, children, type = "button", ...props }, ref) => (
    <button
      ref={ref}
      type={type}
      className={cn(buttonVariants({ variant, size }), className)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...props}
    >
      {loading && <Loader2 className="animate-spin" aria-hidden />}
      {children}
    </button>
  ),
);
Button.displayName = "Button";

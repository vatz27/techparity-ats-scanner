// Landing-page effects in the style of Magic UI, done with CSS only (no animation runtime).
// All of them respect prefers-reduced-motion through the motion-safe: variants.

import { useEffect, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from "react";

import { cn } from "@/lib/utils";

export function ShimmerButton({ className, children, ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      className={cn(
        "group relative inline-flex h-12 items-center justify-center gap-2 overflow-hidden rounded-xl bg-indigo-600 px-6 " +
          "text-base font-semibold text-white shadow-lg shadow-indigo-600/30 transition hover:bg-indigo-500 " +
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-300 focus-visible:ring-offset-2 " +
          "focus-visible:ring-offset-slate-950 [&_svg]:size-4",
        className,
      )}
      {...props}
    >
      <span
        aria-hidden
        className="pointer-events-none absolute inset-0 -skew-x-12 bg-gradient-to-r from-transparent via-white/25 to-transparent motion-safe:animate-shimmer"
      />
      <span className="relative inline-flex items-center gap-2">{children}</span>
    </button>
  );
}

export function AnimatedGradientText({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span
      className={cn(
        "bg-gradient-to-r from-indigo-400 via-cyan-300 to-indigo-400 bg-[length:200%_auto] bg-clip-text text-transparent " +
          "motion-safe:animate-gradient-x",
        className,
      )}
    >
      {children}
    </span>
  );
}

/** Fades and un-blurs its children the first time they scroll into view. */
export function BlurFade({ children, delay = 0, className }: { children: ReactNode; delay?: number; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const node = ref.current;
    if (!node || typeof IntersectionObserver === "undefined") {
      setVisible(true);
      return;
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting) {
          setVisible(true);
          observer.disconnect();
        }
      },
      { threshold: 0.15 },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  return (
    <div
      ref={ref}
      className={cn(visible ? "motion-safe:animate-blur-fade" : "motion-safe:opacity-0", className)}
      style={{ animationDelay: `${delay}ms` }}
    >
      {children}
    </div>
  );
}

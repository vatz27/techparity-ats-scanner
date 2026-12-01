import { useRef, type KeyboardEvent } from "react";
import { useNavigate } from "react-router-dom";

import { cn } from "@/lib/utils";
import { MODE_HOME, useMode, type Mode } from "@/store/mode";

const OPTIONS: { value: Mode; label: string }[] = [
  { value: "seeker", label: "For job seekers" },
  { value: "employer", label: "For employers" },
];

/**
 * Segmented "For job seekers | For employers" control (a radiogroup). Choosing a side opens that side's home.
 * `neutral`: nothing is highlighted (the public Home page belongs to neither side).
 */
export function ModeSwitch({ className, onSwitch, neutral = false }: { className?: string; onSwitch?: () => void; neutral?: boolean }) {
  const { mode, setMode } = useMode();
  const navigate = useNavigate();
  const refs = useRef<(HTMLButtonElement | null)[]>([]);

  const choose = (next: Mode) => {
    if (next !== mode || neutral) {
      setMode(next);
      navigate(MODE_HOME[next]);
    }
    onSwitch?.();
  };

  // Arrow keys move between the options, as in a native radio group.
  const onKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(event.key)) return;
    event.preventDefault();
    const nextIndex = (index + (event.key === "ArrowLeft" || event.key === "ArrowUp" ? -1 : 1) + OPTIONS.length) % OPTIONS.length;
    refs.current[nextIndex]?.focus();
    const next = OPTIONS[nextIndex];
    if (next) choose(next.value);
  };

  return (
    <div
      role="radiogroup"
      aria-label="Product mode"
      className={cn("inline-flex rounded-lg border border-slate-700 bg-slate-900 p-0.5 text-xs font-semibold", className)}
    >
      {OPTIONS.map((option, index) => {
        const active = !neutral && option.value === mode;
        return (
          <button
            key={option.value}
            ref={(el) => {
              refs.current[index] = el;
            }}
            type="button"
            role="radio"
            aria-checked={active}
            tabIndex={active || (neutral && index === 0) ? 0 : -1}
            onClick={() => choose(option.value)}
            onKeyDown={(e) => onKeyDown(e, index)}
            className={cn(
              "flex-1 whitespace-nowrap rounded-md px-2.5 py-1.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
              active ? "bg-indigo-600 text-white" : "text-slate-300 hover:bg-slate-800 hover:text-white",
            )}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

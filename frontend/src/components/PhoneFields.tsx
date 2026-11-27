import { forwardRef, type SelectHTMLAttributes } from "react";

import { COUNTRY_CODES } from "@/lib/account";
import { cn } from "@/lib/utils";

/** Country calling-code select, styled like Input. `current` keeps a stored code that isn't in the list. */
export const CountryCodeSelect = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement> & { current?: string | null }>(
  ({ className, current, ...props }, ref) => (
    <select
      ref={ref}
      className={cn(
        "h-10 rounded-md border border-input bg-slate-950/70 px-2 text-sm text-slate-100 " +
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        className,
      )}
      {...props}
    >
      <option value="">Code</option>
      {current && !COUNTRY_CODES.some((c) => c.code === current) && <option value={current}>{current}</option>}
      {COUNTRY_CODES.map((c) => (
        <option key={c.code} value={c.code}>
          {c.label}
        </option>
      ))}
    </select>
  ),
);
CountryCodeSelect.displayName = "CountryCodeSelect";

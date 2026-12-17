import { forwardRef, type SelectHTMLAttributes } from "react";

import { Select } from "@/components/ui/primitives";
import { COUNTRY_CODES } from "@/lib/account";

/** Country calling-code select, the shared Select. `current` keeps a stored code that isn't in the list. `className`
 * sizes the field (w-44). */
export const CountryCodeSelect = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement> & { current?: string | null }>(
  ({ current, ...props }, ref) => (
    <Select ref={ref} {...props}>
      <option value="">Code</option>
      {current && !COUNTRY_CODES.some((c) => c.code === current) && <option value={current}>{current}</option>}
      {COUNTRY_CODES.map((c) => (
        <option key={c.code} value={c.code}>
          {c.label}
        </option>
      ))}
    </Select>
  ),
);
CountryCodeSelect.displayName = "CountryCodeSelect";

import { Link } from "react-router-dom";

import { focusRing } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/** TechParity's mark (stacked layers) and name. `compact` shows the mark alone, for the folded sidebar on a desktop. */
export function Logo({ compact = false, nameFromSm = false }: { compact?: boolean; /** hide the name on a phone (busy top bar) */ nameFromSm?: boolean }) {
  return (
    <Link to="/" aria-label="TechParity home" className={cn("flex items-center gap-2.5 rounded-md text-fg hover:no-underline", focusRing)}>
      <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-primary text-primary-fg">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="m12 2 10 5-10 5L2 7z" />
          <path d="m2 17 10 5 10-5" />
          <path d="m2 12 10 5 10-5" />
        </svg>
      </span>
      <span className={cn("text-base font-semibold tracking-tight", compact && "lg:sr-only", nameFromSm && "max-sm:sr-only")}>TechParity</span>
    </Link>
  );
}

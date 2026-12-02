import { ChevronLeft, ChevronRight } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { focusRing } from "./button";

/** Page title, one-line description and the page's actions (primary last, on the right). `control` is an optional
 * control under the description, before the actions (a segmented toggle, a filter). */
export function PageHeader({
  title,
  description,
  control,
  actions,
}: {
  title: ReactNode;
  description?: ReactNode;
  control?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-balance text-2xl font-semibold tracking-tight text-fg">{title}</h1>
        {description && <p className="mt-1 max-w-3xl text-sm text-muted">{description}</p>}
        {control && <div className="no-print mt-3 flex flex-wrap items-center gap-2">{control}</div>}
      </div>
      {actions && <div className="no-print flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  body,
  action,
  heading: Heading = "h2",
  className,
}: {
  icon: ReactNode;
  title: string;
  body: ReactNode;
  action?: ReactNode;
  /** h1 when the empty state is the whole page (404). */
  heading?: "h1" | "h2" | "h3";
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col items-center gap-3 rounded-lg border border-dashed border-line-strong px-6 py-12 text-center", className)}>
      <div className="flex size-11 items-center justify-center rounded-full bg-primary-soft text-primary-soft-fg [&_svg]:size-5">{icon}</div>
      <Heading className="text-base font-semibold text-fg">{title}</Heading>
      <div className="max-w-md text-sm text-muted">{body}</div>
      {action}
    </div>
  );
}

/** The row above a table: labelled filters and a search on the left, the page's primary action on the right. */
export function FilterBar({ children, action, className }: { children: ReactNode; action?: ReactNode; className?: string }) {
  return (
    <div className={cn("mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between", className)}>
      <div className="flex min-w-0 flex-col gap-3 sm:flex-1 sm:flex-row sm:flex-wrap sm:items-center">{children}</div>
      {action && <div className="flex shrink-0 items-center gap-2 [&>*]:max-sm:w-full">{action}</div>}
    </div>
  );
}

/** Page numbers to show: all when few, else first, last and a window around the current one, with gaps as null. */
export function pageList(page: number, pages: number): (number | null)[] {
  if (pages <= 7) return Array.from({ length: pages }, (_, i) => i + 1);
  const out: (number | null)[] = [1];
  const from = Math.max(2, Math.min(page - 1, pages - 4));
  const to = Math.min(pages - 1, Math.max(page + 1, 5));
  if (from > 2) out.push(null);
  for (let p = from; p <= to; p++) out.push(p);
  if (to < pages - 1) out.push(null);
  out.push(pages);
  return out;
}

const pageBtn =
  "inline-flex size-9 items-center justify-center rounded-md border border-line bg-surface text-sm font-medium text-body tabular-nums transition-colors " +
  `hover:bg-subtle hover:text-fg disabled:pointer-events-none disabled:opacity-40 ${focusRing}`;

/** Numbered pagination, bottom right of a table. `page` is 1-based. */
export function Pagination({ page, pages, onChange, label = "Pagination" }: { page: number; pages: number; onChange: (page: number) => void; label?: string }) {
  if (pages <= 1) return null;
  return (
    <nav aria-label={label} className="flex flex-wrap items-center justify-end gap-1.5">
      <button type="button" className={pageBtn} aria-label="Previous page" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        <ChevronLeft className="size-4" aria-hidden />
      </button>
      {pageList(page, pages).map((p, i) =>
        p === null ? (
          <span key={`gap-${i}`} aria-hidden className="inline-flex size-9 items-center justify-center text-muted">
            …
          </span>
        ) : (
          <button
            key={p}
            type="button"
            aria-label={`Page ${p}`}
            aria-current={p === page ? "page" : undefined}
            className={cn(pageBtn, p === page && "border-primary text-link")}
            onClick={() => onChange(p)}
          >
            {p}
          </button>
        ),
      )}
      <button type="button" className={pageBtn} aria-label="Next page" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        <ChevronRight className="size-4" aria-hidden />
      </button>
    </nav>
  );
}

/** Shared look for a small floating panel (a Columns menu, the user menu). */
export const popoverPanel = "absolute right-0 top-[calc(100%+6px)] z-40 rounded-lg border border-line bg-surface p-1.5 text-sm shadow-pop";

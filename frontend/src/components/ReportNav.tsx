import { useEffect, useRef, useState } from "react";

import { focusRing } from "@/components/ui/button";
import { activeSection, type ReportSection } from "@/lib/reportNav";
import { cn } from "@/lib/utils";

/** The id of the section being read, updated on scroll and resize. */
export function useActiveSection(sections: ReportSection[]): [string | null, (id: string) => void] {
  const ids = sections.map((s) => s.id).join(",");
  const [active, setActive] = useState<string | null>(sections[0]?.id ?? null);
  useEffect(() => {
    const list = ids.split(",");
    let frame = 0;
    const measure = () => {
      frame = 0;
      const tops = list.map((id) => document.getElementById(id)?.getBoundingClientRect().top ?? null);
      const atBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
      setActive(activeSection(list, tops, atBottom));
    };
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(measure);
    };
    measure();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, [ids]);
  return [active, setActive];
}

const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });

/** Jump links in the right rail; the section being read is highlighted. */
export function JumpLinks({
  sections,
  active,
  onJump,
  className,
}: {
  sections: ReportSection[];
  active: string | null;
  onJump: (id: string) => void;
  className?: string;
}) {
  const ref = useRef<HTMLUListElement>(null);
  // When the list is taller than the room left in the rail it scrolls on its own; keep the active link in view.
  useEffect(() => {
    const list = ref.current;
    const link = active ? list?.querySelector<HTMLElement>(`[data-section="${active}"]`) : null;
    if (!list || !link) return;
    if (link.offsetTop < list.scrollTop) list.scrollTop = link.offsetTop;
    else if (link.offsetTop + link.offsetHeight > list.scrollTop + list.clientHeight) list.scrollTop = link.offsetTop + link.offsetHeight - list.clientHeight;
  }, [active]);
  return (
    <nav aria-label="Report sections" className={cn("no-print flex min-h-0 flex-col", className)}>
      <p className="px-3 pb-1.5 text-xs font-semibold uppercase tracking-wide text-muted">On this page</p>
      <ul ref={ref} className="relative min-h-0 space-y-0.5 overflow-y-auto border-l border-line [scrollbar-width:thin]">
        {sections.map((s) => {
          const on = s.id === active;
          return (
            <li key={s.id}>
              <a
                href={`#${s.id}`}
                data-section={s.id}
                aria-current={on ? "location" : undefined}
                onClick={(e) => {
                  e.preventDefault();
                  onJump(s.id);
                  jump(s.id);
                }}
                className={cn(
                  "block rounded-r-md border-l-2 px-3 py-1.5 text-sm transition-colors hover:no-underline",
                  focusRing,
                  on ? "border-primary bg-primary-soft font-semibold text-primary-soft-fg" : "border-transparent text-muted hover:bg-subtle hover:text-fg",
                )}
              >
                {s.label}
              </a>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

/** Below the wide layout: a sticky row of pills that scrolls sideways (no visible scrollbar) and keeps the active one in view. */
export function SectionPills({ sections, active, onJump }: { sections: ReportSection[]; active: string | null; onJump: (id: string) => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const row = ref.current;
    const pill = active ? row?.querySelector<HTMLElement>(`[data-section="${active}"]`) : null;
    if (row && pill) row.scrollTo({ left: pill.offsetLeft - row.clientWidth / 2 + pill.clientWidth / 2, behavior: "smooth" });
  }, [active]);
  return (
    <nav aria-label="Report sections" className="no-print sticky top-14 z-20 -mx-4 border-b border-line bg-canvas/90 px-4 py-2 backdrop-blur lg:-mx-8 lg:px-8 xl:hidden">
      <div ref={ref} className="flex gap-1.5 overflow-x-auto [-ms-overflow-style:none] [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
        {sections.map((s) => {
          const on = s.id === active;
          return (
            <a
              key={s.id}
              href={`#${s.id}`}
              data-section={s.id}
              aria-current={on ? "location" : undefined}
              onClick={(e) => {
                e.preventDefault();
                onJump(s.id);
                jump(s.id);
              }}
              className={cn(
                "shrink-0 whitespace-nowrap rounded-full border px-3 py-1 text-xs font-semibold transition-colors hover:no-underline",
                focusRing,
                on ? "border-primary/30 bg-primary-soft text-primary-soft-fg" : "border-line bg-surface text-muted hover:text-fg",
              )}
            >
              {s.label}
            </a>
          );
        })}
      </div>
    </nav>
  );
}

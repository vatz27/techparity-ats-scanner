import { ArrowRightLeft, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { EmptyState, PageHeader } from "@/components/Layout";
import { Badge, Card, Input, Label, Skeleton } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import type { KbResult } from "@/lib/types";
import { cn } from "@/lib/utils";

const DEBOUNCE_MS = 200;

export default function TechSearch() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<string>("");
  const [result, setResult] = useState<KbResult | null>(null);

  useEffect(() => {
    let cancelled = false;
    const timer = setTimeout(() => {
      api
        .searchKb(query, category || undefined)
        .then((data) => !cancelled && setResult(data))
        .catch((error) => toast.error(errorMessage(error)));
    }, DEBOUNCE_MS);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query, category]);

  return (
    <div>
      <PageHeader
        title="Technology knowledge base"
        description={`See how the engine maps aliases and equivalent stacks${result ? `: ${result.total} technologies` : ""}.`}
      />
      <div className="mb-6 space-y-4">
        <div className="max-w-2xl space-y-1.5">
          <Label htmlFor="kb-search">Search a technology, alias or category</Label>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500" aria-hidden />
            <Input
              id="kb-search"
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="e.g. SPFx, Jenkins, WPF, on-prem SQL…"
              className="pl-9"
              autoFocus
            />
          </div>
        </div>
        {result && (
          <div className="flex flex-wrap gap-2" role="group" aria-label="Filter by category">
            {["", ...result.categories].map((c) => (
              <button
                key={c || "all"}
                type="button"
                aria-pressed={category === c}
                onClick={() => setCategory(c)}
                className={cn(
                  "rounded-full border px-3 py-1 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  category === c
                    ? "border-indigo-500 bg-indigo-600 text-white"
                    : "border-slate-700 text-slate-300 hover:border-slate-500 hover:text-white",
                )}
              >
                {c || "All"}
              </button>
            ))}
          </div>
        )}
      </div>

      <p className="sr-only" aria-live="polite">
        {result ? `${result.terms.length} ${result.terms.length === 1 ? "result" : "results"}` : ""}
      </p>

      {!result ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <Skeleton key={i} className="h-36" />
          ))}
        </div>
      ) : result.terms.length === 0 ? (
        <EmptyState
          icon={<Search />}
          title="No technology matches"
          body="Try a shorter term, an alias like K8s, or clear the category filter."
        />
      ) : (
        <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {result.terms.map((term) => (
            <li key={term.id}>
              <Card className="h-full space-y-3 p-5">
                <div className="flex items-start justify-between gap-2">
                  <h2 className="font-semibold text-white">{term.name}</h2>
                  <Badge tone="cyan">{term.category}</Badge>
                </div>
                {term.modern && (
                  <p className="text-sm text-indigo-200">
                    <span className="font-semibold">Modern equivalent:</span> {term.modern}
                  </p>
                )}
                {term.description && <p className="text-sm text-slate-400">{term.description}</p>}
                {term.aliases.length > 0 && (
                  <div className="space-y-1">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Counted as the same</p>
                    <p className="font-mono text-xs text-slate-300">{term.aliases.join(", ")}</p>
                  </div>
                )}
                {term.parity.length > 0 && (
                  <div className="space-y-1">
                    <p className="flex items-center gap-1 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      <ArrowRightLeft className="size-3" aria-hidden />
                      Equivalent stacks (partial credit)
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {term.parity.map((name) => (
                        <Badge key={name} tone="fair">
                          {name}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}
              </Card>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

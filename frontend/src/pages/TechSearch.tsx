import { AlertTriangle, Cpu, ExternalLink, FileSearch, Globe, MessageSquareText, Search } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { EmptyState, PageHeader } from "@/components/Layout";
import { Button, buttonVariants, focusRing } from "@/components/ui/button";
import { PASTEL_ROTATION, pastelChip, type Pastel } from "@/components/ui/pastel";
import { Badge, Card, Label, SearchInput, Skeleton } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import type { TechInsight, TechInsights } from "@/lib/types";
import { cn } from "@/lib/utils";

/** A request's state: still loading, failed as a whole (sign-in, daily limit, server down), or answered. */
export type Load<T> = { status: "loading" } | { status: "error"; message: string } | { status: "ready"; data: T };

const formatTime = (iso: string) => new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });

export const liveNote = (fetchedAt: string) => `Live from Wikipedia and Stack Overflow, fetched ${formatTime(fetchedAt)}.`;

/** A category's pastel: the same category always gets the same tint. Categories are open-ended (Tech KB names). */
export function categoryPastel(category: string): Pastel {
  let hash = 0;
  for (const ch of category.toLowerCase()) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
  return PASTEL_ROTATION[hash % PASTEL_ROTATION.length] ?? "lavender";
}

export function TechCard({ tech }: { tech: TechInsight }) {
  const failed = tech.sources.filter((s) => !s.ok);
  const mine = new Set(tech.related_in_resume);
  const pastel = categoryPastel(tech.category);
  return (
    <Card className="flex h-full flex-col gap-4 p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          {tech.thumbnail ? (
            // A constant light plate (on-primary stays light in both themes), so dark logos stay visible in dark mode.
            <img
              src={tech.thumbnail}
              alt=""
              referrerPolicy="no-referrer"
              className="size-11 shrink-0 rounded-lg border border-line bg-primary-fg object-contain p-1"
            />
          ) : (
            <span aria-hidden className={cn("flex size-11 shrink-0 items-center justify-center rounded-lg", pastelChip[pastel])}>
              <Cpu className="size-5" />
            </span>
          )}
          <div className="min-w-0">
            <h3 className="truncate text-base font-semibold text-fg">{tech.name}</h3>
            <p className="text-xs text-muted">
              {tech.in_resume_lines > 0
                ? `On ${tech.in_resume_lines} ${tech.in_resume_lines === 1 ? "line" : "lines"} of your resume`
                : "Not in your resume"}
            </p>
          </div>
        </div>
        <Badge tone={pastel} className="max-w-[45%] shrink-0 whitespace-normal text-right">
          {tech.category}
        </Badge>
      </div>

      <p className="text-sm leading-relaxed text-body">{tech.summary ?? "No Wikipedia summary for this technology."}</p>

      {tech.popularity && (
        <p className="inline-flex items-center gap-2 text-sm text-muted">
          <MessageSquareText className="size-4 shrink-0 text-faint" aria-hidden />
          <span>
            <span className="font-semibold tabular-nums text-fg">{tech.popularity.questions.toLocaleString("en-US")}</span> questions
            on Stack Overflow
          </span>
        </p>
      )}

      {tech.related.length > 0 && (
        <div className="space-y-1.5">
          <p className="text-xs font-medium text-muted">Often used with</p>
          <div className="flex flex-wrap gap-1.5">
            {tech.related.map((name) => (
              <Badge key={name} className="max-w-full whitespace-normal break-all" tone={mine.has(name) ? "success" : "neutral"} title={mine.has(name) ? "Also in your resume" : undefined}>
                {name}
                {mine.has(name) && <span className="sr-only"> (also in your resume)</span>}
              </Badge>
            ))}
          </div>
        </div>
      )}

      <div className="mt-auto flex flex-wrap items-center gap-3 border-t border-line pt-3 text-xs">
        {tech.sources
          .filter((s) => s.ok && s.url)
          .map((s) => (
            <a
              key={s.name}
              href={s.url ?? undefined}
              target="_blank"
              rel="noopener noreferrer"
              className={cn("inline-flex items-center gap-1 rounded-sm font-medium text-link hover:underline", focusRing)}
            >
              {s.name}
              <ExternalLink className="size-3" aria-hidden />
            </a>
          ))}
        {failed.map((s) => (
          <Badge key={s.name} tone="warning">
            <AlertTriangle className="size-3" aria-hidden />
            {s.name} unavailable
          </Badge>
        ))}
      </div>
    </Card>
  );
}

function CardSkeletons({ count }: { count: number }) {
  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3" aria-busy="true" aria-label="Loading live technology data">
      {Array.from({ length: count }, (_, i) => (
        <Skeleton key={i} className="h-48" />
      ))}
    </div>
  );
}

function LoadFailed({ message }: { message: string }) {
  return (
    <div role="alert" className="flex items-start gap-2 rounded-lg border border-danger/30 bg-danger-soft p-4 text-sm text-danger-fg">
      <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
      <span>Couldn't load live technology data: {message}</span>
    </div>
  );
}

export function YourTechnologies({ state }: { state: Load<TechInsights> }) {
  if (state.status === "loading") return <CardSkeletons count={6} />;
  if (state.status === "error") return <LoadFailed message={state.message} />;
  const { resume_source: source, technologies, fetched_at } = state.data;
  if (!source) {
    return (
      <EmptyState
        icon={<FileSearch />}
        title="Scan or build a resume first"
        body="We list the technologies in your latest resume here, with live facts about each one."
        action={
          <div className="flex flex-wrap justify-center gap-2">
            <Link to="/audits/new" className={buttonVariants()}>
              Scan a resume
            </Link>
            <Link to="/resumes/new" className={buttonVariants({ variant: "secondary" })}>
              Build a resume
            </Link>
          </div>
        }
      />
    );
  }
  const kind = source.kind === "audit" ? "your audit" : "your resume";
  const from = `From ${kind} "${source.title}", updated ${formatTime(source.updated_at)}.`;
  if (technologies.length === 0) {
    return (
      <EmptyState
        icon={<Search />}
        title="No technologies recognised"
        body={`${from} Add the tools and languages you use to your resume.`}
      />
    );
  }
  const anyFailed = technologies.some((t) => t.sources.some((s) => !s.ok));
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted">
        {from} {liveNote(fetched_at)}
        {anyFailed && " Some sources didn't answer; they are marked below."}
      </p>
      <ul className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {technologies.map((tech) => (
          <li key={tech.name} className="min-w-0">
            <TechCard tech={tech} />
          </li>
        ))}
      </ul>
    </div>
  );
}

export function LookupResult({ state }: { state: Load<TechInsights> | null }) {
  if (state === null) return null;
  if (state.status === "loading") return <CardSkeletons count={1} />;
  if (state.status === "error") return <LoadFailed message={state.message} />;
  const [tech] = state.data.technologies;
  if (!tech) return null;
  return (
    <div className="min-w-0 max-w-xl space-y-2">
      <TechCard tech={tech} />
      <p className="text-xs text-muted">{liveNote(state.data.fetched_at)}</p>
    </div>
  );
}

export default function TechSearch() {
  const [mine, setMine] = useState<Load<TechInsights>>({ status: "loading" });
  const [lookupQuery, setLookupQuery] = useState("");
  const [lookup, setLookup] = useState<Load<TechInsights> | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .techInsights()
      .then((data) => !cancelled && setMine({ status: "ready", data }))
      .catch((error) => !cancelled && setMine({ status: "error", message: errorMessage(error) }));
    return () => {
      cancelled = true;
    };
  }, []);

  // A lookup runs on submit, not on every keystroke: each one calls the live sources and counts toward a daily limit.
  const runLookup = (event: FormEvent) => {
    event.preventDefault();
    const q = lookupQuery.trim();
    if (!q) return;
    setLookup({ status: "loading" });
    api
      .techLookup(q)
      .then((data) => setLookup({ status: "ready", data }))
      .catch((error) => setLookup({ status: "error", message: errorMessage(error) }));
  };

  return (
    <div className="space-y-10">
      <PageHeader title="Tech Search" description="Live facts about the technologies in your resume, and any other you look up." />

      <section aria-labelledby="your-tech" className="space-y-4">
        <h2 id="your-tech" className="flex items-center gap-2.5 text-lg font-semibold text-fg">
          <span aria-hidden className={cn("flex size-8 items-center justify-center rounded-full", pastelChip.lavender)}>
            <Globe className="size-4" />
          </span>
          Your technologies
        </h2>
        <YourTechnologies state={mine} />
      </section>

      <section aria-labelledby="lookup" className="space-y-4">
        <h2 id="lookup" className="flex items-center gap-2.5 text-lg font-semibold text-fg">
          <span aria-hidden className={cn("flex size-8 items-center justify-center rounded-full", pastelChip.sky)}>
            <Search className="size-4" />
          </span>
          Look up a technology
        </h2>
        <Card className="max-w-xl p-4">
          <form onSubmit={runLookup} className="flex flex-col gap-2 sm:flex-row sm:items-end">
            <div className="flex-1 space-y-1.5">
              <Label htmlFor="tech-lookup">Technology name</Label>
              <SearchInput
                id="tech-lookup"
                value={lookupQuery}
                maxLength={60}
                onChange={(event) => setLookupQuery(event.target.value)}
                placeholder="e.g. Rust, Snowflake, K8s…"
              />
            </div>
            <Button type="submit" loading={lookup?.status === "loading"} disabled={!lookupQuery.trim()}>
              <Search aria-hidden />
              Look up
            </Button>
          </form>
        </Card>
        <LookupResult state={lookup} />
      </section>
    </div>
  );
}

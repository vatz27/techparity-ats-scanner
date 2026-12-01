import { AlertTriangle, ExternalLink, FileSearch, Globe, Search } from "lucide-react";
import { type FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { EmptyState, PageHeader } from "@/components/Layout";
import { Button, buttonVariants } from "@/components/ui/button";
import { Badge, Card, Input, Label, Skeleton } from "@/components/ui/primitives";
import { api, errorMessage } from "@/lib/api";
import type { TechInsight, TechInsights } from "@/lib/types";

/** A request's state: still loading, failed as a whole (sign-in, daily limit, server down), or answered. */
export type Load<T> = { status: "loading" } | { status: "error"; message: string } | { status: "ready"; data: T };

const formatTime = (iso: string) => new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });

export const liveNote = (fetchedAt: string) => `Live from Wikipedia and Stack Overflow, fetched ${formatTime(fetchedAt)}.`;

export function TechCard({ tech }: { tech: TechInsight }) {
  const failed = tech.sources.filter((s) => !s.ok);
  const mine = new Set(tech.related_in_resume);
  return (
    <Card className="h-full space-y-3 p-5">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-3">
          {tech.thumbnail && (
            <img src={tech.thumbnail} alt="" referrerPolicy="no-referrer" className="size-10 rounded bg-white object-contain" />
          )}
          <div>
            <h3 className="font-semibold text-white">{tech.name}</h3>
            <p className="text-xs text-slate-400">
              {tech.in_resume_lines > 0
                ? `On ${tech.in_resume_lines} ${tech.in_resume_lines === 1 ? "line" : "lines"} of your resume`
                : "Not in your resume"}
            </p>
          </div>
        </div>
        <Badge tone="cyan">{tech.category}</Badge>
      </div>

      <p className="text-sm text-slate-300">{tech.summary ?? "No Wikipedia summary for this technology."}</p>

      {tech.popularity && (
        <p className="text-sm text-slate-400">
          <span className="font-semibold text-slate-200">{tech.popularity.questions.toLocaleString("en-US")}</span> questions
          on Stack Overflow
        </p>
      )}

      {tech.related.length > 0 && (
        <div className="space-y-1">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Often used with</p>
          <div className="flex flex-wrap gap-1.5">
            {tech.related.map((name) => (
              <Badge key={name} tone={mine.has(name) ? "good" : "neutral"} title={mine.has(name) ? "Also in your resume" : undefined}>
                {name}
                {mine.has(name) && <span className="sr-only"> (also in your resume)</span>}
              </Badge>
            ))}
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3 text-xs">
        {tech.sources
          .filter((s) => s.ok && s.url)
          .map((s) => (
            <a
              key={s.name}
              href={s.url ?? undefined}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-indigo-300 hover:underline"
            >
              {s.name}
              <ExternalLink className="size-3" aria-hidden />
            </a>
          ))}
        {failed.map((s) => (
          <Badge key={s.name} tone="fair">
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
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3" aria-busy="true" aria-label="Loading live technology data">
      {Array.from({ length: count }, (_, i) => (
        <Skeleton key={i} className="h-48" />
      ))}
    </div>
  );
}

function LoadFailed({ message }: { message: string }) {
  return (
    <div role="alert" className="flex items-start gap-2 rounded-lg border border-rose-800 bg-rose-950/40 p-4 text-sm text-rose-200">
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
      <p className="text-sm text-slate-400">
        {from} {liveNote(fetched_at)}
        {anyFailed && " Some sources didn't answer; they are marked below."}
      </p>
      <ul className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {technologies.map((tech) => (
          <li key={tech.name}>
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
    <div className="max-w-xl space-y-2">
      <TechCard tech={tech} />
      <p className="text-xs text-slate-500">{liveNote(state.data.fetched_at)}</p>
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
        <h2 id="your-tech" className="flex items-center gap-2 text-lg font-semibold text-white">
          <Globe className="size-5 text-indigo-300" aria-hidden />
          Your technologies
        </h2>
        <YourTechnologies state={mine} />
      </section>

      <section aria-labelledby="lookup" className="space-y-4">
        <h2 id="lookup" className="text-lg font-semibold text-white">
          Look up a technology
        </h2>
        <form onSubmit={runLookup} className="flex max-w-xl items-end gap-2">
          <div className="flex-1 space-y-1.5">
            <Label htmlFor="tech-lookup">Technology name</Label>
            <Input
              id="tech-lookup"
              type="search"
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
        <LookupResult state={lookup} />
      </section>

    </div>
  );
}

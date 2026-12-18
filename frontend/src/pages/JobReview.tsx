import {
  ArrowLeft,
  ArrowRight,
  Building2,
  CalendarClock,
  Check,
  CircleCheck,
  Copy,
  Gauge,
  MapPin,
  Plus,
  Puzzle,
  RefreshCw,
  Send,
  Sparkles,
  Star,
  TriangleAlert,
  UsersRound,
} from "lucide-react";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { fmtD } from "@/components/pv";
import { FitRing, ScoreRing, qualityStroke } from "@/components/talent/FitRing";
import { SkillChips } from "@/components/talent/SkillChips";
import { filterChip } from "@/components/talent/ThresholdChips";
import { Button, buttonVariants, focusRing } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Badge, Card, Input, Label, Progress, Skeleton, StatCard, StatusChip, Textarea, type BadgeTone } from "@/components/ui/primitives";
import { Tabs } from "@/components/ui/tabs";
import { errorMessage } from "@/lib/api";
import {
  CANDIDATE_STATUS_TONE,
  DEFAULT_EMAIL_BODY,
  EMAIL_PLACEHOLDERS,
  LOG_MODE_NOTE,
  canEmail,
  emailResultMessage,
  fillTemplate,
  fixable,
  highlightParts,
  jobStatusLabel,
  profileName,
  wordCount,
} from "@/lib/hiring";
import { hiringApi } from "@/lib/hiringApi";
import type { HiringJob, HiringReview, HiringSuggestion, SuggestedProfile } from "@/lib/hiringTypes";
import { pastelCallout } from "@/lib/reportTone";
import { cn } from "@/lib/utils";
import { useAuth } from "@/store/auth";
import { useTalent } from "@/store/talent";

import { STATUS_TONE } from "./HiringDashboard";

type Tab = "ai" | "roles" | "email" | "tailor" | "profiles";
const TABS: Tab[] = ["ai", "roles", "email", "tailor", "profiles"];
const EMAIL_KEY = "techparity-outreach-email";
const THRESHOLDS = [80, 65, 50, 0] as const;

interface EmailDraft {
  from_name: string;
  reply_to: string;
  company: string;
  subject: string;
  body: string;
}

function readEmail(): Partial<EmailDraft> {
  try {
    const data: unknown = JSON.parse(localStorage.getItem(EMAIL_KEY) ?? "null");
    return data && typeof data === "object" ? (data as Partial<EmailDraft>) : {};
  } catch {
    return {};
  }
}

const SEV_BORDER = { high: "border-l-danger", med: "border-l-warning", low: "border-l-line-strong" } as const;
const SEV_TONE: Record<HiringSuggestion["severity"], BadgeTone> = { high: "danger", med: "warning", low: "neutral" };
const SEV_LABEL = { high: "High", med: "Medium", low: "Low" } as const;
/** Text colour for a 0-100 match percentage. */
const pctInk = (pct: number) => (pct >= 75 ? "text-success-fg" : pct >= 50 ? "text-warning-fg" : "text-danger-fg");
/** An ATS keyword highlighted inside the JD text. */
const markClass = "rounded-sm bg-primary-soft px-0.5 text-primary-soft-fg";
/** A boxed block of text inside a tab (preview, JD text). */
const inset = "rounded-lg border border-line bg-canvas p-4 text-sm leading-relaxed text-body";

function SectionTitle({ children, className }: { children: ReactNode; className?: string }) {
  return <h3 className={cn("text-sm font-semibold text-fg", className)}>{children}</h3>;
}

function Field({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id} className="block">
        {label}
      </Label>
      {children}
    </div>
  );
}

/** Readable text for an opaque fix operation from the API. */
function fixText(fix: unknown): string | null {
  if (typeof fix === "string") return fix;
  if (fix && typeof fix === "object") {
    const f = fix as Record<string, unknown>;
    for (const key of ["to", "after", "text", "replace"]) if (typeof f[key] === "string" && f[key]) return f[key] as string;
  }
  return null;
}

/** One job's JD review: AI suggestions, matched roles, outreach email, tailoring and suggested profiles. */
export default function JobReview() {
  const jobId = Number(useParams().id);
  const navigate = useNavigate();
  const user = useAuth((s) => s.user);
  const blind = useTalent((s) => s.blind);
  const [params, setParams] = useSearchParams();
  const t = params.get("tab") as Tab | null;
  const tab: Tab = t && TABS.includes(t) ? t : "ai";
  const setTab = (next: Tab) => setParams({ tab: next }, { replace: true });

  const [J, setJ] = useState<HiringJob | null>(null);
  const [review, setReview] = useState<HiringReview | null>(null);
  const [profiles, setProfiles] = useState<SuggestedProfile[]>([]);
  const [emailMode, setEmailMode] = useState<"brevo" | "resend" | "smtp" | "log" | null>(null);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [tailored, setTailored] = useState("");
  const [threshold, setThreshold] = useState<(typeof THRESHOLDS)[number]>(0);
  const [sendTo, setSendTo] = useState<SuggestedProfile | null>(null);
  const [busy, setBusy] = useState(false);
  const [em, setEm] = useState<EmailDraft>(() => {
    const s = readEmail();
    return {
      from_name: s.from_name ?? user?.name ?? "",
      reply_to: s.reply_to ?? user?.email ?? "",
      company: s.company ?? "",
      subject: s.subject ?? "{role} opportunity at {company}",
      body: s.body ?? DEFAULT_EMAIL_BODY,
    };
  });

  const loadProfiles = useCallback(() => {
    hiringApi.profiles(jobId).then(
      (o) => {
        setProfiles(o.profiles);
        setEmailMode(o.email_mode);
      },
      // One id for every job-page error, so a refused job (e.g. trial ended) shows one toast, not one per call.
      (e) => toast.error(errorMessage(e), { id: "job-review" }),
    );
  }, [jobId]);

  useEffect(() => {
    let live = true;
    hiringApi.get(jobId).then(
      (j) => {
        if (!live) return;
        setJ(j);
        setEm((e) => (e.company ? e : { ...e, company: j.client ?? "" }));
        // Only once the job loaded: a bad job id gives one "not found" toast, not one per call.
        hiringApi.review(jobId).then(
          (r) => {
            if (!live) return;
            setReview(r);
            setTailored(r.tailored_jd);
          },
          (e) => {
            if (!live) return;
            setReviewError(errorMessage(e));
            toast.error(errorMessage(e), { id: "job-review" });
          },
        );
        loadProfiles();
      },
      (e) => {
        toast.error(errorMessage(e), { id: "job-review" });
        navigate("/hiring", { replace: true });
      },
    );
    return () => {
      live = false;
    };
  }, [jobId, navigate, loadProfiles]);

  const setEmail = (patch: Partial<EmailDraft>) =>
    setEm((e) => {
      const next = { ...e, ...patch };
      try {
        localStorage.setItem(EMAIL_KEY, JSON.stringify(next));
      } catch {
        // storage blocked
      }
      return next;
    });

  const applied = (out: { job: HiringJob; review: HiringReview }) => {
    setJ(out.job);
    setReview(out.review);
    setTailored(out.review.tailored_jd);
    loadProfiles();
  };

  const fix = async (s: HiringSuggestion | null) => {
    setBusy(true);
    try {
      applied(await hiringApi.applyFixes(jobId, s ? [s.id] : []));
      toast(s ? `Applied: ${s.title}` : "Applied the available fixes — reviewing again");
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const adoptTailored = async () => {
    setBusy(true);
    try {
      applied(await hiringApi.useTailored(jobId, tailored));
      setTab("ai");
      toast("Using the tailored JD — reviewing again");
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  // Filled the same way the server fills the email it sends (company, skills, first name).
  const company = em.company.trim() || J?.client || user?.name || "";
  const vars = (p: SuggestedProfile | null) => ({
    candidate: p ? p.name || "there" : "Candidate",
    role: J?.role ?? "",
    company,
    location: J?.location ?? "",
    matched: p?.matched ?? [],
    from_name: em.from_name,
  });

  const send = async () => {
    if (!sendTo) return;
    setBusy(true);
    try {
      const out = await hiringApi.email(jobId, {
        key: sendTo.key,
        subject: em.subject,
        body: em.body,
        from_name: em.from_name,
        reply_to: em.reply_to,
        company,
      });
      toast(emailResultMessage(sendTo.name, out));
      setProfiles((all) => all.map((p) => (p.key === sendTo.key ? { ...p, contacted: true } : p)));
      setSendTo(null);
      hiringApi.get(jobId).then(setJ, () => undefined);
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  if (!J)
    return (
      <div className="space-y-4" aria-busy="true" aria-label="Loading the job">
        <Skeleton className="h-8 w-64" />
        <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-24" />
          ))}
        </div>
        <Skeleton className="h-80" />
      </div>
    );

  const sug = review?.suggestions ?? [];
  const canFix = fixable(sug);
  const emailOk = canEmail(J);
  const words = review?.words ?? wordCount(J.jd_text);
  const q = review?.quality ?? J.quality ?? 0;
  const best = profiles[0];
  const shown = profiles.filter((p) => p.fit >= threshold);
  const preview = profiles.find((p) => p.email) ?? null;

  let body: ReactNode = <p className="text-sm text-muted">{reviewError ?? "Reviewing the JD…"}</p>;
  if (review && tab === "ai") {
    body = (
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <SectionTitle>How to improve this JD</SectionTitle>
            {canFix.length > 0 && (
              <Button size="sm" disabled={busy} onClick={() => void fix(null)}>
                <Sparkles aria-hidden />
                Fix all ({canFix.length})
              </Button>
            )}
          </div>
          {sug.length ? (
            <ul className="mt-3 space-y-2.5">
              {sug.map((s) => {
                const fixes = s.fixes.map(fixText).filter((x): x is string => !!x);
                return (
                  <li className={cn("rounded-lg border border-l-[3px] border-line bg-surface p-3.5", SEV_BORDER[s.severity])} key={s.id}>
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="flex min-w-0 flex-wrap items-center gap-2">
                        <Badge tone={SEV_TONE[s.severity]}>{SEV_LABEL[s.severity]}</Badge>
                        <b className="font-semibold text-fg">{s.title}</b>
                      </div>
                      {s.fixes.length > 0 && (
                        <Button variant="secondary" size="sm" disabled={busy} onClick={() => void fix(s)}>
                          Apply fix
                        </Button>
                      )}
                    </div>
                    <p className="my-1.5 text-sm text-muted">{s.desc}</p>
                    {s.evidence.map((e) => (
                      <div className="break-words font-mono text-xs text-danger-fg line-through" key={e}>
                        {e}
                      </div>
                    ))}
                    {fixes.map((f) => (
                      <div className="break-words font-mono text-xs text-success-fg" key={f}>
                        {s.evidence.length ? "" : "+ "}
                        {f}
                      </div>
                    ))}
                  </li>
                );
              })}
            </ul>
          ) : (
            <div className="mt-3 rounded-lg border border-line bg-surface p-3.5">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="success">Good</Badge> <b className="font-semibold text-fg">No issues found</b>
              </div>
              <p className="mt-1.5 text-sm text-muted">This JD is clear, specific and inclusive.</p>
            </div>
          )}
          {review.strengths.length > 0 && (
            <>
              <p className="mb-2 mt-5 text-xs font-semibold uppercase tracking-wide text-muted">What's already good</p>
              <ul className="space-y-1.5">
                {review.strengths.map((s) => (
                  <li key={s} className="flex items-start gap-2 text-sm text-body">
                    <CircleCheck className="mt-0.5 size-4 shrink-0 text-success-fg" aria-hidden />
                    {s}
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
        <div className="min-w-0">
          <SectionTitle>ATS keywords in this JD</SectionTitle>
          <p className="mt-1 text-xs text-muted">Candidates are scored against these skills. Equivalent skills (e.g. AWS ↔ Azure) count as partial matches.</p>
          {review.categories.map((c) => (
            <div key={c.name} className="mt-3">
              <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-muted">{c.name}</p>
              <div className="flex flex-wrap gap-1.5">
                {c.skills.map((k) => (
                  <Badge tone="sky" key={k}>
                    {k}
                  </Badge>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  } else if (review && tab === "roles") {
    body = (
      <>
        <p className="mb-4 text-sm text-muted">
          Standard roles this JD lines up with, from the skills it asks for and the title. Use the closest one to sanity-check the title and level.
        </p>
        <div className="grid gap-3 md:grid-cols-2">
          {review.roles.map((r, i) => (
            <div className={cn("space-y-2 rounded-lg border bg-surface p-4", i === 0 ? "border-pastel-mint-ink/50 ring-1 ring-pastel-mint-ink/30" : "border-line")} key={r.title}>
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <b className="font-semibold text-fg">{r.title}</b>
                  {i === 0 && (
                    <Badge tone="mint" className="ml-2 align-middle">
                      Closest
                    </Badge>
                  )}
                  <div className="text-xs text-muted">
                    {r.domain} · {r.level}
                  </div>
                </div>
                <b className={cn("font-semibold tabular-nums", pctInk(r.pct))}>{r.pct}%</b>
              </div>
              <Progress value={r.pct} color="rgb(var(--tp-pastel-mint-ink))" label={`${r.title} ${r.pct}%`} />
              <div className="flex flex-wrap gap-1.5">
                {r.matched.map((k) => (
                  <Badge tone="success" key={k}>
                    <Check className="size-3" aria-hidden />
                    <span className="sr-only">In your JD: </span>
                    {k}
                  </Badge>
                ))}
                {r.missing.map((k) => (
                  <Badge key={k} title="Typical for this role but not in your JD">
                    <Plus className="size-3" aria-hidden />
                    <span className="sr-only">Not in your JD: </span>
                    {k}
                  </Badge>
                ))}
              </div>
            </div>
          ))}
        </div>
      </>
    );
  } else if (review && tab === "email") {
    body = (
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <div className="min-w-0 space-y-3">
          <SectionTitle>Outreach email</SectionTitle>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field id="em-fn" label="From name">
              <Input id="em-fn" value={em.from_name} placeholder="Your name" onChange={(e) => setEmail({ from_name: e.target.value })} />
            </Field>
            <Field id="em-fe" label="Reply-to email (replies go here)">
              <Input id="em-fe" value={em.reply_to} placeholder="you@company.com" onChange={(e) => setEmail({ reply_to: e.target.value })} />
            </Field>
          </div>
          <Field id="em-co" label="Company">
            <Input id="em-co" value={em.company} placeholder="Company name" onChange={(e) => setEmail({ company: e.target.value })} />
          </Field>
          <Field id="em-su" label="Subject">
            <Input id="em-su" value={em.subject} onChange={(e) => setEmail({ subject: e.target.value })} />
          </Field>
          <Field id="em-bd" label="Email content">
            <Textarea id="em-bd" rows={10} className="font-sans text-sm" value={em.body} onChange={(e) => setEmail({ body: e.target.value })} />
          </Field>
          <p className="text-xs text-muted">
            Placeholders:{" "}
            {EMAIL_PLACEHOLDERS.map((ph) => (
              <code key={ph} className="mr-1 inline-block rounded bg-subtle px-1 font-mono text-[11px] text-body">
                {ph}
              </code>
            ))}
          </p>
          {emailMode === "log" && (
            <p className={cn("flex items-start gap-2 rounded-lg border px-3.5 py-2.5 text-sm", pastelCallout.butter)} role="note">
              <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
              {LOG_MODE_NOTE}: emails you send here are not delivered.
            </p>
          )}
        </div>
        <div className="min-w-0">
          <SectionTitle>Preview for {preview ? profileName(preview, blind) : "a candidate"}</SectionTitle>
          <div className={cn(inset, "mt-3")}>
            <div>
              <span className="text-muted">From:</span> {em.from_name} · <span className="text-muted">Reply-to:</span> {em.reply_to}
            </div>
            <div>
              <span className="text-muted">To:</span> {preview?.email ?? "—"}
            </div>
            <div>
              <span className="text-muted">Subject:</span> {fillTemplate(em.subject, vars(preview))}
            </div>
            <hr className="my-3 border-line" />
            <div className="whitespace-pre-wrap break-words">{fillTemplate(em.body, vars(preview))}</div>
          </div>
          <p className="mt-2 text-xs text-muted">"Send" on a suggested profile sends this email from the server and adds that person to your candidate pool as Contacted.</p>
        </div>
      </div>
    );
  } else if (review && tab === "tailor") {
    body = (
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <div className="min-w-0">
          <div className="flex min-h-8 flex-wrap items-center gap-x-2 gap-y-1">
            <SectionTitle>Your JD</SectionTitle>
            <span className="text-xs text-muted">
              <mark className={markClass}>highlighted</mark> = ATS keywords
            </span>
          </div>
          <div className={cn(inset, "mt-2 whitespace-pre-wrap break-words")}>
            {highlightParts(J.jd_text, review.skills).map((p, i) =>
              p.hit ? (
                <mark key={i} className={markClass}>
                  {p.text}
                </mark>
              ) : (
                <span key={i}>{p.text}</span>
              ),
            )}
          </div>
        </div>
        <div className="min-w-0">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-2">
              <SectionTitle>Tailored JD</SectionTitle> <Badge tone="sky">Structured</Badge>
            </span>
            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={() =>
                  navigator.clipboard?.writeText(tailored).then(
                    () => toast("Tailored JD copied"),
                    () => toast("Select the text and copy it"),
                  )
                }
              >
                <Copy aria-hidden />
                Copy
              </Button>
              <Button size="sm" disabled={busy || tailored.trim().length < 30} onClick={() => void adoptTailored()}>
                <RefreshCw aria-hidden />
                Use this JD
              </Button>
            </div>
          </div>
          <Textarea rows={16} className="mt-2 font-sans text-sm" value={tailored} aria-label="Tailored JD" onChange={(e) => setTailored(e.target.value)} />
        </div>
      </div>
    );
  } else if (tab === "profiles") {
    body = (
      <>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0 max-w-3xl">
            <SectionTitle>Your candidates and suggested profiles ({profiles.length})</SectionTitle>
            <p className="mt-0.5 text-xs text-muted">
              Skora resumes whose owners opted in to employers, plus your own candidate pool, scored against this JD with the Talent Match engine. Sending an
              email adds the person to your candidate pool.
            </p>
          </div>
          <div role="group" aria-label="Minimum fit" className="flex flex-wrap items-center gap-1.5">
            {THRESHOLDS.map((x) => (
              <button type="button" key={x} aria-pressed={threshold === x} className={filterChip(threshold === x)} onClick={() => setThreshold(x)}>
                {x ? `${x}%+` : "All"}
              </button>
            ))}
          </div>
        </div>
        <ul className="mt-4 space-y-2.5">
          {shown.map((c) => (
            <li className="flex flex-wrap items-start gap-4 rounded-lg border border-line bg-surface p-4 sm:flex-nowrap" key={c.key}>
              <FitRing value={c.fit} size={58} caption="fit" />
              <div className="min-w-0 flex-1 space-y-1.5">
                <div className="flex flex-wrap items-center gap-1.5">
                  <b className="font-semibold text-fg">{profileName(c, blind)}</b>
                  {c === best && (
                    <Badge tone="success">
                      <Star className="size-3" aria-hidden />
                      Best match
                    </Badge>
                  )}
                  <Badge>{c.source === "platform" ? "Platform" : "Your pool"}</Badge>
                  {c.contacted && <StatusChip tone={CANDIDATE_STATUS_TONE.contacted}>Contacted · in your pool</StatusChip>}
                </div>
                <p className="text-sm text-muted">{c.headline}</p>
                <p className="text-xs text-body">
                  {c.total_years}y total · {c.relevant_years}y relevant to this JD{J.years ? ` · ${J.years}+ asked` : ""}
                </p>
                <SkillChips
                  matched={c.matched}
                  equivalent={c.partial.map((p) => `${p.skill} (${p.via})`)}
                  missing={c.missing}
                  max={Number.POSITIVE_INFINITY}
                />
              </div>
              <div className="flex w-full shrink-0 flex-col gap-1.5 sm:w-auto sm:items-end">
                {c.email ? (
                  c.contacted ? (
                    <Link className={buttonVariants({ variant: "secondary", size: "sm" })} to={`/hire/candidates?job=${J.id}`}>
                      View in pool
                    </Link>
                  ) : emailOk ? (
                    <Button size="sm" onClick={() => setSendTo(c)}>
                      <Send aria-hidden />
                      Send email
                    </Button>
                  ) : (
                    <span className="text-xs text-muted">{J.status === "Completed" ? "Job completed" : "Job expired"}</span>
                  )
                ) : (
                  <span className="text-xs text-muted">No public email</span>
                )}
              </div>
            </li>
          ))}
        </ul>
        {shown.length === 0 && <p className="mt-4 text-sm text-muted">{profiles.length ? `No one reaches ${threshold}% fit for this JD.` : "No profiles yet."}</p>}
      </>
    );
  }

  const status = jobStatusLabel(J);
  const meta = "inline-flex items-center gap-1";

  return (
    <>
      <Link to={`/hiring/jobs/${J.id}/edit`} className={cn("mb-3 inline-flex items-center gap-1.5 rounded-sm text-sm font-medium text-link hover:underline", focusRing)}>
        <ArrowLeft className="size-4" aria-hidden />
        Back · edit JD
      </Link>
      <PageHeader
        title={
          <span className="inline-flex flex-wrap items-center gap-2">
            {J.role}
            <Badge tone="mint">Employer</Badge>
          </span>
        }
        description={
          <span className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
            <StatusChip tone={STATUS_TONE[status] ?? "neutral"}>{status}</StatusChip>
            {J.client && (
              <span className={meta}>
                <Building2 className="size-3.5 text-faint" aria-hidden />
                {J.client}
              </span>
            )}
            <span className={meta}>
              <MapPin className="size-3.5 text-faint" aria-hidden />
              {J.location}
            </span>
            {J.expiry_date && (
              <span className={meta}>
                <CalendarClock className="size-3.5 text-faint" aria-hidden />
                Expires {fmtD(J.expiry_date)}
              </span>
            )}
            {J.years ? <span>{J.years}+ yrs</span> : null}
            <span>
              {words} words · {review?.skills.length ?? 0} skills
            </span>
          </span>
        }
        actions={
          <>
            <Link className={buttonVariants({ variant: "secondary", size: "sm" })} to="/hiring">
              Hiring dashboard
            </Link>
            <Link className={buttonVariants({ variant: "secondary", size: "sm" })} to="/hiring/jobs/new">
              <Plus aria-hidden />
              New job opening
            </Link>
          </>
        }
      />
      <div className="mb-5 grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        <Card className="flex flex-col items-start gap-2.5 p-4 sm:flex-row sm:items-center sm:gap-3.5">
          <ScoreRing value={q} size={48} caption="JD" label={`JD quality ${q} out of 100`} strokeClass={qualityStroke(q)} />
          <div className="min-w-0">
            <p className="text-xs font-medium text-muted">JD quality</p>
            <p className="mt-0.5 font-semibold text-fg">{review ? (sug.length ? `${sug.length} fixes suggested` : "No issues found") : "Reviewing…"}</p>
            <p className="mt-0.5 text-xs text-muted">{review?.mode === "claude" ? "AI review" : "rules review"}</p>
          </div>
        </Card>
        <StatCard
          label="Level"
          value={review?.level || "—"}
          pastel="peach"
          icon={<Gauge />}
          hint={`${review?.years ? `${review.years}+ years asked · ` : ""}${words} words`}
        />
        <StatCard
          label="Skills detected"
          value={review?.skills.length ?? 0}
          pastel="sky"
          icon={<Puzzle />}
          hint={(review?.categories ?? [])
            .slice(0, 3)
            .map((c) => c.name)
            .join(" · ")}
        />
        <button type="button" className={cn("rounded-lg text-left transition-shadow hover:shadow-pop", focusRing)} onClick={() => setTab("profiles")}>
          <StatCard
            label="Strong match (80%+)"
            value={profiles.filter((c) => c.fit >= 80).length}
            pastel="mint"
            icon={<UsersRound />}
            hint={
              <span className="inline-flex items-center gap-1">
                {profiles.length} suggested{best ? ` · best: ${profileName(best, blind)} ${best.fit}%` : ""}
                <ArrowRight className="size-3" aria-hidden />
              </span>
            }
          />
        </button>
      </div>
      <Card className="p-4 sm:p-5">
        <Tabs
          label="JD review"
          value={tab}
          onChange={setTab}
          items={(
            [
              ["ai", "Suggestions", sug.length],
              ["roles", "Matched roles", null],
              ["email", "Email content", null],
              ["tailor", "Tailor the job", null],
              ["profiles", "Suggested profiles", profiles.length],
            ] as const
          ).map(([k, l, n]) => ({
            value: k,
            label: (
              <span className="inline-flex items-center gap-1.5">
                {l}
                {n !== null && (
                  <Badge tone="mint" className="px-1.5 py-0">
                    {n}
                  </Badge>
                )}
              </span>
            ),
          }))}
        />
        <div role="tabpanel" className="mt-5">
          {body}
        </div>
      </Card>
      <div className="mt-5 flex justify-end">
        <Link className={cn(buttonVariants(), "max-sm:w-full")} to={`/hire?job=${J.id}`}>
          Rank my candidate pool in Talent Match
          <ArrowRight aria-hidden />
        </Link>
      </div>

      <Dialog
        open={!!sendTo}
        onClose={() => setSendTo(null)}
        title={sendTo ? `Send email to ${profileName(sendTo, blind)}?` : "Send email"}
        description={sendTo ? `From ${em.from_name} · Reply-to ${em.reply_to} · To ${sendTo.email}` : undefined}
        footer={
          <>
            <Button variant="secondary" onClick={() => setSendTo(null)}>
              Cancel
            </Button>
            <Button disabled={!em.from_name.trim() || !em.reply_to.trim()} loading={busy} onClick={() => void send()}>
              {!busy && <Send aria-hidden />}
              Send
            </Button>
          </>
        }
      >
        {sendTo && (
          <div className="space-y-3">
            {emailMode === "log" && (
              <p className={cn("flex items-start gap-2 rounded-lg border px-3.5 py-2.5 text-sm", pastelCallout.butter)} role="note">
                <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
                {LOG_MODE_NOTE}: it won't reach {profileName(sendTo, blind)}.
              </p>
            )}
            <div className={cn(inset, "whitespace-pre-wrap break-words")}>
              <b className="font-semibold text-fg">{fillTemplate(em.subject, vars(sendTo))}</b>
              {"\n\n"}
              {fillTemplate(em.body, vars(sendTo))}
            </div>
            <p className={cn("rounded-lg border px-3.5 py-2.5 text-sm", pastelCallout.sky)}>
              After sending, this person is in your candidate pool. Someone new is added for this job as <b className="font-semibold">Contacted</b>; someone
              already in your pool keeps their status and job.
            </p>
          </div>
        )}
      </Dialog>
    </>
  );
}

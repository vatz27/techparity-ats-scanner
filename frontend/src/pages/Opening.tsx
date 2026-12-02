import { ArrowLeft, BriefcaseBusiness, Building2, CalendarClock, CalendarDays, CircleCheck, MapPin, Send } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";

import { PageHeader } from "@/components/Layout";
import { MatchMeter } from "@/components/OpeningMatch";
import { fmtD } from "@/components/pv";
import { Button, buttonVariants } from "@/components/ui/button";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, Label, Select, Skeleton, StatusChip } from "@/components/ui/primitives";
import { errorMessage } from "@/lib/api";
import { openingApi } from "@/lib/openingApi";
import { applyState, isConfidential, openingLocation } from "@/lib/openings";
import type { OpeningDetail } from "@/lib/openingTypes";

/** One job opening: the full JD, the seeker's match, and Apply with a resume they choose. */
export default function Opening() {
  const { id } = useParams();
  const jobId = Number(id);
  const navigate = useNavigate();
  const [job, setJob] = useState<OpeningDetail | null>(null);
  const [resumeId, setResumeId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);

  useEffect(() => {
    setSent(false);
    openingApi.get(jobId).then(
      (j) => {
        setJob(j);
        setResumeId(j.my_resumes[0]?.id ?? null);
      },
      (e) => {
        toast.error(errorMessage(e));
        navigate("/openings", { replace: true });
      },
    );
  }, [jobId, navigate]);

  if (!job)
    return (
      <div aria-busy="true" aria-label="Loading the job" className="space-y-4">
        <Skeleton className="h-8 w-64" />
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
          <Skeleton className="h-96" />
          <Skeleton className="h-56" />
        </div>
      </div>
    );

  const state = applyState(job, job.my_resumes);
  const facts: [typeof MapPin, string][] = [
    [Building2, job.company],
    [MapPin, openingLocation(job)],
    ...(job.years ? ([[BriefcaseBusiness, `${job.years}+ yrs`]] as [typeof MapPin, string][]) : []),
  ];

  const apply = async () => {
    if (resumeId === null) return;
    setBusy(true);
    try {
      await openingApi.apply(job.id, resumeId);
      setJob({ ...job, applied: true });
      setSent(true);
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <Link to="/openings" className="mb-3 inline-flex items-center gap-1.5 rounded-sm text-sm font-medium text-muted hover:text-fg hover:no-underline">
        <ArrowLeft className="size-4" aria-hidden />
        Job openings
      </Link>
      <PageHeader
        title={job.role}
        description={
          <span className="flex flex-wrap gap-x-4 gap-y-1">
            {facts.map(([Icon, text]) => (
              <span key={text} className="inline-flex items-center gap-1.5">
                <Icon className="size-4 shrink-0" aria-hidden />
                {text}
              </span>
            ))}
          </span>
        }
      />
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
        <Card className="min-w-0">
          <CardHeader>
            <CardTitle>Job description</CardTitle>
            <CardDescription className="flex flex-wrap items-center gap-x-4 gap-y-1">
              <span className="inline-flex items-center gap-1.5">
                <CalendarDays className="size-4" aria-hidden />
                Posted {fmtD(job.updated_at)}
              </span>
              {job.expiry_date && (
                <span className="inline-flex items-center gap-1.5">
                  <CalendarClock className="size-4" aria-hidden />
                  Open until {fmtD(job.expiry_date)}
                </span>
              )}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            {job.skills.length > 0 && (
              <div className="flex flex-wrap gap-1.5" aria-label="Skills">
                {job.skills.map((s) => (
                  <Badge key={s} tone="lavender">
                    {s}
                  </Badge>
                ))}
              </div>
            )}
            <div className="whitespace-pre-wrap break-words border-t border-line pt-5 text-sm leading-relaxed text-body">{job.jd_text}</div>
          </CardContent>
        </Card>

        <aside className="flex flex-col gap-4 lg:sticky lg:top-[4.5rem]" aria-label="Apply">
          <Card>
            <CardHeader>
              <CardTitle>Apply</CardTitle>
              {state === "ready" && !sent && (
                <CardDescription>The employer gets this resume as text, with the name and email written on it. Applying shares it with them.</CardDescription>
              )}
            </CardHeader>
            <CardContent className="space-y-4">
              {sent && (
                <div role="status" className="flex items-start gap-2 rounded-lg bg-success-soft p-3 text-sm text-success-fg">
                  <CircleCheck className="mt-0.5 size-4 shrink-0" aria-hidden />
                  <span>
                    Application sent. Your resume is now with {isConfidential(job) ? "the employer" : job.company}.{" "}
                    <Link to="/openings?tab=applied" className="font-semibold text-success-fg underline">
                      See my applications
                    </Link>
                  </span>
                </div>
              )}
              {state === "applied" && !sent && (
                <div className="space-y-2 text-sm text-muted">
                  <StatusChip tone="success">Applied</StatusChip>
                  <p>
                    You've applied to this job. <Link to="/openings?tab=applied">See my applications</Link>
                  </p>
                </div>
              )}
              {state === "no-resume" && (
                <div className="space-y-3 text-sm text-muted">
                  <p>You need a resume to apply. Build one in the Resume builder, then come back to apply.</p>
                  <Link to="/resumes/new" className={buttonVariants({ className: "w-full" })}>
                    Build one in the Resume builder
                  </Link>
                </div>
              )}
              {state === "ready" && (
                <>
                  <div className="space-y-1.5">
                    <Label htmlFor="apply-resume">Resume to send</Label>
                    <Select id="apply-resume" value={resumeId ?? ""} onChange={(e) => setResumeId(Number(e.target.value))}>
                      {job.my_resumes.map((r) => (
                        <option key={r.id} value={r.id}>
                          {r.title}
                        </option>
                      ))}
                    </Select>
                  </div>
                  <Button className="w-full" loading={busy} disabled={resumeId === null} onClick={() => void apply()}>
                    {!busy && <Send aria-hidden />}
                    {busy ? "Applying…" : "Apply"}
                  </Button>
                </>
              )}
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Your match</CardTitle>
              {job.match === null && <CardDescription>Build a resume to see how well you match this job.</CardDescription>}
            </CardHeader>
            {job.match !== null && (
              <CardContent className="space-y-3">
                <MatchMeter match={job.match} />
                <p className="text-xs text-muted">Against "{job.my_resumes[0]?.title}", scored the way the employer's Talent Match scores it.</p>
              </CardContent>
            )}
          </Card>
        </aside>
      </div>
    </>
  );
}

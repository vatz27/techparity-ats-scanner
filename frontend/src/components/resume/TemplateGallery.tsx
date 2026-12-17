import { Check, Target } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";

import { buttonVariants, focusRing } from "@/components/ui/button";
import { Badge, Card, Switch } from "@/components/ui/primitives";
import { DOMAINS, LEVELS } from "@/lib/resumeData";
import type { ResumeData } from "@/lib/resumeTypes";
import { filterTemplates, fitsDomain, fitsLevel, TEMPLATES, type Template, type TemplateFilter, type TemplateRecommendation } from "@/lib/templates";
import { cn } from "@/lib/utils";

import { ChipCount } from "./Chip";
import { Thumb } from "./ResumeView";
import { Chip, Modal, tplTone } from "./ui";

/** galleryModal: all 28 designs previewed with the person's resume, filtered by level, domain and ATS. */
export function TemplateGallery({
  open,
  onClose,
  data,
  current,
  recs,
  readiness,
  onPick,
}: {
  open: boolean;
  onClose: () => void;
  data: ResumeData;
  current: string | null;
  recs: TemplateRecommendation[];
  readiness: number;
  onPick: (id: string) => void;
}) {
  const [f, setF] = useState<TemplateFilter>({ level: "All", domain: "All", atsOnly: false });
  const list = useMemo(() => filterTemplates(recs, f), [recs, f]);
  const cnt = (fn: (t: Template) => boolean) => TEMPLATES.filter(fn).length;
  return (
    <Modal
      open={open}
      onClose={onClose}
      size="xl"
      title="Choose a template"
      description={`28 designs, previewed with your resume. ATS picks come from your resume's ATS readiness (${readiness}/100).`}
    >
      <div className="mb-4 space-y-3">
        <FilterRow label="Career level">
          {["All", ...LEVELS].map((l) => (
            <Chip key={l} on={f.level === l} onClick={() => setF({ ...f, level: l })}>
              {l}
              <ChipCount n={l === "All" ? 28 : cnt((t) => fitsLevel(t, l))} />
            </Chip>
          ))}
        </FilterRow>
        <FilterRow label="Domain / dept.">
          {["All", ...DOMAINS].map((d) => (
            <Chip key={d} on={f.domain === d} onClick={() => setF({ ...f, domain: d })}>
              {d}
              <ChipCount n={d === "All" ? 28 : cnt((t) => fitsDomain(t, d))} />
            </Chip>
          ))}
        </FilterRow>
        <Switch label="ATS recommended only" checked={f.atsOnly} onChange={(e) => setF({ ...f, atsOnly: e.target.checked })} />
      </div>
      <p className="mb-2 text-sm text-muted" aria-live="polite">
        {list.length} templates
      </p>
      {list.length ? (
        <div className="grid grid-cols-[repeat(auto-fill,minmax(170px,1fr))] gap-3.5">
          {list.map((r) => (
            <TemplateTile key={r.id} rec={r} data={data} applied={current === r.id} onApply={() => onPick(r.id)} />
          ))}
        </div>
      ) : (
        <p className="text-sm text-muted">No templates match these filters.</p>
      )}
    </Modal>
  );
}

function FilterRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="group" aria-label={label} className="flex flex-col gap-2 sm:flex-row sm:items-start">
      <span className="shrink-0 pt-1.5 text-xs font-semibold text-muted sm:w-28">{label}</span>
      <div className="flex flex-wrap gap-1.5">{children}</div>
    </div>
  );
}

/** A template card: preview, ATS pick / Applied badges, ATS score and Apply. */
export function TemplateTile({
  rec,
  data,
  applied,
  onApply,
  showReasons = false,
}: {
  rec: TemplateRecommendation;
  data: ResumeData;
  applied: boolean;
  onApply: () => void;
  showReasons?: boolean;
}) {
  const t = rec.template;
  return (
    <Card
      className={cn(
        "relative flex cursor-pointer flex-col gap-2 p-3 transition-colors hover:border-primary",
        focusRing,
        applied && "border-primary ring-1 ring-primary",
      )}
      role="button"
      tabIndex={0}
      aria-label={`Apply ${t.name}`}
      onClick={onApply}
      onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onApply())}
    >
      <div className="absolute left-5 top-5 z-[2] flex flex-wrap gap-1">
        {rec.atsPick && (
          <Badge tone="success" className="shadow-card">
            <Target className="size-3" aria-hidden />
            ATS pick
          </Badge>
        )}
        {applied && (
          <Badge tone="primary" className="shadow-card">
            <Check className="size-3" aria-hidden />
            Applied
          </Badge>
        )}
      </div>
      <Thumb data={data} templateId={t.id} />
      <h3 className="flex items-center justify-between gap-1.5 text-sm font-semibold text-fg">
        <span className="min-w-0 truncate">{t.name}</span>
        <Badge tone={tplTone(t.ats)}>ATS {t.ats}</Badge>
      </h3>
      <p className="text-xs text-muted">{showReasons ? rec.reasons.join(" · ") : t.tag}</p>
      <span aria-hidden className={cn(buttonVariants({ size: "sm", variant: applied || showReasons ? "secondary" : "default" }), "mt-auto w-full")}>
        {applied ? "Applied" : "Apply"}
      </span>
    </Card>
  );
}

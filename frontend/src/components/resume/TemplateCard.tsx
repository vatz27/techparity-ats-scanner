import { ChevronDown, Download, FileText, Palette, Target } from "lucide-react";
import { useState, type ReactNode } from "react";

import { Button, focusRing } from "@/components/ui/button";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle, Label, Select } from "@/components/ui/primitives";
import type { ResumeData, ResumePatch } from "@/lib/resumeTypes";
import { ACCENTS, atsPicks, FONTS, getTemplate, TEMPLATES, type Template, type TemplateRecommendation } from "@/lib/templates";
import { cn } from "@/lib/utils";

import { Thumb } from "./ResumeView";
import { Chip, insetBox, tplTone } from "./ui";

export interface TemplateChoice {
  templateId: string | null;
  accent: string | null;
  font: string | null;
}

type OnChange = (patch: Pick<ResumePatch, "template_id" | "accent" | "font">) => void;

/** Accent swatches: the first is the template's own colour (stored as null). The swatch colours are resume data. */
export function Swatches({ choice, onChange }: { choice: TemplateChoice; onChange: OnChange }) {
  const t = getTemplate(choice.templateId);
  return (
    <div className="flex flex-wrap gap-2" role="group" aria-label="Accent colour">
      {[t.accent, ...ACCENTS].map((c, i) => {
        const on = i === 0 ? !choice.accent : choice.accent === c;
        return (
          <button
            key={`${c}-${i}`}
            type="button"
            style={{ background: c }}
            className={cn(
              "size-6 rounded-full border border-fg/20 transition-shadow",
              focusRing,
              on && "ring-2 ring-primary ring-offset-2 ring-offset-surface",
            )}
            aria-label={i === 0 ? `Template colour ${c}` : `Accent ${c}`}
            aria-pressed={on}
            title={i === 0 ? "Template colour" : c}
            onClick={() => onChange({ accent: i === 0 ? null : c })}
          />
        );
      })}
    </div>
  );
}

function FontSel({ id, choice, onChange }: { id: string; choice: TemplateChoice; onChange: OnChange }) {
  return (
    <Select id={id} value={choice.font || "Template default"} onChange={(e) => onChange({ font: e.target.value === "Template default" ? null : e.target.value })}>
      {FONTS.map((f) => (
        <option key={f}>{f}</option>
      ))}
    </Select>
  );
}

/** A scrolling list of templates to pick from, each with its ATS score. */
function TemplateList({ items, current, onPick, className }: { items: Template[]; current: string | null; onPick: (id: string) => void; className?: string }) {
  return (
    <div className={cn("flex max-h-[250px] flex-col gap-0.5 overflow-y-auto", className)}>
      {items.map((x) => {
        const on = x.id === current;
        return (
          <button
            key={x.id}
            type="button"
            aria-pressed={on}
            className={cn(
              "flex items-center justify-between gap-2 rounded-md px-2 py-1.5 text-left text-sm transition-colors",
              focusRing,
              on ? "bg-primary-soft font-medium text-primary-soft-fg" : "text-body hover:bg-subtle hover:text-fg",
            )}
            onClick={() => onPick(x.id)}
          >
            <span className="min-w-0 truncate">{x.name}</span>
            <Badge tone={tplTone(x.ats)}>ATS {x.ats}</Badge>
          </button>
        );
      })}
    </div>
  );
}

/** The resume builder's "2. Template" card (tplCard). */
export function TemplateCard({
  data,
  choice,
  recs,
  onChange,
  onBrowse,
  onPdf,
  onWord,
  collapsible = false,
}: {
  data: ResumeData;
  choice: TemplateChoice;
  recs: TemplateRecommendation[];
  onChange: OnChange;
  onBrowse: () => void;
  onPdf: () => void;
  onWord: () => void;
  /** Editing a saved resume: the card starts folded, and folds again once a template is picked. */
  collapsible?: boolean;
}) {
  const t = getTemplate(choice.templateId);
  const picks = atsPicks(recs);
  const [open, setOpen] = useState(!collapsible);
  const [shown, setShown] = useState(choice.templateId);
  // A new resume becomes a saved one once it has content: the card folds then too, so the form is what's on screen.
  const [wasCollapsible, setWasCollapsible] = useState(collapsible);
  if (wasCollapsible !== collapsible) {
    setWasCollapsible(collapsible);
    setOpen(!collapsible);
  }
  if (shown !== choice.templateId) {
    setShown(choice.templateId);
    if (collapsible) setOpen(false);
  }
  const downloads = (
    <>
      <Button variant="secondary" onClick={onPdf}>
        <Download aria-hidden />
        Download PDF
      </Button>
      <Button variant="secondary" onClick={onWord}>
        <FileText aria-hidden />
        Download Word
      </Button>
    </>
  );
  if (!open)
    return (
      <Card className="mb-5 flex flex-wrap items-center gap-3 p-3 pl-4">
        <div className="w-[44px] shrink-0">
          <Thumb data={data} templateId={t.id} accent={choice.accent} font={choice.font} />
        </div>
        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
          <span className="text-sm text-muted">Template</span>
          <span className="font-semibold text-fg">{t.name}</span>
          <Badge tone={tplTone(t.ats)}>ATS {t.ats}</Badge>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" aria-expanded={false} onClick={() => setOpen(true)}>
            <ChevronDown aria-hidden />
            Change template
          </Button>
          {downloads}
        </div>
      </Card>
    );
  return (
    <Card className="mb-5">
      <CardHeader
        actions={
          <>
            {collapsible && (
              <Button variant="ghost" aria-expanded onClick={() => setOpen(false)}>
                <ChevronDown className="rotate-180" aria-hidden />
                Hide
              </Button>
            )}
            <Button onClick={onBrowse}>
              <Palette aria-hidden />
              Browse all 28 templates
            </Button>
          </>
        }
      >
        <CardTitle>2. Template</CardTitle>
        <CardDescription>Choose a design now or change it any time. Changing it never changes your text or your audit scores.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-wrap items-start gap-5">
        <div className="w-[120px] shrink-0">
          <Thumb data={data} templateId={t.id} accent={choice.accent} font={choice.font} />
        </div>
        <div className="min-w-[min(240px,100%)] flex-1 space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-base font-semibold text-fg">{t.name}</span>
            <Badge tone={tplTone(t.ats)}>ATS {t.ats}</Badge>
            <span className="text-sm text-muted">{t.tag}</span>
          </div>
          <div className="space-y-2">
            <p className="flex items-center gap-1.5 text-sm font-medium text-fg">
              <Target className="size-4 text-muted" aria-hidden />
              ATS picks for you
            </p>
            <div className="flex flex-wrap gap-1.5">
              {picks.map((r) => (
                <Chip key={r.id} on={choice.templateId === r.id} onClick={() => onChange({ template_id: r.id, accent: null })}>
                  {r.template.name} · ATS {r.template.ats}
                </Chip>
              ))}
            </div>
          </div>
          <div className="flex flex-wrap items-end gap-x-6 gap-y-4">
            <div className="space-y-2">
              <p className="text-sm font-medium text-fg">Accent colour</p>
              <Swatches choice={choice} onChange={onChange} />
            </div>
            <div className="w-full space-y-1.5 sm:w-[200px]">
              <Label htmlFor="bfont" className="block">
                Font
              </Label>
              <FontSel id="bfont" choice={choice} onChange={onChange} />
            </div>
            {downloads}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

/** The report's "Template & PDF" section (templateSection). */
export function TemplateSection({
  data,
  choice,
  recs,
  readiness,
  level,
  onChange,
  onBrowse,
  onPdf,
  headerIcon,
}: {
  data: ResumeData;
  choice: TemplateChoice;
  recs: TemplateRecommendation[];
  readiness: number;
  level: string;
  onChange: OnChange;
  onBrowse: () => void;
  onPdf: () => void;
  /** An icon tile before the title (the audit report gives every section one). */
  headerIcon?: ReactNode;
}) {
  const t = getTemplate(choice.templateId);
  const picks = atsPicks(recs);
  const pick = (id: string) => onChange({ template_id: id, accent: null });
  return (
    <section id="template">
      <Card>
        <CardHeader
          actions={
            <>
              <Button variant="secondary" size="sm" onClick={onBrowse}>
                Open in resume builder to browse all 28
              </Button>
              <Button size="sm" onClick={onPdf}>
                <Download aria-hidden />
                Download PDF
              </Button>
            </>
          }
        >
          <div className="flex min-w-0 items-start gap-3">
            {headerIcon}
            <div className="min-w-0 space-y-1 pt-0.5">
              <CardTitle>Template & PDF</CardTitle>
              <CardDescription>
                Apply a design to your saved resume. Changing the template never changes your scores; ATS-safe designs keep the keyword view readable.
              </CardDescription>
            </div>
          </div>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-[240px_minmax(0,1fr)] xl:grid-cols-[270px_minmax(0,1fr)_260px]">
          <div className="space-y-3">
            <div className={insetBox}>
              <p className="flex items-center gap-1.5 text-sm font-semibold text-fg">
                <Target className="size-4 text-muted" aria-hidden />
                ATS scan recommends
              </p>
              <p className="mb-2 mt-1 text-xs text-muted">
                ATS readiness {readiness}/100{level ? ` · ${level}` : ""} · {data.domain}.{" "}
                {readiness < 70 ? "Pick an ATS-safe single-column design until you fix the flagged checks." : "You can choose freely."}
              </p>
              <TemplateList items={picks.map((r) => r.template)} current={choice.templateId} onPick={pick} />
            </div>
            <div className={cn(insetBox, "space-y-3")}>
              <div className="space-y-2">
                <p className="text-sm font-semibold text-fg">Accent colour</p>
                <Swatches choice={choice} onChange={onChange} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="tf" className="block">
                  Font
                </Label>
                <FontSel id="tf" choice={choice} onChange={onChange} />
              </div>
            </div>
          </div>
          <div className="mx-auto w-full min-w-0 max-w-[560px]">
            <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2 text-sm text-muted">
              <span>
                Template: <span className="font-semibold text-fg">{t.name}</span> · ATS {t.ats}
              </span>
              <span>Your saved resume</span>
            </div>
            <Thumb data={data} templateId={t.id} accent={choice.accent} font={choice.font} label={`Resume preview in ${t.name}`} />
          </div>
          <div className={cn(insetBox, "md:col-span-2 xl:col-span-1")}>
            <p className="text-sm font-semibold text-fg">Change template</p>
            <TemplateList items={TEMPLATES} current={choice.templateId} onPick={pick} className="mt-1.5 max-h-[520px]" />
          </div>
        </CardContent>
      </Card>
    </section>
  );
}

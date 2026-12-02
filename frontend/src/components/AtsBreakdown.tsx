import { ScanSearch, Sparkles } from "lucide-react";

import { SectionHeader } from "@/components/ReportCard";
import { Badge, Card, Progress } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { toneFill, toneInk } from "@/lib/reportTone";
import type { AtsBreakdown as Breakdown } from "@/lib/types";
import { cn, scoreTone } from "@/lib/utils";

/** What the Keyword ATS view is made of: each parameter an ATS checks, its weight, score and why. */
export function AtsBreakdown({ ats }: { ats?: Breakdown }) {
  if (!ats?.parts.length) return null;
  const total = ats.parts.reduce((n, p) => n + p.weight, 0) || 1;
  // The part costing the most points: weight times what it is missing.
  const worst = [...ats.parts].sort((a, b) => b.weight * (100 - b.score) - a.weight * (100 - a.score))[0];
  const gain = worst && worst.score < 100 ? worst : null;
  return (
    <Card className="overflow-hidden">
      <SectionHeader
        icon={<ScanSearch />}
        tone="peach"
        title="ATS score breakdown"
        description={
          <>
            What an applicant tracking system checks, weighted. Your Keyword ATS view is{" "}
            <span className={cn("font-semibold", toneInk[scoreTone(ats.score)])}>{ats.score}%</span>.
          </>
        }
        actions={
          gain && (
            <Badge tone="warning" className="rounded-full px-2.5 py-1">
              <Sparkles className="size-3.5" aria-hidden />
              Most to gain: <span className="font-semibold">{gain.label}</span>
            </Badge>
          )
        }
      />
      <div className="border-t border-line">
        <Table className="min-w-[560px]">
          <THead>
            <tr>
              <TH>Part</TH>
              <TH className="w-24 text-right">Weight</TH>
              <TH className="w-[38%]">Score</TH>
            </tr>
          </THead>
          <TBody>
            {ats.parts.map((part) => {
              const tone = scoreTone(part.score);
              const top = part.id === gain?.id;
              return (
                <TR key={part.id} className={cn(top && "bg-pastel-peach/70 hover:bg-pastel-peach")}>
                  <TD className="align-top">
                    <p className="flex flex-wrap items-center gap-2 font-medium text-fg">
                      {part.label}
                      {top && (
                        <span className="rounded-full bg-surface px-2 py-0.5 text-[11px] font-semibold text-pastel-peach-ink">Most to gain</span>
                      )}
                    </p>
                    <p className="mt-0.5 text-xs text-muted">{part.detail}</p>
                  </TD>
                  <TD className="text-right align-top text-muted">{Math.round((100 * part.weight) / total)}%</TD>
                  <TD className="align-top">
                    <div className="flex items-center gap-3">
                      <div className="flex-1">
                        <Progress value={part.score} color={toneFill[tone]} label={`${part.label} ${part.score}%`} />
                      </div>
                      <span className={cn("w-11 text-right font-semibold", toneInk[tone])}>{part.score}%</span>
                    </div>
                  </TD>
                </TR>
              );
            })}
          </TBody>
        </Table>
      </div>
    </Card>
  );
}

import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/primitives";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { scorecardNotes } from "@/lib/progress";
import type { Metrics } from "@/lib/types";
import { cn, scoreTone, toneText } from "@/lib/utils";

/** Category | Weight | Score | Notes, heaviest category first. Renders nothing for versions saved before it. */
export function CategoryScorecard({ m }: { m: Metrics }) {
  if (!m.categories?.length) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>Category scorecard</CardTitle>
        <CardDescription>Each category's share of the job and how much of it the resume covers.</CardDescription>
      </CardHeader>
      <CardContent>
        <Table>
          <THead>
            <tr>
              <TH>Category</TH>
              <TH>Weight</TH>
              <TH>Score</TH>
              <TH>Notes</TH>
            </tr>
          </THead>
          <TBody>
            {m.categories.map((c) => (
              <TR key={c.name}>
                <TD className="font-medium text-white">
                  {c.name}
                  {c.biggest_gap && (
                    <Badge tone="poor" className="ml-2">
                      Biggest hidden gap
                    </Badge>
                  )}
                </TD>
                <TD className="tabular-nums">{c.weight_pct}%</TD>
                <TD className={cn("font-semibold tabular-nums", toneText[scoreTone(c.score)])}>{c.score}%</TD>
                <TD>
                  {scorecardNotes(c, m.bullets).map((s, i) => (
                    <span key={i}>
                      {i > 0 && "; "}
                      {s.strong ? <strong className="text-rose-300">{s.text}</strong> : s.text}
                    </span>
                  ))}
                </TD>
              </TR>
            ))}
          </TBody>
        </Table>
      </CardContent>
    </Card>
  );
}

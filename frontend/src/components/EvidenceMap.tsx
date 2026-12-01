import { useEffect, useMemo, useRef, useState } from "react";

import { BridgeAllDialog, BridgeDiff } from "@/components/BridgeAllDialog";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/primitives";
import { bulletId, bulletStatus, evidenceLine, resumeLines, supportedBy } from "@/lib/evidence";
import type { AiStatus, AuditVersion, Bridge, BulletResult } from "@/lib/types";
import { addedLines, cn } from "@/lib/utils";

const STATUS: Record<AiStatus, { label: string; dot: string; tone: "good" | "cyan" | "fair" | "poor" }> = {
  met: { label: "Met", dot: "bg-emerald-400", tone: "good" },
  equivalent: { label: "Equivalent", dot: "bg-cyan-400", tone: "cyan" },
  partial: { label: "Partial", dot: "bg-amber-400", tone: "fair" },
  missing: { label: "Missing", dot: "bg-rose-400", tone: "poor" },
};

export type EvidenceFocus = { requirement: string } | { line: number };
type Selection = EvidenceFocus | null;

function Filter({ on, onChange, children }: { on: boolean; onChange: (on: boolean) => void; children: string }) {
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={() => onChange(!on)}
      className={cn(
        "rounded-md border px-2.5 py-1 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        on ? "border-indigo-500 bg-indigo-950/70 text-indigo-200" : "border-slate-700 text-slate-300 hover:bg-slate-800/70",
      )}
    >
      {children}
    </button>
  );
}

function Requirement({
  bullet,
  id,
  line,
  risky,
  gap,
  selected,
  linked,
  onSelect,
  bridge,
  onBridge,
  bridgeBusy,
}: {
  bullet: BulletResult;
  id: string;
  line: number | null;
  risky: boolean;
  gap: boolean;
  selected: boolean;
  linked: boolean;
  onSelect: () => void;
  bridge?: Bridge;
  onBridge?: (bridges: Bridge[]) => void;
  bridgeBusy: boolean;
}) {
  // Answered No but the resume still names it: the engine's status stands, but not as a green "Met" with no word on it.
  const listedNotDone = gap && bulletStatus(bullet) !== "missing";
  const status = listedNotDone ? { ...STATUS[bulletStatus(bullet)], dot: "bg-amber-400", tone: "fair" as const } : STATUS[bulletStatus(bullet)];
  return (
    <li>
      <button
        type="button"
        aria-pressed={selected}
        onClick={onSelect}
        className={cn(
          "w-full space-y-1.5 rounded-md border px-3 py-2 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
          selected || linked ? "border-indigo-500 bg-indigo-950/40" : "border-slate-800 hover:bg-slate-800/50",
        )}
      >
        <span className="flex flex-wrap items-center gap-1.5">
          <span className={cn("size-2.5 shrink-0 rounded-full", status.dot)} aria-hidden />
          <span className="font-mono text-xs text-slate-500">{id}</span>
          <span className="text-sm font-semibold text-white">{bullet.terms[0]?.name ?? bullet.text}</span>
          <Badge tone={status.tone}>{status.label}</Badge>
          {bullet.importance && (
            <Badge tone={bullet.importance === "must" ? "indigo" : "neutral"}>{bullet.importance === "must" ? "Must-have" : "Nice to have"}</Badge>
          )}
          {risky && <span className="text-xs text-amber-300">ATS can't see it</span>}
          {gap && (
            <Badge tone={listedNotDone ? "fair" : "neutral"}>
              {listedNotDone ? "Listed on your resume, but you said you haven't done it: remove it or back it up" : "You said you haven't done this"}
            </Badge>
          )}
        </span>
        <span className="block text-xs text-slate-400">{bullet.text}</span>
        {selected && (
          <span className="block space-y-1 pt-1">
            {bullet.evidence?.[0] && <span className="block border-l-2 border-slate-600 pl-3 font-mono text-xs text-slate-300">“{bullet.evidence[0]}”</span>}
            {bullet.reason && <span className="block text-xs text-slate-400">{bullet.reason}</span>}
            {!bullet.ai_status && (
              <span className="block text-xs text-slate-400">{bullet.terms.map((t) => `${t.name}: ${t.status}`).join(" · ")}</span>
            )}
            {line === null && bulletStatus(bullet) !== "missing" && (
              <span className="block text-xs text-slate-500">No single resume line to point at.</span>
            )}
          </span>
        )}
      </button>
      {bridge && onBridge && (
        <div className="mt-1 space-y-1.5 rounded-md border border-cyan-900/70 bg-cyan-950/20 px-3 py-2">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-cyan-200">Bridge wording</span>
            <Button variant="secondary" size="sm" className="h-7" onClick={() => onBridge([bridge])} loading={bridgeBusy}>
              Accept
            </Button>
          </div>
          <BridgeDiff bridge={bridge} />
        </div>
      )}
    </li>
  );
}

/**
 * JD requirements on the left, resume lines on the right; clicking either side shows the link to the other.
 * `focus` selects a line or requirement from outside (a Credibility flag); pass a new object to select again.
 * With `onBridge` (the latest version only), Parity Bridge rewordings are offered on their requirements.
 * `genuineGaps` are requirement ids the user answered "No" to in Skill Check-in.
 */
export function EvidenceMap({
  version,
  previous,
  riskOnly,
  onRiskOnlyChange,
  focus,
  onBridge,
  bridgeBusy = false,
  genuineGaps,
}: {
  version: AuditVersion;
  previous?: AuditVersion;
  riskOnly: boolean;
  onRiskOnlyChange: (on: boolean) => void;
  focus?: EvidenceFocus | null;
  onBridge?: (bridges: Bridge[]) => void;
  bridgeBusy?: boolean;
  genuineGaps?: Set<string>;
}) {
  const m = version.metrics;
  const [selection, setSelection] = useState<Selection>(null);
  const [mustOnly, setMustOnly] = useState(false);
  const [bridgeAllOpen, setBridgeAllOpen] = useState(false);
  const bridgeable = Boolean(onBridge);
  const bridges = useMemo(() => (bridgeable ? (m.bridges ?? []) : []), [bridgeable, m.bridges]);
  const bridgeFor = useMemo(() => new Map(bridges.map((b) => [b.requirement_id, b])), [bridges]);
  const lines = useMemo(() => resumeLines(version.resume_text), [version.resume_text]);
  const added = useMemo(() => addedLines(previous?.resume_text, version.resume_text), [previous, version]);
  const links = useMemo(() => m.bullets.map((b) => evidenceLine(b, lines)), [m.bullets, lines]);
  const risk = useMemo(() => new Set(m.wording_risk ?? []), [m.wording_risk]);
  const resumeRef = useRef<HTMLDivElement>(null);

  const selectedIndex = selection && "requirement" in selection ? m.bullets.findIndex((b, i) => bulletId(b, i) === selection.requirement) : -1;
  const activeLine = selection && "line" in selection ? selection.line : selectedIndex >= 0 ? links[selectedIndex] ?? null : null;
  const lineSupports = selection && "line" in selection ? new Set(supportedBy(selection.line, m.bullets, lines)) : new Set<string>();
  const linkedLines = new Set(links.filter((line, i) => line !== null && bulletStatus(m.bullets[i]!) !== "missing"));

  useEffect(() => {
    setSelection(null);
    setBridgeAllOpen(false);
  }, [version.id]);
  useEffect(() => {
    if (focus) setSelection(focus);
  }, [focus]);
  useEffect(() => {
    const box = resumeRef.current;
    const row = activeLine === null ? null : box?.querySelector<HTMLElement>(`[data-line="${activeLine}"]`);
    if (box && row) box.scrollTop = row.offsetTop - box.clientHeight / 3;
  }, [activeLine]);

  const shown = m.bullets
    .map((bullet, index) => ({ bullet, index, id: bulletId(bullet, index) }))
    .filter(({ bullet, id }) => (!mustOnly || bullet.importance !== "nice") && (!riskOnly || risk.has(id)));

  return (
    <Card id="evidence-map">
      <CardHeader>
        <CardTitle>Evidence map</CardTitle>
        <CardDescription>
          Click a requirement to see the resume line that supports it, or a resume line to see which requirements it supports.
          {previous && ` Lines added since ${previous.label} are green.`}
        </CardDescription>
        <div className="flex flex-wrap gap-2 pt-2">
          <Filter on={mustOnly} onChange={setMustOnly}>
            Must-have only
          </Filter>
          <Filter on={riskOnly} onChange={onRiskOnlyChange}>
            Wording risk only
          </Filter>
          {bridges.length > 1 && (
            <Button variant="secondary" size="sm" className="ml-auto h-7" onClick={() => setBridgeAllOpen(true)}>
              Bridge wording for {bridges.length} requirements
            </Button>
          )}
        </div>
      </CardHeader>
      <CardContent className="grid gap-4 lg:grid-cols-2">
        <div className="max-h-[560px] overflow-auto pr-1">
          {shown.length === 0 ? (
            <p className="text-sm text-slate-400">
              {m.bullets.length === 0 ? "No requirement in this job description names a known technology." : "No requirement matches these filters."}
            </p>
          ) : (
            <ol className="space-y-2" aria-label="Job requirements">
              {shown.map(({ bullet, index, id }) => (
                <Requirement
                  key={id}
                  bullet={bullet}
                  id={id}
                  line={links[index] ?? null}
                  risky={risk.has(id)}
                  gap={genuineGaps?.has(id) ?? false}
                  selected={selectedIndex === index}
                  linked={lineSupports.has(id)}
                  onSelect={() => setSelection(selectedIndex === index ? null : { requirement: id })}
                  bridge={bridgeFor.get(id)}
                  onBridge={onBridge}
                  bridgeBusy={bridgeBusy}
                />
              ))}
            </ol>
          )}
        </div>
        <div className="space-y-2">
          {selection && "line" in selection && (
            <p className="text-xs text-slate-300" role="status">
              Line {selection.line + 1} supports{" "}
              {lineSupports.size
                ? m.bullets
                    .filter((b, i) => lineSupports.has(bulletId(b, i)))
                    .map((b) => b.terms[0]?.name ?? b.text)
                    .join(", ")
                : "no requirement in this job description"}
              .
            </p>
          )}
          <div
            ref={resumeRef}
            className="relative max-h-[560px] overflow-auto rounded-md bg-slate-950/70 p-3 font-mono text-xs leading-relaxed text-slate-300"
            aria-label={`Resume text in ${version.label}, ${m.resume_word_count.toLocaleString()} ${m.resume_word_count === 1 ? "word" : "words"}`}
          >
            {lines.map((line, index) => (
              <button
                key={index}
                type="button"
                data-line={index}
                data-active={activeLine === index || undefined}
                onClick={() => setSelection({ line: index })}
                className={cn(
                  "block w-full whitespace-pre-wrap rounded-sm px-1 text-left focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
                  added.has(line.trim()) && "bg-emerald-950/70 text-emerald-200",
                  linkedLines.has(index) && "underline decoration-slate-600 decoration-dotted underline-offset-2",
                  activeLine === index ? "bg-indigo-900/80 text-white ring-1 ring-indigo-400" : "hover:bg-slate-800/60",
                )}
              >
                {line || " "}
              </button>
            ))}
          </div>
        </div>
      </CardContent>
      {bridgeAllOpen && onBridge && (
        <BridgeAllDialog
          bridges={bridges}
          labelOf={(b) => m.bullets.find((bullet, i) => bulletId(bullet, i) === b.requirement_id)?.terms[0]?.name ?? b.requirement_id}
          onAccept={onBridge}
          onClose={() => setBridgeAllOpen(false)}
          busy={bridgeBusy}
        />
      )}
    </Card>
  );
}

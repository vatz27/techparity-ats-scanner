import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Badge } from "@/components/ui/primitives";
import { BRIDGE_SOURCE } from "@/lib/evidence";
import type { Bridge } from "@/lib/types";

/** Bridges accepted in one go; the rest can be accepted after the rescan. */
export const MAX_BRIDGES_AT_ONCE = 10;

/** A bridge's before and after, and why the two tools relate. Shown before anything is accepted. */
export function BridgeDiff({ bridge }: { bridge: Bridge }) {
  return (
    <span className="block space-y-1">
      <del className="block font-mono text-xs text-rose-200/80 decoration-rose-400/60">{bridge.old}</del>
      <ins className="block font-mono text-xs text-emerald-200 no-underline">{bridge.new}</ins>
      <span className="flex flex-wrap items-center gap-1.5 text-xs text-slate-400">
        <Badge tone="cyan">{BRIDGE_SOURCE[bridge.source]}</Badge>
        {bridge.why}
      </span>
    </span>
  );
}

/** Preview of every bridge with a checkbox each (checked: each is backed by the Tech KB or O*NET).
 * Mount it only while open, so every opening starts with all of them selected. */
export function BridgeAllDialog({
  onClose,
  bridges,
  labelOf,
  onAccept,
  busy,
}: {
  onClose: () => void;
  bridges: Bridge[];
  labelOf: (bridge: Bridge) => string;
  onAccept: (bridges: Bridge[]) => void;
  busy: boolean;
}) {
  const shown = bridges.slice(0, MAX_BRIDGES_AT_ONCE);
  const [selected, setSelected] = useState(() => new Set(shown.map((b) => b.requirement_id)));

  const toggle = (id: string) => {
    const next = new Set(selected);
    if (!next.delete(id)) next.add(id);
    setSelected(next);
  };
  const chosen = shown.filter((b) => selected.has(b.requirement_id));

  return (
    <Dialog
      open
      onClose={onClose}
      title="Bridge wording"
      description="Each line keeps your tool and names the job's term next to it, so a keyword ATS finds it. Only these lines change."
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={() => onAccept(chosen)} disabled={chosen.length === 0} loading={busy}>
            Accept selected ({chosen.length})
          </Button>
        </>
      }
    >
      <ul className="space-y-3" aria-label="Suggested rewording">
        {shown.map((bridge) => (
          <li key={bridge.requirement_id}>
            <label className="flex gap-3 rounded-md border border-slate-800 p-3">
              <input
                type="checkbox"
                className="mt-0.5 size-4 shrink-0 accent-indigo-500"
                checked={selected.has(bridge.requirement_id)}
                onChange={() => toggle(bridge.requirement_id)}
              />
              <span className="min-w-0 space-y-1.5">
                <span className="block text-sm font-semibold text-white">
                  {labelOf(bridge)} <span className="font-normal text-slate-500">· line {bridge.line + 1}</span>
                </span>
                <BridgeDiff bridge={bridge} />
              </span>
            </label>
          </li>
        ))}
      </ul>
      {bridges.length > shown.length && (
        <p className="pt-3 text-xs text-slate-400">
          Showing the first {MAX_BRIDGES_AT_ONCE} of {bridges.length}. The rest are offered again after the rescan.
        </p>
      )}
    </Dialog>
  );
}

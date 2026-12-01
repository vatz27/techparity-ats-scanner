import type { ReactNode } from "react";

/** Preview `.stat` tile: small caps label, big number, hint. */
export function StatTile({ label, value, hint }: { label: string; value: ReactNode; hint?: ReactNode; className?: string }) {
  return (
    <div className="stat">
      <span className="xs muted" style={{ letterSpacing: ".06em" }}>
        {label.toUpperCase()}
      </span>
      <div className="v num">{value}</div>
      {hint && <span className="xs muted">{hint}</span>}
    </div>
  );
}

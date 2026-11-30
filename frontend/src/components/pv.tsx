/** Small JSX ports of the preview's helpers: modal(), fitRing(), tone(), fmtD(). Styling comes from styles/preview.css. */
import { useEffect, type ReactNode } from "react";

export const tone = (n: number) => (n >= 75 ? "good" : n >= 50 ? "fair" : "poor");
export const toneC = (n: number) => ({ good: "#34d399", fair: "#fbbf24", poor: "#fb7185" })[tone(n)];
export const fitC = (n: number) => (n >= 80 ? "#34d399" : n >= 65 ? "#818cf8" : n >= 50 ? "#fbbf24" : "#94a3b8");

/** "30 Nov 2026" from an ISO date or date-time. */
export function fmtD(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(/^\d{4}-\d{2}-\d{2}$/.test(iso) ? `${iso}T00:00:00` : iso);
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
}

export function FitRingPv({ value, label = "fit" }: { value: number; label?: string }) {
  const s = Math.round(value);
  return (
    <div className="fitr" style={{ background: `conic-gradient(${fitC(s)} ${s}%, var(--pv-muted) 0)` }} role="img" aria-label={`${label} ${s}%`}>
      <div>
        <div>
          <b className="num">{s}</b>
          {label}
        </div>
      </div>
    </div>
  );
}

/** The preview's modal(): a scrim that closes on outside click or Esc, holding a .modal card. */
export function Modal({ open, onClose, children, wide }: { open: boolean; onClose: () => void; children: ReactNode; wide?: boolean }) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="scrim" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" style={wide ? { width: "min(1120px,100%)" } : undefined}>
        {children}
      </div>
    </div>
  );
}

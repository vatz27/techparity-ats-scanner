// Small building blocks in the approved preview's markup (classes from styles/preview.css).
import { useEffect, useId, type ButtonHTMLAttributes, type ReactNode } from "react";

import { readinessColor } from "@/lib/resumeData";

const cx = (...xs: (string | false | null | undefined)[]) => xs.filter(Boolean).join(" ");

/** `.chip` toggle. */
export function Chip({ on, className, type = "button", ...props }: ButtonHTMLAttributes<HTMLButtonElement> & { on?: boolean }) {
  return <button type={type} aria-pressed={on} className={cx("chip", on && "on", className)} {...props} />;
}

/** `.tabs` strip. */
export function Tabs<T extends string>({
  items,
  value,
  onChange,
  label,
}: {
  items: readonly { value: T; label: string }[];
  value: T;
  onChange: (v: T) => void;
  label: string;
}) {
  return (
    <div className="tabs" role="tablist" aria-label={label}>
      {items.map((t) => (
        <button key={t.value} type="button" role="tab" aria-selected={value === t.value} className={value === t.value ? "on" : ""} onClick={() => onChange(t.value)}>
          {t.label}
        </button>
      ))}
    </div>
  );
}

/** `.ring`: the large ATS readiness ring. */
export function Ring({ score, label = "ATS readiness" }: { score: number; label?: string }) {
  return (
    <div className="ring" role="img" aria-label={`${label} ${score} out of 100`} style={{ background: `conic-gradient(${readinessColor(score)} ${score}%, var(--pv-muted) 0)` }}>
      <div>
        <div aria-hidden>
          <b className="num">{score}</b>
          <span className="xs muted">{label}</span>
        </div>
      </div>
    </div>
  );
}

export const fitColor = (n: number) => (n >= 80 ? "#34d399" : n >= 65 ? "#818cf8" : n >= 50 ? "#fbbf24" : "#94a3b8");

/** `.fitr`: small fit ring with the score and "fit". */
export function FitRing({ score, size, color, caption = "fit" }: { score: number; size?: number; color?: string; caption?: string }) {
  const outer = size ? { width: size, height: size } : {};
  const inner = size ? { width: size - 14, height: size - 14 } : undefined;
  return (
    <div className="fitr" role="img" aria-label={`${caption} ${score}`} style={{ ...outer, background: `conic-gradient(${color ?? fitColor(score)} ${score}%, var(--pv-muted) 0)` }}>
      <div style={inner}>
        <div aria-hidden>
          <b className="num" style={size && size > 70 ? { fontSize: 20 } : undefined}>
            {score}
          </b>
          {caption}
        </div>
      </div>
    </div>
  );
}

/** `.scrim` + `.modal`, closed by Esc, the scrim, or a close button. */
export function Modal({ open, onClose, wide, children, label }: { open: boolean; onClose: () => void; wide?: boolean; children: ReactNode; label?: string }) {
  const id = useId();
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="scrim" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={label} id={id} style={wide ? { width: "min(1120px,100%)" } : undefined}>
        {children}
      </div>
    </div>
  );
}

export const CloseX = ({ onClose }: { onClose: () => void }) => (
  <button type="button" className="btn ghost sm" onClick={onClose} aria-label="Close" title="Close">
    ✕
  </button>
);

export const tone = (n: number) => (n >= 75 ? "good" : n >= 50 ? "fair" : "poor");
export const toneC = (n: number) => ({ good: "#34d399", fair: "#fbbf24", poor: "#fb7185" })[tone(n)];
export const tplTone = (n: number) => (n >= 90 ? "b-good" : n >= 78 ? "b-fair" : "");

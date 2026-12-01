import { FitRingPv } from "@/components/pv";
import { formatYears } from "@/lib/experience";
import { STATUS_LABEL, candidateName, employerLabel, isRevealed, type EmployerLabel } from "@/lib/talent";
import type { MatchCandidate } from "@/lib/talentTypes";

const BADGE: Record<EmployerLabel, string> = { Strong: "b-good", Good: "b-indigo", Stretch: "b-fair", Low: "" };

export function CandidateRow({
  candidate: c,
  rank,
  blind,
  selected,
  selectDisabled,
  onToggleSelect,
  onOpen,
}: {
  candidate: MatchCandidate;
  rank: number;
  blind: boolean;
  selected: boolean;
  /** compare already holds 3 */
  selectDisabled: boolean;
  onToggleSelect: () => void;
  onOpen: () => void;
}) {
  const name = candidateName(c, blind);
  const label = employerLabel(c.verdict, c.overall);
  const hidden = !isRevealed(c.status, blind);
  return (
    <li className="card cand" style={selected ? { borderColor: "var(--pv-primary)" } : undefined}>
      <input
        type="checkbox"
        style={{ accentColor: "#6366f1", marginTop: 16 }}
        checked={selected}
        disabled={selectDisabled && !selected}
        onChange={onToggleSelect}
        aria-label={`Compare ${name}`}
      />
      <b className="muted" style={{ marginTop: 14 }} aria-label={`Rank ${rank}`}>
        #{rank}
      </b>
      <FitRingPv value={c.overall} />
      <button type="button" onClick={onOpen} aria-label={`Open ${name}, fit ${c.overall}%, ${label}`} style={{ minWidth: 0, textAlign: "left", background: "none", border: "none", padding: 0, cursor: "pointer" }}>
        <div className="row" style={{ gap: 6 }}>
          <b style={{ color: "#fff" }}>{name}</b>
          {hidden && <span className="xs muted" aria-label="Name hidden (blind mode)">🙈</span>}
          <span className={`badge ${BADGE[label]}`}>{label}</span>
          {c.status !== "new" && <span className="badge b-cyan">{STATUS_LABEL[c.status]}</span>}
          {c.flags.length > 0 && (
            <span className="badge b-fair" title={c.flags.join("\n")}>
              {c.flags.length} to verify
            </span>
          )}
          <span className="xs muted">{c.origin}</span>
        </div>
        <div className="small muted">{c.why}</div>
        <div className="xs" style={{ margin: "4px 0" }}>
          Total / relevant / asked: {formatYears(c.years.total)} / {formatYears(c.years.relevant)} / {c.years.required === null ? "–" : `${c.years.required}y`}
        </div>
        {c.matched.map((k) => (
          <span className="tag ok" key={`m-${k}`}>
            ✓ {k}
          </span>
        ))}
        {c.equivalent.map((k) => (
          <span className="tag par" key={`e-${k}`}>
            ≈ {k}
          </span>
        ))}
        {c.missing_must.map((k) => (
          <span className="tag bad" key={`x-${k}`}>
            ✕ {k}
          </span>
        ))}
      </button>
    </li>
  );
}

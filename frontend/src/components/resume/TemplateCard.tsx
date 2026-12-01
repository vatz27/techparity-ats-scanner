import type { ResumeData, ResumePatch } from "@/lib/resumeTypes";
import { ACCENTS, atsPicks, FONTS, getTemplate, TEMPLATES, type TemplateRecommendation } from "@/lib/templates";

import { Thumb } from "./ResumeView";
import { Chip, tplTone } from "./ui";

export interface TemplateChoice {
  templateId: string | null;
  accent: string | null;
  font: string | null;
}

type OnChange = (patch: Pick<ResumePatch, "template_id" | "accent" | "font">) => void;

/** `.swatches`: the first swatch is the template's own colour (stored as null). */
export function Swatches({ choice, onChange }: { choice: TemplateChoice; onChange: OnChange }) {
  const t = getTemplate(choice.templateId);
  return (
    <div className="swatches">
      {[t.accent, ...ACCENTS].map((c, i) => (
        <button
          key={`${c}-${i}`}
          type="button"
          style={{ background: c }}
          className={(i === 0 ? !choice.accent : choice.accent === c) ? "on" : ""}
          aria-label={`Accent ${c}`}
          title={i === 0 ? "Template colour" : c}
          onClick={() => onChange({ accent: i === 0 ? null : c })}
        />
      ))}
    </div>
  );
}

function FontSel({ id, choice, onChange }: { id: string; choice: TemplateChoice; onChange: OnChange }) {
  return (
    <select className="sel" id={id} value={choice.font || "Template default"} onChange={(e) => onChange({ font: e.target.value === "Template default" ? null : e.target.value })}>
      {FONTS.map((f) => (
        <option key={f}>{f}</option>
      ))}
    </select>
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
}: {
  data: ResumeData;
  choice: TemplateChoice;
  recs: TemplateRecommendation[];
  onChange: OnChange;
  onBrowse: () => void;
  onPdf: () => void;
}) {
  const t = getTemplate(choice.templateId);
  const picks = atsPicks(recs);
  return (
    <div className="card pad" style={{ marginBottom: 18 }}>
      <div className="row between">
        <div>
          <h2 className="ch">2. Template</h2>
          <p className="cd">Choose a design now or change it any time. Changing it never changes your text or your audit scores.</p>
        </div>
        <button type="button" className="btn" onClick={onBrowse}>
          🎨 Browse all 28 templates
        </button>
      </div>
      <div className="row" style={{ marginTop: 14, gap: 18, alignItems: "flex-start", flexWrap: "wrap" }}>
        <div style={{ width: 120, flex: "none" }}>
          <Thumb data={data} templateId={t.id} accent={choice.accent} font={choice.font} />
        </div>
        <div className="grow" style={{ minWidth: 240 }}>
          <div className="row" style={{ gap: 8 }}>
            <b style={{ color: "#fff", fontSize: 16 }}>{t.name}</b>
            <span className={`badge ${tplTone(t.ats)}`}>ATS {t.ats}</span>
            <span className="small muted">{t.tag}</span>
          </div>
          <p className="lbl" style={{ marginTop: 12 }}>
            🎯 ATS picks for you
          </p>
          <div className="row" style={{ gap: 6 }}>
            {picks.map((r) => (
              <Chip key={r.id} on={choice.templateId === r.id} onClick={() => onChange({ template_id: r.id, accent: null })}>
                {r.template.name} · ATS {r.template.ats}
              </Chip>
            ))}
          </div>
          <div className="row" style={{ gap: 24, marginTop: 12, alignItems: "flex-end" }}>
            <div>
              <p className="lbl">Accent colour</p>
              <Swatches choice={choice} onChange={onChange} />
            </div>
            <div className="fld" style={{ width: 200 }}>
              <label className="lbl" htmlFor="bfont">
                Font
              </label>
              <FontSel id="bfont" choice={choice} onChange={onChange} />
            </div>
            <button type="button" className="btn sec" onClick={onPdf}>
              ⬇ Download PDF
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

/** The report's "Template & PDF" section (templateSection). */
export function TemplateSection({
  data,
  choice,
  recs,
  readiness,
  level,
  versionLabel,
  onChange,
  onBrowse,
  onPdf,
}: {
  data: ResumeData;
  choice: TemplateChoice;
  recs: TemplateRecommendation[];
  readiness: number;
  level: string;
  versionLabel: string;
  onChange: OnChange;
  onBrowse: () => void;
  onPdf: () => void;
}) {
  const t = getTemplate(choice.templateId);
  const picks = atsPicks(recs);
  return (
    <section id="template" className="card pad" style={{ marginTop: 20 }}>
      <div className="row between">
        <div>
          <h2 className="ch">Template & PDF</h2>
          <p className="cd">
            Apply a design to resume {versionLabel}. Changing the template never changes your scores; ATS-safe designs keep the keyword view readable.
          </p>
        </div>
        <div className="row">
          <button type="button" className="btn out sm" onClick={onBrowse}>
            Open in resume builder to browse all 28
          </button>
          <button type="button" className="btn sm" onClick={onPdf}>
            ⬇ Download PDF
          </button>
        </div>
      </div>
      <div className="tplgrid" style={{ display: "grid", gridTemplateColumns: "270px minmax(0,1fr) 260px", gap: 18, marginTop: 14 }}>
        <div className="stack" style={{ gap: 12 }}>
          <div className="entry">
            <b className="small" style={{ color: "#fff" }}>
              🎯 ATS scan recommends
            </b>
            <p className="xs muted" style={{ margin: "4px 0 8px" }}>
              ATS readiness {readiness}/100{level ? ` · ${level}` : ""} · {data.domain}.{" "}
              {readiness < 70 ? "Pick an ATS-safe single-column design until you fix the flagged checks." : "You can choose freely."}
            </p>
            <div className="tlist">
              {picks.map((r) => (
                <button key={r.id} type="button" className={choice.templateId === r.id ? "on" : ""} onClick={() => onChange({ template_id: r.id, accent: null })}>
                  <span>{r.template.name}</span>
                  <span className={`badge ${tplTone(r.template.ats)}`}>ATS {r.template.ats}</span>
                </button>
              ))}
            </div>
          </div>
          <div className="entry">
            <b className="small" style={{ color: "#fff" }}>
              Accent colour
            </b>
            <div style={{ marginTop: 8 }}>
              <Swatches choice={choice} onChange={onChange} />
            </div>
            <label className="lbl" htmlFor="tf" style={{ marginTop: 12 }}>
              Font
            </label>
            <FontSel id="tf" choice={choice} onChange={onChange} />
          </div>
        </div>
        <div style={{ minWidth: 0, maxWidth: 560, width: "100%", margin: "0 auto" }}>
          <div className="row between small" style={{ marginBottom: 6 }}>
            <span className="muted">
              Template: <b style={{ color: "#fff" }}>{t.name}</b> · ATS {t.ats}
            </span>
            <span className="muted">{versionLabel}</span>
          </div>
          <Thumb data={data} templateId={t.id} accent={choice.accent} font={choice.font} label={`Resume preview in ${t.name}`} />
        </div>
        <div className="entry">
          <b className="small" style={{ color: "#fff" }}>
            Change template
          </b>
          <div className="tlist" style={{ marginTop: 6, maxHeight: 520 }}>
            {TEMPLATES.map((x) => (
              <button key={x.id} type="button" className={x.id === choice.templateId ? "on" : ""} onClick={() => onChange({ template_id: x.id, accent: null })}>
                <span>{x.name}</span>
                <span className={`badge ${tplTone(x.ats)}`}>ATS {x.ats}</span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

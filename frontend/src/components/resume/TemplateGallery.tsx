import { useMemo, useState } from "react";

import { DOMAINS, LEVELS } from "@/lib/resumeData";
import type { ResumeData } from "@/lib/resumeTypes";
import { filterTemplates, fitsDomain, fitsLevel, TEMPLATES, type Template, type TemplateFilter, type TemplateRecommendation } from "@/lib/templates";

import { Thumb } from "./ResumeView";
import { Chip, CloseX, Modal, tplTone } from "./ui";

/** galleryModal: all 28 designs previewed with the person's resume, filtered by level, domain and ATS. */
export function TemplateGallery({
  open,
  onClose,
  data,
  current,
  recs,
  readiness,
  onPick,
}: {
  open: boolean;
  onClose: () => void;
  data: ResumeData;
  current: string | null;
  recs: TemplateRecommendation[];
  readiness: number;
  onPick: (id: string) => void;
}) {
  const [f, setF] = useState<TemplateFilter>({ level: "All", domain: "All", atsOnly: false });
  const list = useMemo(() => filterTemplates(recs, f), [recs, f]);
  const cnt = (fn: (t: Template) => boolean) => TEMPLATES.filter(fn).length;
  return (
    <Modal open={open} onClose={onClose} wide label="Choose a template">
      <div className="row between">
        <div>
          <h3>Choose a template</h3>
          <p className="cd" style={{ margin: 0 }}>
            28 designs, previewed with your resume. ATS picks come from your resume's ATS readiness ({readiness}/100).
          </p>
        </div>
        <CloseX onClose={onClose} />
      </div>
      <div className="stack" style={{ gap: 8, margin: "14px 0" }}>
        <div className="row" style={{ gap: 6 }}>
          <span className="lbl" style={{ margin: 0, width: 105 }}>
            Career level
          </span>
          {["All", ...LEVELS].map((l) => (
            <Chip key={l} on={f.level === l} onClick={() => setF({ ...f, level: l })}>
              {l}
              <span className="n">{l === "All" ? 28 : cnt((t) => fitsLevel(t, l))}</span>
            </Chip>
          ))}
        </div>
        <div className="row" style={{ gap: 6 }}>
          <span className="lbl" style={{ margin: 0, width: 105 }}>
            Domain / dept.
          </span>
          {["All", ...DOMAINS].map((d) => (
            <Chip key={d} on={f.domain === d} onClick={() => setF({ ...f, domain: d })}>
              {d}
              <span className="n">{d === "All" ? 28 : cnt((t) => fitsDomain(t, d))}</span>
            </Chip>
          ))}
        </div>
        <label className="sw">
          <input type="checkbox" checked={f.atsOnly} onChange={(e) => setF({ ...f, atsOnly: e.target.checked })} />
          ATS recommended only
        </label>
      </div>
      <div className="small muted" style={{ marginBottom: 8 }}>
        {list.length} templates
      </div>
      {list.length ? (
        <div className="tgrid">
          {list.map((r) => (
            <TemplateTile key={r.id} rec={r} data={data} applied={current === r.id} onApply={() => onPick(r.id)} />
          ))}
        </div>
      ) : (
        <p className="muted">No templates match these filters.</p>
      )}
    </Modal>
  );
}

/** `.card.tcard`: preview, ATS pick / Applied badges, ATS score and Apply. */
export function TemplateTile({
  rec,
  data,
  applied,
  onApply,
  showReasons = false,
}: {
  rec: TemplateRecommendation;
  data: ResumeData;
  applied: boolean;
  onApply: () => void;
  showReasons?: boolean;
}) {
  const t = rec.template;
  return (
    <div
      className="card tcard"
      role="button"
      tabIndex={0}
      aria-label={`Apply ${t.name}`}
      onClick={onApply}
      onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onApply())}
    >
      <div className="corner">
        {rec.atsPick && <span className="badge b-good">🎯 ATS pick</span>}
        {applied && <span className="badge">✓ Applied</span>}
      </div>
      <Thumb data={data} templateId={t.id} />
      <h4>
        {t.name}
        <span className={`badge ${tplTone(t.ats)}`}>ATS {t.ats}</span>
      </h4>
      <div className="xs muted">{showReasons ? rec.reasons.join(" · ") : t.tag}</div>
      <button type="button" className={`btn sm ${applied ? "sec" : showReasons ? "sec" : ""}`} tabIndex={-1}>
        {applied ? "Applied" : "Apply"}
      </button>
    </div>
  );
}

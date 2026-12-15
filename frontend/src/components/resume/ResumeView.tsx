import "@/styles/resume.css";

import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";

import { inlineHtml, isBlank, lines, printablePhone, range, richLines, stripTags } from "@/lib/resumeData";
import type { ResumeData } from "@/lib/resumeTypes";
import { getTemplate } from "@/lib/templates";
import { cn } from "@/lib/utils";

/** The template fonts (Poppins, Space Grotesk, Lora, Playfair Display). Shared with the print window. */
export const TEMPLATE_FONTS_URL =
  "https://fonts.googleapis.com/css2?family=Poppins:wght@400;600;700;800&family=Space+Grotesk:wght@400;600;700&family=Lora:wght@400;600;700&family=Playfair+Display:wght@400;700&display=swap";

/**
 * Loads the template fonts once with a <link>, not a CSS @import: if Google Fonts can't be reached (offline, a blocked
 * network), the page still renders in fallback fonts instead of the resume stylesheet failing to load.
 */
function loadTemplateFonts() {
  if (typeof document === "undefined" || document.querySelector("link[data-template-fonts]")) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = TEMPLATE_FONTS_URL;
  link.dataset.templateFonts = "";
  document.head.appendChild(link);
}
loadTemplateFonts();

/** Renders one of the 28 templates as an A4 page (794 x 1123 px). Ported from Profiletemplate's ResumeView. */

const ICON: Record<string, ReactNode> = {
  mail: (
    <>
      <path d="M3 5h18v14H3z" fill="none" stroke="currentColor" strokeWidth="2" />
      <path d="m3 6 9 7 9-7" fill="none" stroke="currentColor" strokeWidth="2" />
    </>
  ),
  phone: (
    <path
      d="M5 3h4l2 5-2.5 1.5a11 11 0 0 0 6 6L16 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 5a2 2 0 0 1 2-2"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
    />
  ),
  pin: (
    <>
      <path d="M12 21s7-6.2 7-12a7 7 0 0 0-14 0c0 5.8 7 12 7 12z" fill="none" stroke="currentColor" strokeWidth="2" />
      <circle cx="12" cy="9" r="2.5" fill="currentColor" />
    </>
  ),
  link: (
    <path
      d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
    />
  ),
};
const Ic = ({ n }: { n: string }) => (
  <svg viewBox="0 0 24 24" aria-hidden>
    {ICON[n]}
  </svg>
);

/** Text from the builder's rich editor: bold, italic and underline only (inlineHtml escapes the rest). */
function Rich({ html, as: Tag = "div", className }: { html: string; as?: "div" | "li"; className?: string }) {
  return <Tag className={className} dangerouslySetInnerHTML={{ __html: inlineHtml(html) }} />;
}

function Sec({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="r-sec">
      <h3 className="r-h">{title}</h3>
      {children}
    </section>
  );
}

const RATING_LABELS = ["", "Beginner", "Elementary", "Intermediate", "Advanced", "Expert"];

export interface ResumeProps {
  data: ResumeData;
  templateId?: string | null;
  accent?: string | null;
  font?: string | null;
}

export function ResumeView({ data: d, templateId, accent, font }: ResumeProps) {
  const t = getTemplate(templateId);
  const P = d.personal;
  const a = accent || t.accent;
  const f = font && font !== "Template default" ? font : t.font;
  const initials = (P.name || "?")
    .split(/\s+/)
    .map((w) => w[0] ?? "")
    .slice(0, 2)
    .join("")
    .toUpperCase();
  const skills = lines(d.skills);
  const exp = d.experience.filter((e) => e.role || e.company);
  const ratings = d.showSkillRatings ? (d.skillRatings ?? {}) : {};

  const contact = (
    <div className="r-contact">
      {P.email && (
        <span>
          <Ic n="mail" />
          {P.email}
        </span>
      )}
      {printablePhone(P.phone) && (
        <span>
          <Ic n="phone" />
          {printablePhone(P.phone)}
        </span>
      )}
      {P.location && (
        <span>
          <Ic n="pin" />
          {P.location}
        </span>
      )}
      {[P.website, P.linkedin, P.github].filter(Boolean).map((x) => (
        <span key={x}>
          <Ic n="link" />
          {x}
        </span>
      ))}
    </div>
  );
  const nameBlock = (
    <div>
      <h1 className="r-name">{P.name || "Your Name"}</h1>
      {P.headline && <div className="r-title">{P.headline}</div>}
    </div>
  );
  const dots = (n: number) => (
    <span className="r-dots" aria-label={`${n} of 5`}>
      {[1, 2, 3, 4, 5].map((i) => (
        <i key={i} className={i <= n ? "on" : ""} />
      ))}
    </span>
  );
  const rating = (s: string) => ratings[s] ?? 0;
  const skillsEl = skills.length ? (
    t.skills === "pills" ? (
      <div>
        {skills.map((s) => (
          <span className="r-pill" key={s}>
            {s}
            {rating(s) ? <> {dots(rating(s))}</> : null}
          </span>
        ))}
      </div>
    ) : t.skills === "list" ? (
      <ul className="r-list">
        {skills.map((s) => (
          <li key={s} className={rating(s) ? "r-rated" : ""}>
            <span>{s}</span>
            {rating(s) ? dots(rating(s)) : null}
          </li>
        ))}
      </ul>
    ) : (
      <p className="r-inline">{skills.map((s) => (rating(s) ? `${s} (${RATING_LABELS[rating(s)] ?? ""})` : s)).join(" · ")}</p>
    )
  ) : null;

  const S = {
    summary: !isBlank(d.summary) ? (
      <Sec title="Summary">
        <Rich className="r-p" html={d.summary} />
      </Sec>
    ) : null,
    exp: exp.length ? (
      <Sec title="Experience">
        {exp.map((e, i) => {
          const bullets = richLines(e.bullets);
          return (
            <div className="r-item" key={i}>
              <div className="r-row">
                <div>
                  <div className="r-role">{e.role}</div>
                  <div className="r-co">
                    {e.company}
                    {e.location ? ` · ${e.location}` : ""}
                  </div>
                </div>
                <div className="r-date">{range(e)}</div>
              </div>
              {bullets.length > 0 && (
                <ul className="r-ul">
                  {bullets.map((b, j) => (
                    <Rich as="li" key={j} html={b} />
                  ))}
                </ul>
              )}
            </div>
          );
        })}
      </Sec>
    ) : null,
    edu: d.education.some((e) => e.degree || e.school) ? (
      <Sec title="Education">
        {d.education
          .filter((e) => e.degree || e.school)
          .map((e, i) => (
            <div className="r-item" key={i}>
              <div className="r-row">
                <div className="r-role">{e.degree}</div>
                <div className="r-date">{[e.start, e.end].filter(Boolean).join(" – ")}</div>
              </div>
              <div className="r-co">
                {e.school}
                {e.score ? ` · ${e.score}` : ""}
              </div>
            </div>
          ))}
      </Sec>
    ) : null,
    skills: skillsEl ? <Sec title="Skills">{skillsEl}</Sec> : null,
    proj: d.projects.some((x) => x.name) ? (
      <Sec title="Projects">
        {d.projects
          .filter((x) => x.name)
          .map((x, i) => {
            const resp = richLines(x.responsibilities);
            const tech = lines(x.skills);
            return (
              <div className="r-item" key={i}>
                <div className="r-row">
                  <div>
                    <div className="r-role">
                      {x.name}
                      {x.link && (
                        <span className="r-date" style={{ fontWeight: 400 }}>
                          {" "}
                          · {x.link}
                        </span>
                      )}
                    </div>
                    {(x.org || x.role) && <div className="r-co">{[x.org, x.role].filter(Boolean).join(" · ")}</div>}
                  </div>
                  {(x.start || x.end || x.current) && <div className="r-date">{range(x)}</div>}
                </div>
                {!isBlank(x.desc) && <div className="r-p">{stripTags(x.desc)}</div>}
                {resp.length > 0 && (
                  <ul className="r-ul">
                    {resp.map((b, j) => (
                      <Rich as="li" key={j} html={b} />
                    ))}
                  </ul>
                )}
                {tech.length > 0 && (
                  <div className="r-tech">
                    <b>Skills used:</b> {tech.join(" · ")}
                  </div>
                )}
              </div>
            );
          })}
      </Sec>
    ) : null,
    certs: d.certifications.some((x) => x.name) ? (
      <Sec title="Certifications">
        {d.certifications
          .filter((x) => x.name)
          .map((x, i) => (
            <div className="r-item" key={i} style={{ marginBottom: 7 }}>
              <div className="r-role" style={{ fontSize: 12.2 }}>
                {x.name}
              </div>
              <div className="r-date">{[x.issuer, x.year].filter(Boolean).join(" · ")}</div>
            </div>
          ))}
      </Sec>
    ) : null,
    lang: lines(d.languages).length ? (
      <Sec title="Languages">
        <ul className="r-list">
          {lines(d.languages).map((x) => (
            <li key={x}>{x}</li>
          ))}
        </ul>
      </Sec>
    ) : null,
    ach: richLines(d.achievements).length ? (
      <Sec title="Achievements">
        <ul className="r-ul">
          {richLines(d.achievements).map((x, i) => (
            <Rich as="li" key={i} html={x} />
          ))}
        </ul>
      </Sec>
    ) : null,
  };

  const kpis = () => {
    const out: { v: string; l: string }[] = [];
    for (const b of d.experience.flatMap((e) => lines(e.bullets))) {
      const m = b.match(/(₹|\$|€|£)?\d[\d,.]*\s?(%|x|\+|k|K|M|B|ms)?\+?/);
      if (m && out.length < 3) out.push({ v: m[0].trim(), l: b.replace(m[0], "").replace(/\s+/g, " ").trim().slice(0, 52) });
    }
    return out.length ? (
      <div className="r-kpis">
        {out.map((k, i) => (
          <div className="r-kpi" key={i}>
            <b>{k.v}</b>
            <span>{k.l}…</span>
          </div>
        ))}
      </div>
    ) : null;
  };

  let body: ReactNode;
  if (t.layout === "side") {
    body = (
      <>
        <aside>
          {t.avatar && <div className="r-avatar">{initials}</div>}
          {nameBlock}
          {contact}
          <div style={{ height: 22 }} />
          {S.skills}
          {S.certs}
          {S.lang}
        </aside>
        <main>
          {S.summary}
          {S.exp}
          {S.proj}
          {S.edu}
          {S.ach}
        </main>
      </>
    );
  } else if (t.layout === "sideR") {
    body = (
      <>
        <main>
          <header>{nameBlock}</header>
          {S.summary}
          {S.exp}
          {S.proj}
          {S.ach}
        </main>
        <aside>
          {contact}
          <div style={{ height: 20 }} />
          {S.skills}
          {S.edu}
          {S.certs}
          {S.lang}
        </aside>
      </>
    );
  } else if (t.layout === "band") {
    body = (
      <>
        <header className={t.hd}>
          {t.avatar && <div className="r-avatar">{initials}</div>}
          <div>
            {nameBlock}
            {contact}
          </div>
        </header>
        <div className="cols">
          <main>
            {t.kpis && kpis()}
            {S.summary}
            {S.exp}
            {S.proj}
          </main>
          <aside>
            {S.skills}
            {S.edu}
            {S.certs}
            {S.lang}
            {S.ach}
          </aside>
        </div>
      </>
    );
  } else {
    body = (
      <>
        <header className={`r-head ${t.hd}`}>
          {nameBlock}
          {contact}
        </header>
        {t.kpis && kpis()}
        {S.summary}
        {S.exp}
        {S.skills}
        {S.proj}
        {S.edu}
        {S.certs}
        {S.lang}
        {S.ach}
      </>
    );
  }
  const cls = cn("page", `t-${t.id}`, `L-${t.layout}`, t.hs, t.sb, t.bx);
  return (
    <div className={cls} style={{ "--a": a, fontFamily: `'${f}', Inter, Arial, sans-serif` } as CSSProperties}>
      {body}
    </div>
  );
}

/** An A4 resume page scaled to the width of its container (the preview's `.thumb > .pg`). Decorative unless labelled. */
export function Thumb({ className, label, ...props }: ResumeProps & { className?: string; label?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState(0.25);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const fit = () => setScale((el.clientWidth || 200) / 794);
    fit();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(fit);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return (
    <div
      ref={ref}
      className={cn("thumb", className)}
      style={{ height: 1123 * scale }}
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    >
      <div className="pg" style={{ transform: `scale(${scale})` }}>
        <ResumeView {...props} />
      </div>
    </div>
  );
}

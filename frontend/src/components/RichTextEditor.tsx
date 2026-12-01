import { useEffect, useRef, type ReactNode } from "react";


const ALLOWED = new Set(["P", "DIV", "BR", "B", "STRONG", "I", "EM", "U", "UL", "OL", "LI", "H3", "H4", "SPAN"]);

/** Keeps simple formatting only: no scripts, styles, attributes or links. Browser-only (uses DOMParser). */
export function sanitizeRichHtml(html: string): string {
  if (typeof DOMParser === "undefined") return html.replace(/<[^>]+>/g, "");
  const doc = new DOMParser().parseFromString(`<div>${html}</div>`, "text/html");
  const root = doc.body.firstElementChild;
  if (!root) return "";
  const clean = (node: Element) => {
    for (const child of [...node.children]) {
      if (["SCRIPT", "STYLE", "IFRAME", "OBJECT", "EMBED"].includes(child.tagName)) {
        child.remove();
        continue;
      }
      clean(child);
      if (!ALLOWED.has(child.tagName)) {
        child.replaceWith(...child.childNodes);
        continue;
      }
      for (const attr of [...child.attributes]) child.removeAttribute(attr.name);
    }
  };
  clean(root);
  return root.innerHTML;
}

const TOOLS: { cmd: string; label: string; icon: ReactNode }[] = [
  { cmd: "bold", label: "Bold", icon: <b>B</b> },
  { cmd: "italic", label: "Italic", icon: <i>I</i> },
  { cmd: "underline", label: "Underline", icon: <u>U</u> },
  { cmd: "insertUnorderedList", label: "Bullet list", icon: "• List" },
  { cmd: "insertOrderedList", label: "Numbered list", icon: "1. List" },
];

/**
 * Port of the preview's JD editor: B / I / U / lists toolbar (execCommand) over a contentEditable `.rte`.
 * The DOM is only rewritten when `value` changes from outside (sample, AI enhance, upload), never while typing.
 */
export function RichTextEditor({
  value,
  onChange,
  placeholder,
  id,
  labelledBy,
  toolbarEnd,
}: {
  value: string;
  onChange: (html: string) => void;
  placeholder?: string;
  id?: string;
  labelledBy?: string;
  /** controls at the right of the toolbar (e.g. "Enhance with AI") */
  toolbarEnd?: ReactNode;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const last = useRef<string | null>(null);

  useEffect(() => {
    if (ref.current && value !== last.current) {
      ref.current.innerHTML = sanitizeRichHtml(value);
      last.current = value;
    }
  }, [value]);

  const emit = () => {
    const el = ref.current;
    if (!el) return;
    // An editor holding only "<br>" is empty, so the placeholder shows again.
    const html = el.textContent?.trim() || el.querySelector("li") ? el.innerHTML : "";
    if (!html && el.innerHTML) el.innerHTML = "";
    last.current = html;
    onChange(html);
  };

  return (
    <>
      <div className="row" role="toolbar" aria-label="Formatting" style={{ gap: 4, margin: "12px 0 6px" }}>
        {TOOLS.map((t) => (
          <button
            key={t.cmd}
            type="button"
            className="btn ghost sm"
            title={t.label}
            aria-label={t.label}
            onMouseDown={(e) => {
              e.preventDefault();
              document.execCommand(t.cmd);
              emit();
            }}
          >
            {t.icon}
          </button>
        ))}
        <span className="grow" />
        {toolbarEnd}
      </div>
      <div
        ref={ref}
        id={id}
        className="rte"
        role="textbox"
        aria-multiline="true"
        aria-labelledby={labelledBy}
        contentEditable
        suppressContentEditableWarning
        data-ph={placeholder}
        onInput={emit}
        onBlur={emit}
      />
    </>
  );
}

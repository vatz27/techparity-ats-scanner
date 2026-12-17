import { Bold, Italic, List, ListOrdered, Underline } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Tooltip } from "@/components/ui/icon-action";
import { cn } from "@/lib/utils";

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
  { cmd: "bold", label: "Bold", icon: <Bold aria-hidden /> },
  { cmd: "italic", label: "Italic", icon: <Italic aria-hidden /> },
  { cmd: "underline", label: "Underline", icon: <Underline aria-hidden /> },
  { cmd: "insertUnorderedList", label: "Bullet list", icon: <List aria-hidden /> },
  { cmd: "insertOrderedList", label: "Numbered list", icon: <ListOrdered aria-hidden /> },
];

/** The editing box; nested rules give the saved HTML its headings, paragraphs and lists. */
const EDITOR =
  "overflow-auto rounded-lg border border-line-strong bg-surface px-3.5 py-3 text-sm leading-relaxed text-fg transition-colors " +
  "hover:border-faint focus-visible:border-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/25 " +
  "empty:before:pointer-events-none empty:before:text-faint empty:before:content-[attr(data-ph)] " +
  "[&_b]:font-semibold [&_strong]:font-semibold [&_h3]:mb-1.5 [&_h3]:font-semibold [&_h4]:mb-1.5 [&_h4]:font-semibold [&_p]:mb-1.5 " +
  "[&_ol]:mb-2 [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:mb-2 [&_ul]:list-disc [&_ul]:pl-5";

/**
 * A B / I / U / lists toolbar (execCommand) over a contentEditable box: the JD editor and the resume builder's text.
 * The DOM is only rewritten when `value` changes from outside (sample, AI enhance, upload), never while typing.
 */
export function RichTextEditor({
  value,
  onChange,
  placeholder,
  id,
  labelledBy,
  label,
  toolbarEnd,
  list = false,
  size = "lg",
}: {
  value: string;
  onChange: (html: string) => void;
  placeholder?: string;
  id?: string;
  labelledBy?: string;
  /** accessible name when no visible label points at the box */
  label?: string;
  /** controls at the right of the toolbar (e.g. "Enhance with AI") */
  toolbarEnd?: ReactNode;
  /** a bulleted list (one item per line): no list buttons, and an empty box starts a bullet */
  list?: boolean;
  size?: "sm" | "lg";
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
      <div className={cn("mb-1.5 flex flex-wrap items-center gap-1", size === "lg" && "mt-3")} role="toolbar" aria-label="Formatting">
        {(list ? TOOLS.slice(0, 3) : TOOLS).map((t) => (
          <Tooltip key={t.cmd} label={t.label}>
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label={t.label}
              // Keep the selection in the editor: the mouse press must not move focus to the button.
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => {
                document.execCommand(t.cmd);
                emit();
              }}
            >
              {t.icon}
            </Button>
          </Tooltip>
        ))}
        <span className="flex-1" />
        {toolbarEnd}
      </div>
      <div
        ref={ref}
        id={id}
        className={cn(EDITOR, size === "lg" ? "min-h-[260px] max-h-[480px]" : "min-h-[96px] max-h-[360px]")}
        role="textbox"
        aria-multiline="true"
        aria-labelledby={labelledBy}
        aria-label={label}
        contentEditable
        suppressContentEditableWarning
        data-ph={placeholder}
        onFocus={() => {
          // A list box always types into a bullet, also when it starts empty.
          if (list && ref.current && !ref.current.querySelector("li")) document.execCommand("insertUnorderedList");
        }}
        onInput={emit}
        onBlur={emit}
      />
    </>
  );
}

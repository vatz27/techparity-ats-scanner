import { ChevronDown, Plus, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { RichTextEditor } from "@/components/RichTextEditor";
import { focusRing } from "@/components/ui/button";
import { Checkbox, Input } from "@/components/ui/primitives";
import { inlineHtml, richLines, splitList } from "@/lib/resumeData";
import { cn } from "@/lib/utils";

/* ---------- a bulleted rich-text list (achievements, responsibilities) ---------- */

const listHtml = (items: string[]) => (items.length ? `<ul>${items.map((x) => `<li>${inlineHtml(x)}</li>`).join("")}</ul>` : "");

/** The editor's HTML as list items (bold, italic and underline kept). Lines typed outside a bullet count too. */
export function listItems(html: string): string[] {
  const items = [...html.matchAll(/<li\b[^>]*>([\s\S]*?)<\/li>/gi)].map((m) => m[1]!);
  const parts = items.length ? items : html.split(/<\/(?:p|div)>|<br\s*\/?>/i);
  return richLines(parts.map(inlineHtml));
}

/** One bullet per line, in a rich-text box with B / I / U. */
export function RichList({ value, onChange, label, placeholder }: { value: string[]; onChange: (v: string[]) => void; label: string; placeholder?: string }) {
  const [html, setHtml] = useState(() => listHtml(value));
  // Only an outside change (AI, import) rewrites the box; typing keeps the editor's own HTML, so the caret stays.
  const [seen, setSeen] = useState(value);
  if (seen !== value) {
    setSeen(value);
    if (listItems(html).join("\n") !== value.join("\n")) setHtml(listHtml(value));
  }
  return (
    <RichTextEditor
      list
      size="sm"
      label={label}
      placeholder={placeholder ?? "One achievement per line"}
      value={html}
      onChange={(h) => {
        setHtml(h);
        onChange(listItems(h));
      }}
    />
  );
}

/* ---------- tags (skills) ---------- */

/** Skills as removable tags: type and press Enter or a comma; pasting "a, b, c" adds each. */
export function TagInput({
  id,
  value,
  onChange,
  label,
  placeholder,
  max,
}: {
  id?: string;
  value: string[];
  onChange: (v: string[]) => void;
  label: string;
  placeholder?: string;
  /** The most tags the list takes; at the limit the input closes until one is removed. */
  max?: number;
}) {
  const [text, setText] = useState("");
  const full = max !== undefined && value.length >= max;
  const add = (raw: string) => {
    const extra = splitList(raw).filter((x) => !value.some((v) => v.toLowerCase() === x.toLowerCase()));
    if (extra.length) onChange([...value, ...(max === undefined ? extra : extra.slice(0, Math.max(0, max - value.length)))]);
    setText("");
  };
  return (
    <div
      className={cn(
        "flex min-h-10 flex-wrap items-center gap-1.5 rounded-lg border border-line-strong bg-surface px-2 py-1.5 transition-colors",
        "focus-within:border-primary focus-within:ring-2 focus-within:ring-primary/25",
      )}
    >
      {value.map((tag) => (
        <span key={tag} className="inline-flex items-center gap-1 rounded-full bg-primary-soft py-0.5 pl-2.5 pr-1 text-xs font-medium text-primary-soft-fg">
          {tag}
          <button
            type="button"
            aria-label={`Remove ${tag}`}
            className={cn("rounded-full p-0.5 hover:bg-primary/15", focusRing)}
            onClick={() => onChange(value.filter((v) => v !== tag))}
          >
            <X className="size-3" aria-hidden />
          </button>
        </span>
      ))}
      <input
        id={id}
        aria-label={label}
        className="min-w-[8rem] flex-1 bg-transparent px-1 py-0.5 text-sm text-fg outline-none placeholder:text-faint"
        value={text}
        readOnly={full}
        placeholder={full ? "Remove one to add another" : value.length ? "Add another…" : placeholder}
        onChange={(e) => {
          if (/[,;\n]/.test(e.target.value)) add(e.target.value);
          else setText(e.target.value);
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            add(text);
          } else if (e.key === "Backspace" && !text && value.length) onChange(value.slice(0, -1));
        }}
        onBlur={() => text.trim() && add(text)}
      />
    </div>
  );
}

/** Suggested tags to add with one click; nothing renders when there are none. */
export function TagSuggestions({
  items,
  onAdd,
  title,
  reasons,
  disabled,
}: {
  items: string[];
  onAdd: (tag: string) => void;
  title: string;
  /** Why each item is suggested, shown beside it. */
  reasons?: Record<string, string>;
  disabled?: boolean;
}) {
  if (!items.length) return null;
  return (
    <div className="mt-3">
      <p className="mb-1.5 text-xs font-medium text-muted">{title}</p>
      <div className="flex flex-wrap gap-1.5">
        {items.map((s) => (
          <button
            key={s}
            type="button"
            disabled={disabled}
            onClick={() => onAdd(s)}
            className={cn(
              "inline-flex items-center gap-1 rounded-full border border-dashed border-line-strong px-2.5 py-0.5 text-xs text-body hover:border-primary hover:text-fg disabled:pointer-events-none disabled:opacity-60",
              focusRing,
            )}
          >
            <Plus className="size-3" aria-hidden />
            {s}
            {reasons?.[s] && <span className="text-muted">· {reasons[s]}</span>}
          </button>
        ))}
      </div>
    </div>
  );
}

/* ---------- a dropdown that takes several choices ---------- */

/** Adds or removes one choice, keeping the choices in the order of `options`. */
export function togglePick(options: readonly string[], value: string[], option: string): string[] {
  return options.filter((o) => value.includes(o) !== (o === option));
}

/** A dropdown of checkboxes. */
export function MultiSelect({
  id,
  label,
  options,
  value,
  onChange,
  placeholder,
}: {
  id: string;
  label: string;
  options: readonly string[];
  value: string[];
  onChange: (v: string[]) => void;
  /** Shown when nothing is picked: what an empty choice means. */
  placeholder: string;
}) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const outside = (e: PointerEvent) => {
      if (!box.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [open]);
  return (
    <div
      ref={box}
      className="relative"
      onKeyDown={(e) => {
        if (e.key !== "Escape" || !open) return;
        setOpen(false);
        trigger.current?.focus();
      }}
      onBlur={(e) => {
        if (e.relatedTarget && !box.current?.contains(e.relatedTarget)) setOpen(false);
      }}
    >
      <button
        ref={trigger}
        id={id}
        type="button"
        aria-label={`${label}: ${value.join(", ") || placeholder}`}
        aria-expanded={open}
        aria-controls={`${id}-list`}
        className={cn("flex h-10 w-full items-center justify-between gap-2 rounded-lg border border-line-strong bg-surface px-3 text-left text-sm", focusRing)}
        onClick={() => setOpen(!open)}
      >
        <span className={cn("min-w-0 truncate", value.length ? "text-fg" : "text-muted")}>{value.join(", ") || placeholder}</span>
        <ChevronDown className={cn("size-4 shrink-0 text-muted transition-transform", open && "rotate-180")} aria-hidden />
      </button>
      {open && (
        <div
          id={`${id}-list`}
          role="group"
          aria-label={label}
          className="absolute inset-x-0 top-full z-20 mt-1 flex min-w-[200px] flex-col gap-0.5 rounded-lg border border-line bg-surface p-1.5 shadow-lg"
        >
          {options.map((o) => (
            <Checkbox
              key={o}
              className="rounded-md px-2 py-1.5 hover:bg-subtle"
              label={o}
              checked={value.includes(o)}
              onChange={() => onChange(togglePick(options, value, o))}
            />
          ))}
        </div>
      )}
    </div>
  );
}

/* ---------- dates ---------- */

/** "2020" (a year only, from an import) shows as January of that year in the month picker. */
const asMonth = (v: string) => (/^\d{4}$/.test(v.trim()) ? `${v.trim()}-01` : /^\d{4}-\d{2}$/.test(v.trim()) ? v.trim() : "");

/** A month and year picked from the browser's calendar; "YYYY-MM" is stored. */
export function MonthInput({ id, value, onChange, disabled, label }: { id: string; value: string; onChange: (v: string) => void; disabled?: boolean; label?: string }) {
  return (
    <Input
      id={id}
      type="month"
      aria-label={label}
      value={disabled ? "" : asMonth(value)}
      disabled={disabled}
      max="2100-12"
      onChange={(e) => onChange(e.target.value)}
    />
  );
}

/** "I currently work here": checking it clears and disables the end date. */
export function CurrentBox({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return <Checkbox className="mt-1.5" checked={checked} onChange={(e) => onChange(e.target.checked)} label={label} />;
}

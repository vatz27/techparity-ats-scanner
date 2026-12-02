import { Bot, MessageCircleQuestion, Send, X } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/api";
import type { HelpAnswer } from "@/lib/types";
import { cn } from "@/lib/utils";

type Message =
  | { from: "user"; text: string }
  | { from: "bot"; answer?: HelpAnswer; text?: string; related: HelpAnswer[] };

const STARTERS = ["How is my score calculated?", "Why is my ATS score low?", "How do I improve my match?", "What happens when my trial ends?"];

/** Pages with a sticky right rail from xl up (the audit report's score and "On this page" links). */
export function hasRightRail(pathname: string): boolean {
  return /^\/audits\/\d+\/?$/.test(pathname);
}

/** Where the content area starts from xl up: after the open sidebar, the collapsed one, or at the page edge. */
export type ContentStart = "sidebar" | "collapsed" | "edge";

// From xl up on a right-rail page the button moves to the content area's bottom-left, 0.5rem in from the sidebar: in
// the 2rem page gutter and a card's padding, so it covers neither the rail nor the text.
const LEFT_DOCK: Record<ContentStart, string> = {
  sidebar: "xl:left-[16.5rem]",
  collapsed: "xl:left-[4.5rem]",
  edge: "xl:left-2",
};

/** The help chatbot: a floating button that opens a small chat answering questions about the app. On a page with a
 * right rail (`avoidRail`) it docks bottom-left of the content from xl up, and is smaller, so the rail stays clear. */
export function HelpChat({ avoidRail = false, contentStart = "edge" }: { avoidRail?: boolean; contentStart?: ContentStart } = {}) {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const end = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLInputElement>(null);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [messages, busy]);

  useEffect(() => {
    if (open) field.current?.focus();
  }, [open]);

  const ask = async (question: string) => {
    const text = question.trim();
    if (!text || busy) return;
    setInput("");
    setMessages((m) => [...m, { from: "user", text }]);
    setBusy(true);
    try {
      const reply = await api.askHelp(text);
      setMessages((m) => [
        ...m,
        reply.answer
          ? { from: "bot", answer: reply.answer, related: reply.related }
          : { from: "bot", text: "I'm not sure I understood. Is it one of these?", related: reply.related },
      ]);
    } catch (error) {
      setMessages((m) => [...m, { from: "bot", text: errorMessage(error), related: [] }]);
    } finally {
      setBusy(false);
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    ask(input);
  };

  return (
    // On a phone the button is a slim tab on the screen's right edge, inside the page gutter and card padding, so it
    // never sits on a value at the end of a row ("Must-haves met 9 / 12"). From sm up it is the usual round button.
    <div
      className={cn(
        "no-print fixed bottom-6 right-0 z-50 flex flex-col items-end gap-3 sm:right-6",
        avoidRail && `xl:right-auto xl:items-start ${LEFT_DOCK[contentStart]}`,
      )}
    >
      {open && (
        <section
          aria-label="Help assistant"
          className="mr-4 flex h-[min(560px,calc(100vh-7rem))] w-[min(380px,calc(100vw-2rem))] flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-pop sm:mr-0"
        >
          <header className="flex items-center justify-between gap-2 border-b border-line px-4 py-3">
            <p className="flex items-center gap-2 font-semibold text-fg">
              <Bot className="size-5 text-link" aria-hidden />
              TechParity help
            </p>
            <Button variant="ghost" size="icon-sm" aria-label="Close help" onClick={() => setOpen(false)}>
              <X />
            </Button>
          </header>
          <div className="flex-1 space-y-3 overflow-y-auto p-4 text-sm" aria-live="polite">
            <p className="rounded-lg bg-subtle p-3 text-body">
              Hi! Ask me anything about TechParity: how scoring works, what a section of the report means, your trial or
              membership.
            </p>
            {messages.length === 0 && (
              <div className="flex flex-wrap gap-2">
                {STARTERS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => ask(q)}
                    className="rounded-full border border-line-strong px-3 py-1 text-xs text-body hover:border-primary hover:text-fg"
                  >
                    {q}
                  </button>
                ))}
              </div>
            )}
            {messages.map((m, i) =>
              m.from === "user" ? (
                <p key={i} className="ml-8 rounded-lg bg-primary p-3 text-primary-fg">
                  {m.text}
                </p>
              ) : (
                <div key={i} className="mr-4 space-y-2 rounded-lg bg-subtle p-3 text-body">
                  {m.answer && <p className="font-semibold text-fg">{m.answer.title}</p>}
                  <p>{m.answer?.answer ?? m.text}</p>
                  {m.answer?.link && (
                    <Link to={m.answer.link} className="inline-block font-semibold text-link hover:underline" onClick={() => setOpen(false)}>
                      {m.answer.link_label ?? "Open"} →
                    </Link>
                  )}
                  {m.related.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {m.answer && <span className="w-full text-xs text-muted">Related:</span>}
                      {m.related.map((r) => (
                        <button
                          key={r.title}
                          type="button"
                          onClick={() => ask(r.title)}
                          className="rounded-full border border-line-strong px-2.5 py-0.5 text-xs text-body hover:border-primary hover:text-fg"
                        >
                          {r.title}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ),
            )}
            {busy && <p className="mr-4 w-16 animate-pulse rounded-lg bg-subtle p-3 text-muted">…</p>}
            <div ref={end} />
          </div>
          <form onSubmit={submit} className="flex gap-2 border-t border-line p-3">
            <label htmlFor="help-question" className="sr-only">
              Your question
            </label>
            <input
              ref={field}
              id="help-question"
              value={input}
              maxLength={500}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask a question…"
              className="h-10 flex-1 rounded-lg border border-line-strong bg-surface px-3 text-sm text-fg placeholder:text-faint focus-visible:border-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/25"
            />
            <Button type="submit" size="icon" className="rounded-full" aria-label="Send" disabled={!input.trim() || busy}>
              <Send />
            </Button>
          </form>
        </section>
      )}
      <button
        type="button"
        aria-expanded={open}
        aria-label={open ? "Close help" : "Open help"}
        onClick={() => setOpen(!open)}
        className={cn(
          "flex h-12 w-8 items-center justify-center rounded-l-full bg-primary text-primary-fg shadow-pop transition-colors hover:bg-primary-hover " +
            "sm:size-14 sm:rounded-full " +
            (avoidRail ? "xl:size-11 " : "") +
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-canvas",
        )}
      >
        {open ? <X className="size-5 sm:size-6" aria-hidden /> : <MessageCircleQuestion className="size-5 sm:size-6" aria-hidden />}
      </button>
    </div>
  );
}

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

/** The help chatbot: a floating button that opens a small chat answering questions about the app. */
export function HelpChat() {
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
    <div className="no-print fixed bottom-6 right-0 z-50 flex flex-col items-end gap-3 sm:right-6">
      {open && (
        <section
          aria-label="Help assistant"
          className="mr-4 flex h-[min(560px,calc(100vh-7rem))] w-[min(380px,calc(100vw-2rem))] flex-col overflow-hidden rounded-xl border border-slate-700 bg-slate-900 shadow-2xl sm:mr-0"
        >
          <header className="flex items-center justify-between gap-2 border-b border-slate-800 px-4 py-3">
            <p className="flex items-center gap-2 font-semibold text-white">
              <Bot className="size-5 text-indigo-300" aria-hidden />
              TechParity help
            </p>
            <Button variant="ghost" size="icon" aria-label="Close help" onClick={() => setOpen(false)}>
              <X />
            </Button>
          </header>
          <div className="flex-1 space-y-3 overflow-y-auto p-4 text-sm" aria-live="polite">
            <p className="rounded-lg bg-slate-800/70 p-3 text-slate-200">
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
                    className="rounded-full border border-slate-700 px-3 py-1 text-xs text-slate-300 hover:border-indigo-500 hover:text-white"
                  >
                    {q}
                  </button>
                ))}
              </div>
            )}
            {messages.map((m, i) =>
              m.from === "user" ? (
                <p key={i} className="ml-8 rounded-lg bg-indigo-600 p-3 text-white">
                  {m.text}
                </p>
              ) : (
                <div key={i} className="mr-4 space-y-2 rounded-lg bg-slate-800/70 p-3 text-slate-200">
                  {m.answer && <p className="font-semibold text-white">{m.answer.title}</p>}
                  <p>{m.answer?.answer ?? m.text}</p>
                  {m.answer?.link && (
                    <Link to={m.answer.link} className="inline-block font-semibold text-indigo-300 hover:underline" onClick={() => setOpen(false)}>
                      {m.answer.link_label ?? "Open"} →
                    </Link>
                  )}
                  {m.related.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {m.answer && <span className="w-full text-xs text-slate-400">Related:</span>}
                      {m.related.map((r) => (
                        <button
                          key={r.title}
                          type="button"
                          onClick={() => ask(r.title)}
                          className="rounded-full border border-slate-600 px-2.5 py-0.5 text-xs text-slate-300 hover:border-indigo-500 hover:text-white"
                        >
                          {r.title}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ),
            )}
            {busy && <p className="mr-4 w-16 animate-pulse rounded-lg bg-slate-800/70 p-3 text-slate-400">…</p>}
            <div ref={end} />
          </div>
          <form onSubmit={submit} className="flex gap-2 border-t border-slate-800 p-3">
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
              className="h-10 flex-1 rounded-md border border-input bg-slate-950/70 px-3 text-sm text-slate-100 placeholder:text-slate-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
            <Button type="submit" size="icon" aria-label="Send" disabled={!input.trim() || busy}>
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
          "flex h-12 w-8 items-center justify-center rounded-l-full bg-indigo-600 text-white shadow-lg shadow-indigo-900/50 transition-transform " +
            "sm:size-14 sm:rounded-full sm:hover:scale-105 " +
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background",
        )}
      >
        {open ? <X className="size-5 sm:size-6" aria-hidden /> : <MessageCircleQuestion className="size-5 sm:size-6" aria-hidden />}
      </button>
    </div>
  );
}

import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import NotFound from "@/pages/NotFound";

import { scrollToHash } from "./Layout";

afterEach(() => vi.useRealTimers());

describe("scrollToHash", () => {
  it("scrolls to the #hash target, waiting for a lazy page to render it", () => {
    vi.useFakeTimers();
    const scrollIntoView = vi.fn();
    let rendered = false;
    const find = vi.fn((id: string) => (rendered && id === "membership" ? { scrollIntoView } : null));
    scrollToHash("#membership", find);
    expect(scrollIntoView).not.toHaveBeenCalled();
    rendered = true;
    vi.advanceTimersByTime(100);
    expect(scrollIntoView).toHaveBeenCalledOnce();
  });

  it("does nothing without a hash, and gives up after a while", () => {
    vi.useFakeTimers();
    const find = vi.fn(() => null);
    scrollToHash("", find);
    expect(find).not.toHaveBeenCalled();
    scrollToHash("#nowhere", find);
    vi.advanceTimersByTime(10_000);
    expect(find.mock.calls.length).toBeLessThanOrEqual(21);
  });

  it("can be cancelled when the page changes", () => {
    vi.useFakeTimers();
    const find = vi.fn(() => null);
    const cancel = scrollToHash("#later", find);
    cancel();
    vi.advanceTimersByTime(1_000);
    expect(find).toHaveBeenCalledOnce();
  });
});

describe("NotFound", () => {
  it("has a page heading", () => {
    const html = renderToStaticMarkup(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <NotFound />
      </MemoryRouter>,
    );
    expect(html).toMatch(/<h1[^>]*>Page not found<\/h1>/);
  });
});

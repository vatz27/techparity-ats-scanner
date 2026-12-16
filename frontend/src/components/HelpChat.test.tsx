import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { HelpChat, hasRightRail } from "./HelpChat";

describe("HelpChat", () => {
  it("docks to the screen's right edge on a phone so it never covers a row's value", () => {
    // QA: at 390px the round button sat on "Must-haves met 9 / 12". Below sm it is a 32px tab at right-0, inside
    // the 16px page gutter plus the card padding; from sm up it is the round button again.
    const html = renderToStaticMarkup(<HelpChat />); // closed: no links yet, so no router is needed
    expect(html).toMatch(/class="[^"]*fixed[^"]*right-0[^"]*sm:right-6/);
    expect(html).toMatch(/aria-label="Open help"[^>]*class="[^"]*w-8[^"]*sm:size-14/);
  });

  it("is a slim tab in the page gutter on a page with a right rail, clear of the rail and the text", () => {
    expect(hasRightRail("/audits/11")).toBe(true);
    expect(hasRightRail("/audits/new")).toBe(false);
    expect(hasRightRail("/dashboard")).toBe(false);
    const docked = renderToStaticMarkup(<HelpChat avoidRail />);
    expect(docked).toMatch(/class="[^"]*fixed[^"]*xl:right-0/);
    expect(docked).toMatch(/aria-label="Open help"[^>]*class="[^"]*xl:w-8/);
    expect(renderToStaticMarkup(<HelpChat />)).not.toContain("xl:w-8");
  });
});

import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { BridgeAllDialog, MAX_BRIDGES_AT_ONCE } from "./BridgeAllDialog";
import type { Bridge } from "@/lib/types";

const bridge = (i: number): Bridge => ({
  requirement_id: `R${i}`,
  line: i,
  old: `Used tool ${i}`,
  new: `Used tool ${i} (comparable to Term ${i})`,
  why: `Tool ${i} and Term ${i} are both in O*NET category Medical software`,
  source: "onet_category",
});

const render = (bridges: Bridge[]) =>
  renderToStaticMarkup(<BridgeAllDialog bridges={bridges} labelOf={(b) => b.requirement_id} onAccept={() => {}} onClose={() => {}} busy={false} />);

describe("BridgeAllDialog", () => {
  it("previews every bridge with its reason, each checked by default", () => {
    const html = render([bridge(1), bridge(2)]);
    expect(html.match(/type="checkbox"/g)).toHaveLength(2);
    expect(html.match(/checked=""/g)).toHaveLength(2);
    expect(html).toContain("Used tool 2 (comparable to Term 2)");
    expect(html).toContain("O*NET category Medical software");
    expect(html).toContain("Accept selected (2)");
  });

  it(`accepts at most ${MAX_BRIDGES_AT_ONCE} at once`, () => {
    const html = render(Array.from({ length: 12 }, (_, i) => bridge(i + 1)));
    expect(html.match(/type="checkbox"/g)).toHaveLength(MAX_BRIDGES_AT_ONCE);
    expect(html).toContain(`Accept selected (${MAX_BRIDGES_AT_ONCE})`);
    expect(html).toContain(`first ${MAX_BRIDGES_AT_ONCE} of 12`);
  });
});

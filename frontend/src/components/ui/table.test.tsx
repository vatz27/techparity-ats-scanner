import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { Table } from "./table";

describe("Table", () => {
  it("is the containing block for its absolutely positioned children", () => {
    // QA: on the Dashboard at 390px an sr-only span (position: absolute) escaped the scrolling wrapper and widened
    // the page. A positioned wrapper keeps it inside the scroll area.
    const html = renderToStaticMarkup(
      <Table>
        <tbody>
          <tr>
            <td>
              Open report<span className="sr-only">: A long audit title</span>
            </td>
          </tr>
        </tbody>
      </Table>,
    );
    const wrapper = html.slice(0, html.indexOf("<table"));
    expect(wrapper).toContain("relative");
    expect(wrapper).toContain("overflow-x-auto");
  });
});

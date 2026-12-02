import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { VersionTrend } from "./charts";

describe("VersionTrend", () => {
  it("names each of its three lines in a legend", () => {
    // QA: the trend chart had three unlabelled lines.
    const html = renderToStaticMarkup(
      <VersionTrend
        data={[
          { label: "v1.0", overall: 60, recruiter: 65, ats: 50 },
          { label: "v1.1", overall: 70, recruiter: 74, ats: 62 },
        ]}
      />,
    );
    const legend = html.slice(html.indexOf('aria-label="Chart legend"'));
    for (const name of ["Overall", "Recruiter view", "Keyword ATS view"]) expect(legend).toContain(name);
  });
});

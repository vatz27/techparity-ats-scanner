import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { StaticRouter } from "react-router-dom/server";
import { describe, expect, it } from "vitest";

import { LookupResult, TechCard, YourTechnologies, type Load } from "./TechSearch";
import type { TechInsight, TechInsights } from "@/lib/types";

const react: TechInsight = {
  name: "React",
  category: "Frontend",
  in_resume_lines: 2,
  summary: "React is a free and open-source front-end JavaScript library.",
  url: "https://en.wikipedia.org/wiki/React_(software)",
  thumbnail: "https://upload.wikimedia.org/react.png",
  popularity: { questions: 470000 },
  related: ["javascript", "python", "redux"],
  related_in_resume: ["python"],
  sources: [
    { name: "Wikipedia", url: "https://en.wikipedia.org/wiki/React_(software)", ok: true },
    { name: "Stack Overflow", url: "https://stackoverflow.com/questions/tagged/reactjs", ok: true },
  ],
};

const insights = (over: Partial<TechInsights> = {}): Load<TechInsights> => ({
  status: "ready",
  data: {
    resume_source: { kind: "audit", title: "Platform role (v1.2)", updated_at: "2026-11-30T10:00:00Z" },
    technologies: [react],
    fetched_at: "2026-12-01T09:30:00Z",
    ...over,
  },
});

const render = (node: ReactElement) => renderToStaticMarkup(<StaticRouter location="/tech-search">{node}</StaticRouter>);

describe("Your technologies", () => {
  it("shows skeletons while loading", () => {
    const html = render(<YourTechnologies state={{ status: "loading" }} />);
    expect(html).toContain('aria-busy="true"');
    expect(html).toContain("animate-pulse");
  });

  it("shows the error when the whole call fails", () => {
    const html = render(<YourTechnologies state={{ status: "error", message: "You've used today's 40 live technology insight loads" }} />);
    expect(html).toContain('role="alert"');
    expect(html).toContain("Couldn&#x27;t load live technology data: You&#x27;ve used today&#x27;s 40");
  });

  it("asks for a resume and links to scan or build one when there is none", () => {
    const html = render(<YourTechnologies state={insights({ resume_source: null, technologies: [] })} />);
    expect(html).toContain("Scan or build a resume first");
    expect(html).toContain('href="/audits/new"');
    expect(html).toContain('href="/resumes/new"');
  });

  it("says so when the resume names no technology", () => {
    const html = render(<YourTechnologies state={insights({ technologies: [] })} />);
    expect(html).toContain("No technologies recognised");
    expect(html).toContain("Platform role (v1.2)");
  });

  it("lists the technologies with where the data comes from", () => {
    const html = render(<YourTechnologies state={insights()} />);
    expect(html).toContain("From your audit &quot;Platform role (v1.2)&quot;");
    expect(html).toContain("Live from Wikipedia and Stack Overflow, fetched ");
    expect(html).toContain("React is a free and open-source");
    expect(html).toContain("470,000</span> questions");
    expect(html).toContain("On 2 lines of your resume");
    expect(html).not.toContain("Some sources didn");
  });

  it("marks a failing source without hiding the technology", () => {
    const failing: TechInsight = {
      ...react,
      popularity: null,
      related: [],
      related_in_resume: [],
      sources: [
        { name: "Wikipedia", url: "https://en.wikipedia.org/wiki/React_(software)", ok: true },
        { name: "Stack Overflow", url: null, ok: false },
      ],
    };
    const html = render(<YourTechnologies state={insights({ technologies: [failing] })} />);
    expect(html).toContain("Some sources didn&#x27;t answer");
    expect(html).toContain("Stack Overflow unavailable");
    expect(html).toContain("React is a free");
    expect(html).not.toContain("questions");
  });
});

describe("Technology card", () => {
  it("marks related technologies the user also has and links each source", () => {
    const html = render(<TechCard tech={react} />);
    expect(html).toMatch(/<span[^>]*title="Also in your resume"[^>]*>python<span class="sr-only"> \(also in your resume\)/);
    expect(html).toContain(">redux</span>");
    expect(html).toMatch(/href="https:\/\/stackoverflow.com\/questions\/tagged\/reactjs"[^>]*target="_blank"[^>]*rel="noopener noreferrer"/);
    expect(html).toMatch(/<img[^>]*src="https:\/\/upload.wikimedia.org\/react.png"[^>]*referrerPolicy="no-referrer"/i);
  });

  it("says when there is no summary and the technology isn't in the resume", () => {
    const html = render(<TechCard tech={{ ...react, summary: null, thumbnail: null, in_resume_lines: 0 }} />);
    expect(html).toContain("No Wikipedia summary for this technology.");
    expect(html).toContain("Not in your resume");
    expect(html).not.toContain("<img");
  });
});

describe("Live lookup", () => {
  it("renders nothing before a search", () => {
    expect(render(<LookupResult state={null} />)).toBe("");
  });

  it("shows loading, error and the one result", () => {
    expect(render(<LookupResult state={{ status: "loading" }} />)).toContain('aria-busy="true"');
    expect(render(<LookupResult state={{ status: "error", message: "Request failed (502)" }} />)).toContain("Request failed (502)");
    const html = render(<LookupResult state={insights()} />);
    expect(html).toContain("<h3");
    expect(html).toContain("React");
    expect(html).toContain("Live from Wikipedia and Stack Overflow, fetched ");
  });
});

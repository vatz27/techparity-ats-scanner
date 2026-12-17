// Rebuilds the PDF resume fixtures from the app's own resume templates.
//
// Needs a running Skora build with dev login on (the staging copy: http://localhost:8280). For each template below it
// signs in, saves a resume through /api/resumes, opens the resume's review page, presses "Preview & download" and
// prints the print window it opens to a PDF (window.print is stubbed). Each PDF gets a <name>.expected.json beside it
// with the facts the parsing tests look for.
// The DOCX, text, image-only and other edge fixtures come from make_fixtures.py (same folder).
//
//   node backend/tests/fixtures/resumes/make_fixtures.mjs          BASE_URL=http://localhost:8280 by default
//
// All people, companies, emails and phone numbers are made up (555-01xx and Ofcom drama numbers, example.com).
import { writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

// Playwright: a normal install, or point PLAYWRIGHT_MODULE at one elsewhere (its index.mjs).
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE ?? "playwright");

const BASE = process.env.BASE_URL ?? "http://localhost:8280";
const HERE = path.dirname(fileURLToPath(import.meta.url));
const SEEKER = { email: "fixture.maker@example.com", name: "Fixture Maker" };

const MAYA = {
  personal: {
    name: "Maya Lindqvist",
    headline: "Senior Backend Engineer",
    email: "maya.lindqvist@example.com",
    phone: "+1 (415) 555-0142",
    location: "Portland, OR",
    website: "",
    linkedin: "linkedin.com/in/maya-lindqvist-example",
    github: "github.com/maya-lindqvist-example",
  },
  summary:
    "Backend engineer with 10 years building high-throughput order and payment services in Python. Comfortable owning " +
    "systems end to end, from schema design and event streaming to on-call and capacity planning.",
  experience: [
    {
      role: "Senior Backend Engineer",
      company: "Northwind Logistics",
      location: "Portland, OR",
      start: "2021-03",
      end: "",
      current: true,
      bullets: [
        "Designed an event-driven shipment tracking platform on Kafka and PostgreSQL that handles 40 million events a day with under 200 ms end-to-end latency",
        "Led the migration of 30 Django services from EC2 to Kubernetes on AWS with Terraform, cutting infrastructure cost by 28%",
        "Mentored 4 engineers and ran the weekly architecture review for the logistics platform group",
      ],
    },
    {
      role: "Backend Engineer",
      company: "Contoso Health",
      location: "Seattle, WA",
      start: "2017-06",
      end: "2021-02",
      current: false,
      bullets: [
        "Built a GraphQL API in Python for patient scheduling used by 120 clinics, replacing three legacy REST services",
        "Introduced Redis caching for appointment search, reducing p95 response time from 900 ms to 140 ms",
      ],
    },
    {
      role: "Software Developer",
      company: "Tailspin Toys",
      location: "Remote",
      start: "2015-01",
      end: "2017-05",
      current: false,
      bullets: ["Wrote Docker-based integration tests for the checkout service, raising release confidence and test coverage to 85%"],
    },
  ],
  education: [{ degree: "B.S. Computer Science", school: "Oregon State University", start: "2010", end: "2014", score: "" }],
  skills: ["Python", "Django", "PostgreSQL", "Redis", "Kafka", "Docker", "Kubernetes", "AWS", "Terraform", "GraphQL"],
  languages: ["English", "Swedish"],
  certifications: [{ name: "AWS Certified Solutions Architect", issuer: "Amazon Web Services", year: "2022" }],
  jd: `Senior Backend Engineer
Requirements
- 7+ years building backend services
- Must have: Python, Django, PostgreSQL, Redis and Kafka
- Docker, Kubernetes and Terraform on AWS
- GraphQL API design`,
};

const ARJUN = {
  personal: {
    name: "Arjun Venkataraman",
    headline: "Senior Data Scientist",
    email: "arjun.venkat@example.com",
    phone: "+44 20 7946 0958",
    location: "London, UK",
    website: "",
    linkedin: "linkedin.com/in/arjun-venkat-example",
    github: "",
  },
  summary:
    "Data scientist with 8 years turning messy retail and marketplace data into pricing and demand models that ship. " +
    "Strong on experimentation, feature pipelines and explaining results to non-technical leaders.",
  experience: [
    {
      role: "Senior Data Scientist",
      company: "Fabrikam Marketplace",
      location: "London, UK",
      start: "2020-09",
      end: "",
      current: true,
      bullets: [
        "Built a demand forecasting model in PyTorch and Spark for 2 million products, improving forecast accuracy by 18% over the previous baseline",
        "Designed the A/B testing framework used by 9 product teams, with automated guardrail metrics in Snowflake",
        "Scheduled nightly feature pipelines in Airflow that feed 14 production models",
      ],
    },
    {
      role: "Data Scientist",
      company: "Litware Retail",
      location: "Manchester, UK",
      start: "2016-02",
      end: "2020-08",
      current: false,
      bullets: [
        "Built churn models in scikit-learn and pandas that cut customer churn by 6% through targeted retention offers",
        "Published weekly Tableau dashboards on store performance for 40 regional managers",
      ],
    },
  ],
  education: [{ degree: "M.Sc. Statistics", school: "University of Warwick", start: "2014", end: "2015", score: "" }],
  skills: ["Python", "SQL", "pandas", "scikit-learn", "PyTorch", "Spark", "Airflow", "Tableau", "Snowflake", "A/B testing"],
  languages: ["English", "Tamil"],
  certifications: [],
  jd: `Senior Data Scientist
Requirements
- 5+ years of applied data science
- Must have: Python, SQL, pandas and scikit-learn
- Deep learning with PyTorch
- Spark, Airflow and Snowflake
- Tableau dashboards and A/B testing`,
};

const ELENA = {
  personal: {
    name: "Elena Marchetti",
    headline: "Lead Frontend Engineer",
    email: "elena.marchetti@example.com",
    phone: "+1 (212) 555-0187",
    location: "New York, NY",
    website: "elena-marchetti.example.com",
    linkedin: "linkedin.com/in/elena-marchetti-example",
    github: "github.com/elena-marchetti-example",
  },
  summary:
    "Frontend engineer with 9 years shipping accessible, fast web products in React and TypeScript, and leading small " +
    "teams through design-system and performance work.",
  experience: [
    {
      role: "Lead Frontend Engineer",
      company: "Adventure Works",
      location: "New York, NY",
      start: "2022-01",
      end: "",
      current: true,
      bullets: [
        "Led a team of 6 engineers rebuilding the booking flow in React, TypeScript and Next.js, lifting mobile conversion by 12%",
        "Created a shared Storybook design system with 80 components adopted across 5 product teams",
        "Cut the largest JavaScript bundle by 45% with route-level code splitting and image optimisation",
      ],
    },
    {
      role: "Frontend Engineer",
      company: "Woodgrove Bank",
      location: "Boston, MA",
      start: "2018-04",
      end: "2021-12",
      current: false,
      bullets: [
        "Built the customer onboarding web app in React with a GraphQL backend on Node.js, serving 300,000 sign-ups a year",
        "Wrote Jest unit tests and Playwright end-to-end tests that caught 90% of regressions before release",
      ],
    },
    {
      role: "Web Developer",
      company: "Fourth Coffee",
      location: "Boston, MA",
      start: "2015-07",
      end: "2018-03",
      current: false,
      bullets: ["Turned Figma designs into responsive CSS layouts for the online store and loyalty pages"],
    },
  ],
  education: [{ degree: "B.A. Computer Science", school: "Boston University", start: "2011", end: "2015", score: "" }],
  skills: ["React", "TypeScript", "Next.js", "GraphQL", "Node.js", "Jest", "Playwright", "Storybook", "CSS", "Figma"],
  languages: ["English", "Italian"],
  certifications: [],
  jd: `Lead Frontend Engineer
Requirements
- 6+ years building web applications
- Must have: React, TypeScript and Next.js
- GraphQL and Node.js
- Testing with Jest and Playwright
- Storybook, CSS and Figma`,
};

const DANIEL = {
  personal: {
    name: "Daniel Osei",
    headline: "Senior Financial Analyst",
    email: "daniel.osei@example.com",
    phone: "+1 (312) 555-0119",
    location: "Chicago, IL",
    website: "",
    linkedin: "linkedin.com/in/daniel-osei-example",
    github: "",
  },
  summary:
    "Financial analyst with 7 years in FP&A for manufacturing and logistics businesses, building forecasts, budgets " +
    "and management reporting that leaders actually use.",
  experience: [
    {
      role: "Senior Financial Analyst",
      company: "Proseware Manufacturing",
      location: "Chicago, IL",
      start: "2021-05",
      end: "",
      current: true,
      bullets: [
        "Owned the annual budget and rolling forecast for a $450M business unit, with variance reporting in Power BI",
        "Automated month-end reporting with SQL and Excel VBA macros, saving the team 3 days every close",
        "Built a pricing model in Python that recovered $2.1M of margin across 600 customer contracts",
      ],
    },
    {
      role: "Financial Analyst",
      company: "Wide World Importers",
      location: "Chicago, IL",
      start: "2017-08",
      end: "2021-04",
      current: false,
      bullets: [
        "Reconciled cost centre data from SAP for 12 warehouses and presented monthly results to the CFO",
        "Rebuilt the capital expenditure tracker in Excel and Tableau for 40 active projects",
      ],
    },
  ],
  education: [{ degree: "B.B.A. Finance", school: "University of Illinois Chicago", start: "2013", end: "2017", score: "" }],
  skills: ["Excel", "SQL", "Power BI", "Tableau", "VBA", "SAP", "Python"],
  languages: ["English", "Twi"],
  certifications: [{ name: "CFA Level II Candidate", issuer: "CFA Institute", year: "2023" }],
  jd: `Senior Financial Analyst
Requirements
- 5+ years in FP&A or financial analysis
- Must have: Excel, SQL and Power BI
- Tableau reporting and VBA automation
- SAP and Python`,
};

// Template id -> (file, person, what the layout tests). Ids and layouts are in frontend/src/lib/templates.ts.
// Chrome prints the Google web fonts (variable fonts) as Type 3 fonts, which are big: only the fixtures marked
// `webfonts` keep them, to cover that real-world case; the rest print in the template's fallback font (Arial or a
// serif), which keeps each file small. The layout is the same either way.
const TEMPLATES = [
  { id: "clarity", file: "clarity_single_column.pdf", person: MAYA, layout: "single column, plain headings" },
  { id: "nimbus", file: "nimbus_single_pills.pdf", person: ARJUN, layout: "single column, skill pills" },
  { id: "aurora", file: "aurora_left_sidebar.pdf", person: ELENA, layout: "two-column, dark left sidebar, pills" },
  { id: "atlas", file: "atlas_left_sidebar_mono.pdf", person: MAYA, layout: "two-column, left sidebar, monospace headings" },
  { id: "meridian", file: "meridian_right_rail.pdf", person: DANIEL, layout: "two-column, right rail sidebar" },
  { id: "quantum", file: "quantum_band_header.pdf", person: ARJUN, layout: "gradient header band, two column body, pills", webfonts: true },
  { id: "monolith", file: "monolith_serif.pdf", person: DANIEL, layout: "centered serif headings, serif fallback font" },
];

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const ym = (value) => {
  const [y, m] = value.split("-");
  return m ? `${MONTHS[Number(m) - 1]} ${y}` : y;
};

/** The facts the parsing tests check: exactly what the resume shows, dates as the templates print them. */
function expected(person, layout, template) {
  return {
    source: `template:${template}`,
    layout,
    name: person.personal.name,
    email: person.personal.email,
    phone: person.personal.phone,
    roles: person.experience.map((e) => ({
      title: e.role,
      company: e.company,
      start: ym(e.start),
      end: e.current ? "Present" : ym(e.end),
    })),
    bullets: person.experience.flatMap((e) => e.bullets),
    skills: person.skills,
    jd: person.jd,
  };
}

function resumeData(person) {
  const { jd: _jd, ...rest } = person;
  return {
    domain: "Technology",
    level: "Experienced",
    projects: [],
    achievements: [],
    ...rest,
    experience: person.experience.map((e) => ({ ...e })),
  };
}

async function signIn(context) {
  const page = await context.newPage();
  await page.goto(`${BASE}/login`);
  await page.getByLabel("Email").fill(SEEKER.email);
  await page.getByLabel("Name").fill(SEEKER.name);
  await page.getByRole("button", { name: "Dev sign in" }).click();
  await page.waitForURL((u) => u.pathname !== "/login");
  await page.waitForLoadState("networkidle");
  return page;
}

async function printTemplate(page, template) {
  const created = await page.request.post(`${BASE}/api/resumes`, {
    data: { title: `Fixture ${template.id}`, source: "form", template_id: template.id, data: resumeData(template.person) },
  });
  if (!created.ok()) throw new Error(`create ${template.id}: ${created.status()} ${await created.text()}`);
  const { id } = await created.json();
  try {
    await page.goto(`${BASE}/resumes/${id}/review`);
    const button = page.getByRole("main").getByRole("button", { name: "Preview & download" }).first();
    await button.waitFor({ timeout: 60000 });
    const popupOpened = page.waitForEvent("popup");
    await button.click();
    // A resume the app thinks is incomplete gets a "missing a few things" dialog before the print window.
    const anyway = page.getByRole("button", { name: "Download anyway" });
    if (await anyway.isVisible()) await anyway.click();
    const popup = await popupOpened;
    await popup.waitForLoadState("load");
    await popup.waitForFunction(() => window.__printed >= 1, null, { timeout: 15000 });
    await popup.evaluate(() => document.fonts.ready);
    await popup.pdf({ path: path.join(HERE, template.file), format: "A4", printBackground: true, preferCSSPageSize: true });
    await popup.close();
  } finally {
    await page.request.delete(`${BASE}/api/resumes/${id}`);
  }
  const facts = expected(template.person, template.layout, template.id);
  facts.fonts = template.webfonts ? "Google web fonts (Type 3 in the PDF)" : "fallback fonts (web fonts unreachable)";
  writeFileSync(path.join(HERE, template.file.replace(/\.pdf$/, ".expected.json")), `${JSON.stringify(facts, null, 2)}\n`);
}

/** Prints `templates` in a fresh browser. Without web fonts, the font files (not the CSS) resolve to nowhere: a failed
 * Google Fonts stylesheet breaks the app itself (see the report), a failed font file just falls back. */
async function printAll(templates, webfonts) {
  const args = webfonts ? [] : ["--host-resolver-rules=MAP fonts.gstatic.com 127.0.0.1"];
  const browser = await chromium.launch({ args });
  try {
    const context = await browser.newContext({ viewport: { width: 1366, height: 900 } });
    // "Download PDF" prints from a window it opens; the stub stops a print dialog and records that it was asked for.
    await context.addInitScript(() => {
      window.print = () => {
        window.__printed = (window.__printed ?? 0) + 1;
      };
    });
    const page = await signIn(context);
    for (const template of templates) {
      await printTemplate(page, template);
      console.log(`wrote ${template.file}`);
    }
  } finally {
    await browser.close();
  }
}

await printAll(
  TEMPLATES.filter((t) => t.webfonts),
  true,
);
await printAll(
  TEMPLATES.filter((t) => !t.webfonts),
  false,
);

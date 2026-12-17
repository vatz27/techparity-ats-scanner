// Writes two_roles_drawn_bullets.pdf. Run with PLAYWRIGHT_MODULE set to a playwright index.mjs.
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE ?? "playwright");
const browser = await chromium.launch();
const page = await browser.newPage();
const row = (a, b) => `<div class="r"><b>${a}</b><b>${b}</b></div>`;
const skill = (a, b) => `<tr><td><b>${a}</b></td><td>${b}</td></tr>`;
await page.setContent(`<style>body{font:10pt Arial;margin:0}h1,.c{text-align:center;margin:2px}h2{font-size:11pt;margin:10px 0 4px;border-bottom:1px solid}
ul{margin:2px 0;padding-left:14px}.r{display:flex;justify-content:space-between}td{vertical-align:top;padding:1px 9px 1px 0}</style>
<h1>ASHA VERMA</h1><div class="c"><b>AI Full-Stack Engineer · LLM Apps, AI Agents, Go & React</b></div>
<div class="c">Puducherry, India (open to relocate) | +91 90000 12345 | asha.v@example.com | <a href="https://www.linkedin.com/in/asha-verma-example">LinkedIn</a> | <a href="https://github.com/asha-example">GitHub</a></div>
<h2>SUMMARY</h2><div>Full-stack engineer with a year of production experience, building Go APIs and React front ends for an ordering platform, and shipping products that use language models end to end.</div>
<h2>EXPERIENCE</h2>${row("Northwind", "Jan 2026 – Present")}${row("SDE-1 (Software Development Engineer)", "Jul 2026 – Present")}
<ul><li>Built Go backend APIs (gRPC/REST, PostgreSQL) for a supplier portal where suppliers log in, review purchase orders, and approve or reject them. Live in production.</li><li>Added webhooks and email notifications for order updates.</li></ul>
${row("Software Engineer Intern", "Jan 2026 – Jun 2026")}<ul><li>Built an approval step for purchase orders.</li></ul>
<h2>AI PROJECTS</h2><ul><li><b>QuizPal</b> (Python, Flutter, OpenAI and Gemini APIs): AI learning app for school students, published on both app stores. Generates quizzes as validated structured output and has a chatbot.</li><li><b>Review helper</b>: custom tools for reviewing code changes, raising them and checking a release before it goes out.</li></ul>
<h2>SKILLS</h2><table>${skill("AI / LLM", "LLM APIs (OpenAI, Gemini), AI agents, prompt engineering")}${skill("Languages", "Go, Python, TypeScript/JavaScript, SQL")}${skill("Frontend & Mobile", "React, Next.js, Flutter")}${skill("Tools", "Git, AWS (basic)")}</table>
<h2>EDUCATION</h2>${row("B.Tech, Computer Science and Business Systems", "2022 – 2026")}<div>Lakeside Engineering College, Puducherry, India · CGPA 8.5</div>
<h2>ACHIEVEMENTS & LANGUAGES</h2><ul><li>Finalist: Smart India Hackathon</li><li>English (professional), Tamil (native), French (basic)</li></ul>`);
await page.pdf({ path: new URL("two_roles_drawn_bullets.pdf", import.meta.url).pathname, format: "A4", margin: { top: "15mm", bottom: "15mm", left: "15mm", right: "15mm" } });
await browser.close();

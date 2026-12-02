// Fills the Content-Security-Policy script hashes into the Caddyfile at image build time (deploy/web.Dockerfile).
//
//   node csp-hashes.mjs <dist dir> <Caddyfile in> <Caddyfile out>
//
// The CSP allows only same-origin script files plus the exact inline scripts the app ships, by SHA-256:
//   - inline <script> blocks in dist/index.html (the theme-before-first-paint snippet), and
//   - inline scripts the bundle writes into a window it opens (the "Download PDF" print window inherits this page's CSP).
// Hashing them at build time means editing either script needs no Caddyfile change. The placeholder
// __CSP_SCRIPT_HASHES__ in the Caddyfile is replaced with the list ('sha256-...' ...), empty when there are none.
import { createHash } from "node:crypto";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const PLACEHOLDER = "__CSP_SCRIPT_HASHES__";
const [distDir, caddyIn, caddyOut] = process.argv.slice(2);
if (!distDir || !caddyIn || !caddyOut) {
  console.error("usage: node csp-hashes.mjs <dist dir> <Caddyfile in> <Caddyfile out>");
  process.exit(2);
}

const sha256 = (text) => `'sha256-${createHash("sha256").update(text, "utf8").digest("base64")}'`;

// <script> without a src attribute in the HTML. Its text is hashed exactly as written, whitespace included.
function htmlInlineScripts(html) {
  const found = [];
  for (const match of html.matchAll(/<script(\s[^>]*)?>([\s\S]*?)<\/script>/gi)) {
    const attributes = match[1] ?? "";
    if (!/\ssrc\s*=/i.test(attributes) && match[2].trim()) found.push(match[2]);
  }
  return found;
}

// "<script>...<\/script>" inside a JS string literal of the bundle, with the string's escapes undone. Skipped: text
// with a "<" in it, or that starts with a quote (the string closed straight after "<script>"). Those are pieces of
// React's own HTML templates, not scripts.
function bundleInlineScripts(js) {
  const found = [];
  for (const match of js.matchAll(/<script>([^<]+?)<\\?\/script>/g)) {
    if (!/^["'`]/.test(match[1])) found.push(match[1].replace(/\\(["'`\\/])/g, "$1"));
  }
  return found;
}

const scripts = htmlInlineScripts(readFileSync(join(distDir, "index.html"), "utf8"));
const assets = join(distDir, "assets");
for (const name of readdirSync(assets).filter((n) => n.endsWith(".js")).sort()) {
  scripts.push(...bundleInlineScripts(readFileSync(join(assets, name), "utf8")));
}

const hashes = [...new Set(scripts.map(sha256))];
const caddyfile = readFileSync(caddyIn, "utf8");
if (!caddyfile.includes(PLACEHOLDER)) {
  console.error(`${caddyIn} has no ${PLACEHOLDER} in its Content-Security-Policy`);
  process.exit(1);
}
writeFileSync(caddyOut, caddyfile.replaceAll(PLACEHOLDER, hashes.join(" ")));
console.log(`CSP script hashes (${hashes.length}): ${hashes.join(" ") || "none"}`);

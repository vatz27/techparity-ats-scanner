// Google sign-in browser scenarios against the isolated e2e stack that e2e/run_e2e.sh starts. Run that script, not this
// file: it sets E2E_WEB, E2E_API, E2E_IDP, E2E_DB and E2E_OUT. E2E_ONLY=a,c runs some scenarios; E2E_HEADED=1 shows it.
import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";

// Playwright: a normal install, or point PLAYWRIGHT_MODULE at one elsewhere (its index.mjs).
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE ?? "playwright");

const WEB = process.env.E2E_WEB ?? "http://localhost:5174";
const IDP = process.env.E2E_IDP ?? "http://127.0.0.1:9100";
const DB = process.env.E2E_DB;
const OUT = process.env.E2E_OUT ?? "/tmp/techparity-sso-e2e";
const ONLY = (process.env.E2E_ONLY ?? "").split(",").map((s) => s.trim()).filter(Boolean);
const COOKIE = "tp_session";
const EVIL = "http://evil.example";
mkdirSync(OUT, { recursive: true });

// --- small helpers ------------------------------------------------------------------------------------------------
function check(ok, message) {
  if (!ok) throw new Error(message);
}

const sql = (query) => (DB ? execFileSync("sqlite3", [DB, query], { encoding: "utf8" }).trim() : "");

async function idp(body) {
  const response = await fetch(`${IDP}/_control`, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  return response.json();
}

let browser;
const contexts = [];
async function freshPage() {
  const context = await browser.newContext({ baseURL: WEB });
  contexts.push(context);
  return context.newPage();
}

let shotNo = 0;
async function shot(page, name) {
  shotNo += 1;
  const file = path.join(OUT, `${String(shotNo).padStart(2, "0")}-${name}.png`);
  await page.screenshot({ path: file, fullPage: true });
  return file;
}

const here = (page) => new URL(page.url());
const sessionCookie = async (page) => (await page.context().cookies(WEB)).find((c) => c.name === COOKIE);

// A same-origin fetch from the app page, the way the web app itself calls the API.
async function api(page, method, url, body) {
  return page.evaluate(
    async ([m, u, b]) => {
      const response = await fetch(u, {
        method: m,
        credentials: "same-origin",
        headers: b ? { "Content-Type": "application/json" } : {},
        body: b ? JSON.stringify(b) : undefined,
      });
      let json = null;
      try {
        json = await response.json();
      } catch {
        json = null;
      }
      return { status: response.status, json };
    },
    [method, url, body],
  );
}

// Login page -> "Continue with Google" -> the fake IdP's account picker. Returns once the picker is showing.
async function openPicker(page, from = "/login") {
  await page.goto(from);
  if (here(page).pathname !== "/login") await page.waitForURL((u) => u.pathname === "/login");
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await page.waitForURL((u) => u.href.startsWith(`${IDP}/authorize`));
}

// Pick an account on the IdP page and follow the redirect back into the app.
async function pickAccount(page, email) {
  await page.getByRole("button", { name: new RegExp(`^${email.replace(/[.@]/g, "\\$&")}`) }).click();
  // Back in the app (or anywhere else, so a bad redirect fails the check instead of timing out).
  await page.waitForURL((u) => !u.href.startsWith(IDP) && !(u.origin === WEB && u.pathname.startsWith("/api/")));
  await page.waitForLoadState("networkidle");
}

// Pick an account but do not follow the IdP's redirect: returns the callback URL (code + state) for a test to replay
// or tamper with.
async function callbackUrl(page, email) {
  const txn = await page.locator('input[name="txn"]').first().inputValue();
  const response = await page.context().request.post(`${IDP}/authorize/decide`, {
    form: { txn, account: email },
    maxRedirects: 0,
  });
  check(response.status() === 302, `IdP decide answered ${response.status()}`);
  return response.headers().location;
}

async function signIn(email, from = "/login") {
  const page = await freshPage();
  await openPicker(page, from);
  await pickAccount(page, email);
  check(await sessionCookie(page), `${email}: no ${COOKIE} cookie after sign-in (at ${page.url()})`);
  return page;
}

async function me(page) {
  return api(page, "GET", "/api/auth/me");
}

async function expectNoSession(page, label) {
  check(!(await sessionCookie(page)), `${label}: a ${COOKIE} cookie was set`);
  const status = (await me(page)).status;
  check(status === 401, `${label}: /api/auth/me answered ${status}, expected 401`);
}

async function expectLoginError(page, code, label) {
  const url = here(page);
  check(url.pathname === "/login", `${label}: ended at ${url.pathname}${url.search}, expected /login`);
  check(url.searchParams.get("error") === code, `${label}: error=${url.searchParams.get("error")}, expected ${code}`);
  const alert = page.getByRole("alert");
  await alert.first().waitFor({ timeout: 5000 });
  const text = (await alert.first().innerText()).trim();
  check(text.length > 0, `${label}: the error message is empty`);
  return text;
}

async function adminUserId(page, email) {
  const users = await api(page, "GET", "/api/admin/users");
  check(users.status === 200, `GET /api/admin/users answered ${users.status}`);
  return users.json.find((u) => u.email === email)?.id;
}

// --- scenarios ----------------------------------------------------------------------------------------------------
const scenarios = {
  async a(log) {
    await idp({ mode: "normal", reset: true });
    const page = await freshPage();
    await openPicker(page);
    log.shots.push(await shot(page, "a-idp-picker"));
    const sent = (await idp()).authorize.at(-1);
    const expected = {
      response_type: "code",
      client_id: "e2e-client",
      redirect_uri: `${WEB}/api/auth/google/callback`,
      scope: "openid email profile",
      code_challenge_method: "S256",
    };
    for (const [key, value] of Object.entries(expected)) check(sent[key] === value, `authorize ${key}=${sent[key]}`);
    for (const key of ["state", "nonce", "code_challenge", "prompt"]) check(sent[key], `authorize has no ${key}`);
    check(sent.code_challenge.length === 43, "code_challenge is not a base64url SHA-256");

    await pickAccount(page, "alice@example.com");
    const url = here(page);
    log.shots.push(await shot(page, "a-welcome-profile"));
    check(url.pathname === "/profile" && url.searchParams.get("welcome") === "1", `new user landed on ${url.href}`);

    const token = (await idp()).token.at(-1);
    check(token.status === 200, `token request failed: ${JSON.stringify(token)}`);
    check(token.code_verifier && token.client_secret_sent, "backend sent no code_verifier or client_secret");
    check(token.redirect_uri === expected.redirect_uri, `token redirect_uri=${token.redirect_uri}`);

    const cookie = await sessionCookie(page);
    check(cookie.httpOnly, "tp_session is not HttpOnly");
    check(cookie.sameSite === "Lax", `tp_session SameSite=${cookie.sameSite}`);
    log.notes.push(`cookie: path=${cookie.path} secure=${cookie.secure} expires=${cookie.expires}`);
    const docCookie = await page.evaluate(() => document.cookie);
    check(!docCookie.includes(COOKIE), "tp_session is readable from document.cookie");
    const storage = await page.evaluate(() => JSON.stringify({ ...localStorage, ...sessionStorage }));
    check(!storage.includes(cookie.value), "the session value is in web storage");
    check(!/token\\?"\s*:\s*\\?"|eyJ[\w-]+\.[\w-]+\./.test(storage), `web storage holds a token: ${storage.slice(0, 300)}`);

    await page.getByLabel("Target role").fill("Backend Engineer");
    await page.getByRole("button", { name: /save/i }).first().click();
    await page.waitForURL((u) => u.pathname !== "/profile", { timeout: 5000 }).catch(() => undefined);
    log.notes.push(`saving the welcome form went to ${here(page).pathname}`);
    // With no requested page, welcome goes to the account's home (the Application Hub at /dashboard).
    if (here(page).pathname !== "/dashboard") await page.getByRole("link", { name: "Application Hub" }).first().click();
    await page.waitForURL((u) => u.pathname === "/dashboard");
    await page.waitForLoadState("networkidle");
    log.shots.push(await shot(page, "a-dashboard"));
    const profile = await me(page);
    check(profile.status === 200 && profile.json.email === "alice@example.com", `me: ${JSON.stringify(profile)}`);
    check(profile.json.target_role === "Backend Engineer", `target_role=${profile.json.target_role}`);
  },

  async b(log) {
    await signIn("alice@example.com"); // alice exists even when b runs alone
    const page = await signIn("alice@example.com", "/dashboard");
    check(here(page).pathname === "/dashboard", `returning user landed on ${page.url()}`);
    check(!here(page).searchParams.has("welcome"), "returning user got welcome=1");
    log.shots.push(await shot(page, "b-returning-dashboard"));
    // next= straight on the login route as well.
    const other = await freshPage();
    await other.goto("/api/auth/google/login?next=/tech-search");
    await pickAccount(other, "alice@example.com");
    check(here(other).pathname === "/tech-search", `next=/tech-search landed on ${other.url()}`);
  },

  async c(log) {
    const admin = await signIn("admin@example.com");
    await admin.goto("/admin/users");
    const invite = admin.getByRole("button", { name: /invite|add user/i }).first();
    await invite.click();
    const dialog = admin.getByRole("dialog");
    await dialog.getByLabel("Name").fill("Bob Example");
    await dialog.getByLabel("Email").fill("bob@example.com");
    const password = dialog.getByLabel("Password");
    if (await password.count()) await password.fill("e2e-pass-0123456789");
    log.shots.push(await shot(admin, "c-admin-invite"));
    await dialog.getByRole("button", { name: /invite|add user|send/i }).last().click();
    await admin.waitForLoadState("networkidle");
    const bobId = await adminUserId(admin, "bob@example.com");
    check(bobId, "the invited account is not in the admin list");
    log.notes.push(`invited bob via the "${(await invite.innerText()).trim()}" button, id ${bobId}`);

    const bob = await signIn("bob@example.com");
    log.shots.push(await shot(bob, "c-bob-after-google"));
    const bobMe = await me(bob);
    check(bobMe.json?.id === bobId, `bob signed in as id ${bobMe.json?.id}, the invited account is ${bobId}`);
    check(sql("select count(*) from users where email = 'bob@example.com'") === "1", "a second bob account exists");
    log.notes.push(`linked account landed on ${here(bob).pathname}${here(bob).search}`);
  },

  async d(log) {
    const admin = await signIn("admin@example.com");
    const before = await me(admin);
    check(before.json?.is_admin === true, `admin@example.com is not admin after Google sign-in: ${before.json?.role}`);
    // An admin can't demote themselves, so make alice an admin and have her demote admin@example.com.
    const alice = await signIn("alice@example.com");
    const aliceId = (await me(alice)).json.id;
    const promote = await api(admin, "PATCH", `/api/admin/users/${aliceId}`, { is_admin: true });
    check(promote.status === 200, `promoting alice answered ${promote.status}`);
    const adminId = before.json.id;
    const demote = await api(alice, "PATCH", `/api/admin/users/${adminId}`, { is_admin: false });
    check(demote.status === 200, `demoting admin@example.com answered ${demote.status}`);

    const again = await signIn("admin@example.com");
    const after = await me(again);
    check(after.json?.is_admin === false, "admin@example.com was made admin again on re-login");
    await again.goto("/admin/users");
    log.shots.push(await shot(again, "d-demoted-admin-users"));
    // Put the roles back so the scenarios stay independent.
    await api(alice, "PATCH", `/api/admin/users/${adminId}`, { is_admin: true });
    await api(again, "PATCH", `/api/admin/users/${aliceId}`, { is_admin: false });
  },

  async e(log) {
    const page = await freshPage();
    await openPicker(page);
    await page.getByRole("button", { name: "Cancel" }).click();
    await page.waitForURL((u) => u.origin === WEB && u.pathname === "/login");
    log.notes.push(`cancelled: "${await expectLoginError(page, "cancelled", "cancel")}"`);
    log.shots.push(await shot(page, "e-cancelled"));
    await expectNoSession(page, "cancel");

    const unverified = await freshPage();
    await openPicker(unverified);
    await pickAccount(unverified, "unverified@example.com");
    log.notes.push(`unverified: "${await expectLoginError(unverified, "unverified_email", "unverified")}"`);
    log.shots.push(await shot(unverified, "e-unverified"));
    await expectNoSession(unverified, "unverified");
    check(sql("select count(*) from users where email = 'unverified@example.com'") === "0", "an unverified user row");
  },

  async f(log) {
    const page = await signIn("alice@example.com", "/dashboard");
    const old = await sessionCookie(page);
    const signOut = page.getByRole("button", { name: "Sign out" });
    if (!(await signOut.isVisible())) await page.getByRole("button", { name: "Open menu" }).click();
    await page.getByRole("button", { name: "Sign out" }).first().click();
    await page.waitForLoadState("networkidle");
    log.shots.push(await shot(page, "f-after-logout"));
    await expectNoSession(page, "after logout");
    await page.goBack();
    await page.waitForLoadState("networkidle");
    await page.reload();
    await page.waitForURL((u) => u.pathname === "/login" || u.pathname === "/");
    log.shots.push(await shot(page, "f-back-and-refresh"));
    // The old cookie must be dead on the server, not only deleted from this browser.
    const replay = await freshPage();
    await replay.context().addCookies([old]);
    await replay.goto("/");
    const status = (await me(replay)).status;
    check(status === 401, `the logged-out session cookie still works (me answered ${status})`);
  },

  async g(log) {
    const carol = await signIn("carol@example.com", "/dashboard");
    check((await me(carol)).status === 200, "carol has no session");
    const admin = await signIn("admin@example.com");
    const carolId = await adminUserId(admin, "carol@example.com");
    const off = await api(admin, "PATCH", `/api/admin/users/${carolId}`, { is_active: false });
    check(off.status === 200, `deactivating carol answered ${off.status}`);
    const next = await me(carol);
    check([401, 403].includes(next.status), `carol's open session still answered ${next.status}`);
    await carol.reload();
    await carol.waitForLoadState("networkidle");
    log.shots.push(await shot(carol, "g-deactivated-open-session"));
    check(here(carol).pathname !== "/dashboard", "the deactivated user still sees the dashboard after a refresh");
    const retry = await freshPage();
    await openPicker(retry);
    await pickAccount(retry, "carol@example.com");
    await expectLoginError(retry, "inactive", "inactive re-login");
    log.shots.push(await shot(retry, "g-inactive-login"));
    await expectNoSession(retry, "inactive re-login");
    await api(admin, "PATCH", `/api/admin/users/${carolId}`, { is_active: true });
  },

  async h(log) {
    await idp({ mode: "normal" });
    const fails = async (label, url, page) => {
      const target = page ?? (await freshPage());
      await target.goto(url);
      await target.waitForLoadState("networkidle");
      const at = here(target);
      check(at.pathname === "/login" && at.searchParams.get("error") === "failed", `${label}: ended at ${at.href}`);
      await expectNoSession(target, label);
      log.notes.push(`${label}: /login?error=failed, no session`);
      return target;
    };

    let page = await freshPage();
    await openPicker(page);
    const tampered = new URL(await callbackUrl(page, "alice@example.com"));
    tampered.searchParams.set("state", "tampered-state");
    log.shots.push(await shot(await fails("tampered state", tampered.href, page), "h-tampered-state"));

    // tp_oauth (the signed sign-in attempt) is scoped to /api/auth, so read it without a URL filter.
    const attemptCookie = async (p) => (await p.context().cookies()).find((c) => c.name === "tp_oauth");
    page = await freshPage();
    await openPicker(page);
    const attempt = await attemptCookie(page);
    check(attempt?.httpOnly, "no HttpOnly tp_oauth attempt cookie after starting sign-in");
    const used = await callbackUrl(page, "alice@example.com");
    await page.goto(used);
    check(await sessionCookie(page), "the genuine callback did not sign in");
    check(!(await attemptCookie(page)), "tp_oauth is still set after a finished sign-in");
    await fails("replayed code, attacker browser", used);
    await page.context().clearCookies();
    await fails("replayed code, same browser", used, page);
    // Even with the attempt cookie put back, the app refuses: each attempt's state is single-use, so the used code is
    // never even sent to the provider again.
    const tokenCalls = (await idp()).token.length;
    await page.context().addCookies([attempt]);
    await fails("replayed code with the attempt cookie restored", used, page);
    check((await idp()).token.length === tokenCalls, "the app sent a replayed attempt's code to the provider");

    // With a provider that would redeem the code twice, only the app's single-use state stops the replay.
    await idp({ mode: "allow_replay" });
    page = await freshPage();
    await openPicker(page);
    const replayAttempt = await attemptCookie(page);
    const replayable = await callbackUrl(page, "alice@example.com");
    await page.goto(replayable);
    check(await sessionCookie(page), "the genuine callback did not sign in (allow_replay)");
    await page.context().clearCookies({ name: COOKIE });
    await fails("replayed callback, provider allows code reuse", replayable, page);
    // With the attempt cookie restored too, the app's single-use state still refuses, even though this provider would
    // redeem the code again.
    await page.context().addCookies([replayAttempt]);
    await fails("replayed attempt cookie + callback, provider allows code reuse", replayable, page);

    for (const mode of ["wrong_aud", "wrong_iss", "bad_signature", "alg_none", "expired", "wrong_nonce"]) {
      await idp({ mode });
      page = await freshPage();
      await openPicker(page);
      await page.goto(await callbackUrl(page, "alice@example.com"));
      await page.waitForLoadState("networkidle");
      const at = here(page);
      check(at.pathname === "/login" && at.searchParams.get("error") === "failed", `${mode}: ended at ${at.href}`);
      await expectNoSession(page, mode);
      if (mode === "bad_signature") log.shots.push(await shot(page, "h-bad-signature"));
      log.notes.push(`${mode}: /login?error=failed, no session`);
    }
    await idp({ mode: "normal" });

    await fails("callback without a code", "/api/auth/google/callback?state=whatever");
    for (const next of [`${EVIL}/x`, "//evil.example/x", "/\\evil.example/x"]) {
      const victim = await freshPage();
      await victim.goto(`/api/auth/google/login?next=${encodeURIComponent(next)}`);
      await pickAccount(victim, "alice@example.com");
      check(here(victim).origin === WEB, `next=${next} sent the user to ${victim.url()}`);
      log.notes.push(`next=${next}: stayed on ${here(victim).pathname}`);
    }
  },

  async i(log) {
    const page = await signIn("alice@example.com", "/dashboard");
    const request = page.context().request;
    const name = (await me(page)).json.name;
    const evil = await request.put("/api/auth/me", { headers: { Origin: EVIL }, data: { name: "Hacked Name" } });
    check(evil.status() === 403, `PUT /api/auth/me from ${EVIL} answered ${evil.status()}`);
    check((await me(page)).json.name === name, "the cross-origin PUT changed the name");
    const evilLogout = await request.post("/api/auth/logout", { headers: { Origin: EVIL } });
    check(evilLogout.status() === 403, `POST /api/auth/logout from ${EVIL} answered ${evilLogout.status()}`);
    check((await me(page)).status === 200, "a cross-origin logout ended the session");
    const nullOrigin = await request.put("/api/auth/me", { headers: { Origin: "null" }, data: { name: "Hacked" } });
    check(nullOrigin.status() === 403, `PUT with Origin: null answered ${nullOrigin.status()}`);
    const same = await api(page, "PUT", "/api/auth/me", { name, target_role: "Backend Engineer" });
    check(same.status === 200, `the same PUT from the app's own origin answered ${same.status}`);
    const noOrigin = await request.put("/api/auth/me", { data: { name } });
    log.notes.push(`PUT with the cookie and no Origin header answered ${noOrigin.status()}`);
    const dev = await request.post("/api/auth/dev/login", { data: { email: "x@example.com", name: "X" } });
    check([403, 404].includes(dev.status()), `dev login with DEV_LOGIN=false answered ${dev.status()}`);
    const providers = await request.get("/api/auth/providers");
    log.notes.push(`/api/auth/providers: ${JSON.stringify(await providers.json())}`);
  },
};

const ORDER = ["a", "b", "c", "g", "d", "e", "f", "h", "i"];
const TITLES = {
  a: "new user: Google -> /profile?welcome=1 -> dashboard; HttpOnly cookie, no token in storage",
  b: "returning user lands on next",
  c: "admin invite, then Google sign-in links to the same account",
  d: "ADMIN_EMAILS admin on first login; demoted stays demoted on re-login",
  e: "cancel and unverified email show errors, no session",
  f: "logout ends the session (back, refresh, old cookie)",
  g: "deactivated user's open session gets 401/403",
  h: "tampered state, replayed code, wrong aud/iss, bad signature, alg none, expired, nonce, open redirect",
  i: "CSRF: cross-origin unsafe requests get 403",
};

browser = await chromium.launch({ headless: process.env.E2E_HEADED !== "1" });
const results = [];
for (const id of ORDER.filter((s) => !ONLY.length || ONLY.includes(s))) {
  const log = { shots: [], notes: [] };
  const started = Date.now();
  try {
    await scenarios[id](log);
    results.push({ id, title: TITLES[id], result: "PASS", ...log });
  } catch (error) {
    const page = contexts.at(-1)?.pages().at(-1);
    if (page) log.shots.push(await shot(page, `${id}-FAILED`).catch(() => "(no screenshot)"));
    results.push({ id, title: TITLES[id], result: "FAIL", error: String(error.message ?? error), url: page?.url(), ...log });
  } finally {
    await Promise.all(contexts.splice(0).map((c) => c.close().catch(() => undefined)));
    await idp({ mode: "normal" }).catch(() => undefined);
  }
  const r = results.at(-1);
  console.log(`${r.result}  (${id}) ${r.title}  [${((Date.now() - started) / 1000).toFixed(1)}s]`);
  if (r.error) console.log(`      ${r.error}\n      at ${r.url}`);
  for (const note of r.notes) console.log(`      - ${note}`);
}
await browser.close();
writeFileSync(path.join(OUT, "results.json"), JSON.stringify(results, null, 2));
const failed = results.filter((r) => r.result === "FAIL").length;
console.log(`\n${results.length - failed}/${results.length} scenarios passed. Screenshots and results.json in ${OUT}`);
process.exit(failed ? 1 : 0);

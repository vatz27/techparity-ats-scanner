import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { LoginView, devLanding, initialSide, landingFor, requestedNext, signInErrorMessage, type LoginViewProps } from "./Login";
import type { AuthProviders } from "@/lib/types";

const google = { id: "google", name: "Google", login_url: "/api/auth/google/login" };
const ready = (data: Partial<AuthProviders> = {}): LoginViewProps["providers"] => ({
  status: "ready",
  data: { providers: [google], dev_login: false, ...data },
});

// Markup with apostrophes unescaped, so assertions read like the page.
const view = (props: Partial<LoginViewProps> = {}) =>
  renderToStaticMarkup(
    <LoginView providers={ready()} error={null} next="/dashboard" onRetry={() => undefined} onDevSignIn={async () => undefined} {...props} />,
  ).replace(/&#x27;/g, "'");

describe("Login", () => {
  it("offers a white Continue with Google button with the G mark, and no password field", () => {
    const html = view();
    expect(html).toMatch(/<button type="button"[^>]*bg-white[^>]*>.*Continue with Google<\/button>/);
    expect(html).toContain('fill="#4285F4"');
    expect(html).not.toMatch(/password/i);
    expect(html).not.toContain("<form");
  });

  it("lists any other provider generically", () => {
    const html = view({ providers: ready({ providers: [google, { id: "github", name: "GitHub", login_url: "/api/auth/github/login" }] }) });
    expect(html).toContain("Continue with Google");
    expect(html).toContain("Continue with GitHub");
  });

  it("maps each ?error= code to a friendly message in an alert", () => {
    expect(signInErrorMessage("cancelled")).toMatch(/cancelled/);
    expect(signInErrorMessage("unverified_email")).toMatch(/isn't verified/);
    expect(signInErrorMessage("inactive")).toMatch(/inactive.*administrator/);
    expect(signInErrorMessage("not_configured")).toMatch(/isn't configured/);
    expect(signInErrorMessage("failed")).toBe("Sign-in didn't complete. Please try again.");
    expect(signInErrorMessage("something_new")).toBe(signInErrorMessage("failed"));
    expect(signInErrorMessage(null)).toBeNull();

    const html = view({ error: "inactive" });
    expect(html).toContain('role="alert"');
    expect(html).toContain("This account is inactive. Ask an administrator to reactivate it.");
    expect(view()).not.toContain('role="alert"');
  });

  it("explains that sign-in isn't configured when there are no providers", () => {
    const html = view({ providers: ready({ providers: [] }) });
    expect(html).toContain("Sign-in isn't set up yet");
    expect(html).not.toContain("Continue with");
  });

  it("shows the dev login form only when the API allows it", () => {
    expect(view()).not.toContain("Dev login (local only)");
    expect(view()).not.toContain("Dev sign in");

    const html = view({ providers: ready({ dev_login: true }) });
    expect(html).toContain("Dev login (local only)");
    expect(html).toMatch(/<label[^>]*for="dev-email"[^>]*>Email<\/label>/);
    expect(html).toMatch(/<label[^>]*for="dev-name"[^>]*>Name<\/label>/);
    expect(html).toMatch(/<button type="submit"[^>]*>Dev sign in<\/button>/);
    expect(html).toContain("Continue with Google");
  });

  it("still offers the dev login when no provider is configured", () => {
    const html = view({ providers: ready({ providers: [], dev_login: true }) });
    expect(html).toContain("Sign-in isn't set up yet");
    expect(html).toContain("Dev sign in");
  });

  it("shows a placeholder while loading and a retry when the API can't be reached", () => {
    expect(view({ providers: { status: "loading" } })).toContain('aria-label="Loading sign-in options"');
    const html = view({ providers: { status: "error", message: "Can't reach the server. Check that the API is running" } });
    expect(html).toContain("Can't reach the server");
    expect(html).toContain("Try again");
    expect(html).not.toContain("Dev sign in");
  });
});

describe("job seeker or employer", () => {
  it("asks before the provider, starting on the side of the page the visitor was heading to", () => {
    const seeker = view({ next: "/audits/new" });
    expect(seeker).toContain("I'm looking for a job");
    expect(seeker).toContain("I'm hiring");
    expect(seeker.indexOf("I'm hiring")).toBeLessThan(seeker.indexOf("Continue with Google"));
    expect(seeker).toMatch(/aria-checked="true"[^>]*>.*?I'm looking for a job/);
    expect(view({ next: "/hiring" })).toMatch(/aria-checked="true"[^>]*>.*?I'm hiring/);
  });

  it("starts on the page's side, else job seeker", () => {
    expect(initialSide("/hiring/jobs/2")).toBe("employer");
    expect(initialSide("/hire/candidates?x=1")).toBe("employer");
    expect(initialSide("/resumes/new")).toBe("seeker");
    expect(initialSide("")).toBe("seeker");
  });

  it("lands on the asked-for page of that side; an employer with none goes to the Hiring pages", () => {
    expect(landingFor("employer", "")).toBe("/hiring");
    expect(landingFor("seeker", "")).toBe("");
    expect(landingFor("employer", "/hire/candidates")).toBe("/hire/candidates");
    expect(landingFor("seeker", "/audits/new")).toBe("/audits/new");
    expect(landingFor("employer", "/profile")).toBe("/profile");
  });

  it("drops an asked-for page of the other side", () => {
    expect(landingFor("seeker", "/hiring")).toBe("");
    expect(landingFor("employer", "/audits/new")).toBe("/hiring");
  });
});

describe("requestedNext", () => {
  it("keeps a same-site page and is empty otherwise, so the account's own home is used (not /dashboard)", () => {
    expect(requestedNext("/hire/candidates")).toBe("/hire/candidates");
    expect(requestedNext(null)).toBe("");
    expect(requestedNext(undefined)).toBe("");
    expect(requestedNext("//evil.com")).toBe("");
    expect(requestedNext("/login")).toBe("");
  });

  it("sends a new dev-login account to the welcome step, carrying the page it asked for", () => {
    expect(devLanding(true, "", "/dashboard")).toBe("/profile?welcome=1");
    expect(devLanding(true, "/triage?x=1", "/dashboard")).toBe("/profile?welcome=1&next=%2Ftriage%3Fx%3D1");
    expect(devLanding(false, "/triage", "/dashboard")).toBe("/triage");
    expect(devLanding(false, "", "/hiring")).toBe("/hiring");
  });
});

import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { WelcomeCard, profileForm, profilePayload, profileProblem } from "./Profile";
import type { User } from "@/lib/types";

const user = {
  id: 4,
  name: "Asha Rao",
  email: "asha@example.com",
  role: "user",
  target_role: null,
  phone_country_code: null,
  phone: null,
  avatar_url: "https://lh3.googleusercontent.com/a/photo",
} as User;

const welcome = (u: User = user) =>
  renderToStaticMarkup(<WelcomeCard user={u} saving={false} onSave={() => undefined} onSkip={() => undefined} />);

describe("Profile welcome", () => {
  it("greets the new account by first name with the Google name pre-filled", () => {
    const html = welcome();
    expect(html).toContain("Welcome, Asha</h2>");
    expect(html).toMatch(/id="w-name"[^>]*value="Asha Rao"/);
    expect(html).toContain('id="w-role"');
    expect(html).toContain("Contact number");
    expect(html).toContain("Save and start my first audit");
    expect(html).toContain("Skip for now");
  });

  it("shows the email read-only, managed by Google", () => {
    const html = welcome();
    expect(html).toMatch(/<input[^>]*id="w-email"[^>]*readonly=""[^>]*value="asha@example.com"/);
    expect(html).toContain("Managed by Google");
  });

  it("shows the Google photo without a referrer, or initials when there is none", () => {
    expect(welcome()).toMatch(/<img[^>]*src="https:\/\/lh3.googleusercontent.com\/a\/photo"[^>]*referrerPolicy="no-referrer"/i);
    const html = welcome({ ...user, avatar_url: null });
    expect(html).not.toContain("<img");
    expect(html).toContain(">AR</span>");
  });
});

describe("profile payload", () => {
  it("sends blanks as null and a country code only with a number", () => {
    const form = { ...profileForm(user, "+91"), name: " Asha Rao ", target_role: "  " };
    expect(profilePayload(form)).toEqual({ name: "Asha Rao", target_role: null, phone_country_code: null, phone: null });
    expect(profilePayload({ ...form, target_role: "SRE", phone: "98765 43210" })).toEqual({
      name: "Asha Rao",
      target_role: "SRE",
      phone_country_code: "+91",
      phone: "98765 43210",
    });
    expect(profilePayload(form)).not.toHaveProperty("email");
  });

  it("asks for a name and for a country code with a number", () => {
    const form = profileForm(user);
    expect(profileProblem(form)).toBeNull();
    expect(profileProblem({ ...form, name: "A" })).toBe("Enter your full name");
    expect(profileProblem({ ...form, phone: "98765", phone_country_code: "" })).toMatch(/country code/);
  });
});

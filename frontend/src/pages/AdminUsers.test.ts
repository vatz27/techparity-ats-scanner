import { describe, expect, it } from "vitest";

import { NEW_USER, editPayload, filterUsers, invitePayload, userFormProblem } from "./AdminUsers";
import type { AdminUser } from "@/lib/types";

const existing = {
  id: 9,
  name: "Sarah Chen",
  email: "sarah@cyber.io",
  target_role: null,
  phone_country_code: null,
  phone: null,
  is_active: true,
  is_admin: false,
  is_member: false,
  expiry_date: null,
} as AdminUser;

describe("invite by email", () => {
  it("sends the email and access fields, never a password, and leaves a blank name to Google", () => {
    const payload = invitePayload({ ...NEW_USER, email: " new.hire@example.com " });
    expect(payload).toEqual({
      email: "new.hire@example.com",
      target_role: null,
      phone_country_code: null,
      phone: null,
      is_active: true,
      is_admin: false,
      is_member: false,
      is_recruiter: false,
      is_job_seeker: true,
    });
    expect(payload).not.toHaveProperty("password");
    expect(payload).not.toHaveProperty("name");
    expect(payload).not.toHaveProperty("expiry_date");
  });

  it("includes a typed name and a chosen expiry", () => {
    const payload = invitePayload({ ...NEW_USER, email: "a@b.io", name: "Ana", expiry: "2026-12-31" });
    expect(payload.name).toBe("Ana");
    expect(payload.expiry_date).toMatch(/^2026-12-3[01]T/);
  });

  it("needs a valid email, but no name", () => {
    expect(userFormProblem({ ...NEW_USER, email: "" }, true)).toBe("Enter the email they sign in to Google with");
    expect(userFormProblem({ ...NEW_USER, email: "a@b.io" }, true)).toBeNull();
  });
});

describe("editing a user", () => {
  const form = { ...NEW_USER, name: "Sarah Chen", email: "sarah@cyber.io", phone_country_code: "" };

  it("leaves the email out unless it changed, so a Google-linked account isn't refused", () => {
    expect(editPayload(form, existing)).not.toHaveProperty("email");
    expect(editPayload({ ...form, email: "sarah@new.io" }, existing).email).toBe("sarah@new.io");
  });

  it("sends the expiry only when it changed, and null when cleared", () => {
    expect(editPayload(form, existing)).not.toHaveProperty("expiry_date");
    expect(editPayload(form, { ...existing, expiry_date: "2026-12-31T18:29:59Z" }).expiry_date).toBeNull();
  });

  it("still needs a name", () => {
    expect(userFormProblem({ ...form, name: "" }, false)).toBe("Enter their name");
  });
});

describe("filtering the accounts table", () => {
  const trial = { ...existing, access: "trial" } as AdminUser;
  const admin = { ...existing, id: 1, name: "Alex Admin", email: "alex@example.com", is_admin: true, access: "admin" } as AdminUser;

  it("matches the status and the name or email", () => {
    expect(filterUsers([trial, admin], "", "")).toHaveLength(2);
    expect(filterUsers([trial, admin], "admin", "")).toEqual([admin]);
    expect(filterUsers([trial, admin], "", " CYBER ")).toEqual([trial]);
    expect(filterUsers([trial, admin], "member", "")).toEqual([]);
  });

  it("puts accounts waiting for employer approval first", () => {
    const waiting = { ...existing, id: 11, employer_request_pending: true } as AdminUser;
    expect(filterUsers([existing as AdminUser, waiting], "", "")[0]).toBe(waiting);
  });
});

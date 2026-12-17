import { describe, expect, it } from "vitest";

import { dateInputValue, daysLeft, endOfDayIso, initials, money, phoneText } from "./account";

describe("account helpers", () => {
  const now = new Date("2026-11-27T10:00:00Z");

  it("counts whole days left in the trial", () => {
    expect(daysLeft({ expiry_date: "2026-12-04T10:00:00Z" }, now)).toBe(6);
    expect(daysLeft({ expiry_date: "2026-11-27T20:00:00Z" }, now)).toBe(0);
    expect(daysLeft({ expiry_date: "2026-11-26T10:00:00Z" }, now)).toBeLessThan(0);
    expect(daysLeft({ expiry_date: null }, now)).toBeNull();
  });

  it("formats a contact number with its country code", () => {
    expect(phoneText({ phone_country_code: "+91", phone: "98765 43210" })).toBe("+91 98765 43210");
    expect(phoneText({ phone_country_code: null, phone: null })).toBeNull();
  });

  it("round-trips a date input through the end of that day", () => {
    const iso = endOfDayIso("2026-12-31");
    expect(dateInputValue(iso)).toBe("2026-12-31");
    expect(new Date(iso).getHours()).toBe(23);
  });

  it("formats prices and survives an unknown currency", () => {
    expect(money(9, "USD")).toMatch(/9/);
    expect(money(9, "ZZZ")).toMatch(/9/);
  });
});

describe("initials", () => {
  it("takes the first and last name's initials, or the email's first letter", () => {
    expect(initials("Alex Mercer")).toBe("AM");
    expect(initials("  asha  devi rao ")).toBe("AR");
    expect(initials("sarah")).toBe("S");
    expect(initials("", "j.doe@enterprise.com")).toBe("J");
    expect(initials(null)).toBe("?");
  });
});

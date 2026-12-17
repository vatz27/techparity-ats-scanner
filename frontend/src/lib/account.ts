// Account display helpers: access status, trial days left, contact numbers and prices.

import type { Access, User } from "./types";

/** Common country calling codes, most likely first; the select also accepts any code already on an account. */
export const COUNTRY_CODES: { code: string; label: string }[] = [
  { code: "+91", label: "India (+91)" },
  { code: "+1", label: "USA / Canada (+1)" },
  { code: "+44", label: "United Kingdom (+44)" },
  { code: "+65", label: "Singapore (+65)" },
  { code: "+971", label: "UAE (+971)" },
  { code: "+61", label: "Australia (+61)" },
  { code: "+49", label: "Germany (+49)" },
  { code: "+33", label: "France (+33)" },
  { code: "+31", label: "Netherlands (+31)" },
  { code: "+353", label: "Ireland (+353)" },
  { code: "+60", label: "Malaysia (+60)" },
  { code: "+966", label: "Saudi Arabia (+966)" },
  { code: "+974", label: "Qatar (+974)" },
  { code: "+94", label: "Sri Lanka (+94)" },
  { code: "+64", label: "New Zealand (+64)" },
  { code: "+81", label: "Japan (+81)" },
  { code: "+86", label: "China (+86)" },
  { code: "+27", label: "South Africa (+27)" },
];

export const ACCESS_LABEL: Record<Access, string> = {
  admin: "Administrator",
  member: "Member",
  trial: "Free trial",
  expired: "Trial ended",
};

export const ACCESS_TONE: Record<Access, "indigo" | "good" | "cyan" | "poor"> = {
  admin: "indigo",
  member: "good",
  trial: "cyan",
  expired: "poor",
};

/** Whole days until the trial ends (0 on the last day, negative once it has ended), or null without an end date. */
export function daysLeft(user: Pick<User, "expiry_date">, now = new Date()): number | null {
  if (!user.expiry_date) return null;
  return Math.ceil((new Date(user.expiry_date).getTime() - now.getTime()) / 86_400_000) - 1;
}

export function phoneText(user: Pick<User, "phone" | "phone_country_code">): string | null {
  return user.phone ? `${user.phone_country_code ?? ""} ${user.phone}`.trim() : null;
}

export function money(amount: number, currency: string): string {
  try {
    return new Intl.NumberFormat(undefined, { style: "currency", currency, maximumFractionDigits: amount % 1 ? 2 : 0 }).format(amount);
  } catch {
    return `${currency} ${amount}`;
  }
}

/** yyyy-mm-dd for an <input type="date">, in local time. */
export function dateInputValue(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** The end of the chosen local day, as ISO, so an expiry date means "through that whole day". */
export function endOfDayIso(date: string): string {
  const [y, m, d] = date.split("-").map(Number);
  return new Date(y!, m! - 1, d!, 23, 59, 59).toISOString();
}

/** Up to two initials for an avatar fallback: "Alex Mercer" -> "AM", "sarah" -> "S", an email -> its first letter. */
export function initials(name: string | null | undefined, email = ""): string {
  const words = (name ?? "").trim().split(/\s+/).filter(Boolean);
  const letters = words.length > 1 ? [words[0]!, words[words.length - 1]!] : words.slice(0, 1);
  const text = letters.map((w) => w[0]!.toUpperCase()).join("");
  return text || email.trim().charAt(0).toUpperCase() || "?";
}

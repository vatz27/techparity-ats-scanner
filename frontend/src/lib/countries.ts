/** Countries for the job searches, and the user's own country as their first choice. Pure functions, easy to test. */
import { COUNTRIES } from "./hiring";

/** The countries employers post jobs in (Hiring Hub's list) and the live job boards know, without "Remote". */
export const JOB_COUNTRIES: string[] = COUNTRIES.filter((c) => !c.startsWith("Remote"));

/** Most users are in India: the country when nothing else says otherwise. */
export const DEFAULT_COUNTRY = "India";

const DIAL_CODES: Record<string, string> = {
  "+91": "India",
  "+1": "United States",
  "+44": "United Kingdom",
  "+65": "Singapore",
  "+971": "United Arab Emirates",
  "+61": "Australia",
  "+49": "Germany",
  "+33": "France",
  "+31": "Netherlands",
  "+353": "Ireland",
  "+60": "Malaysia",
  "+966": "Saudi Arabia",
  "+974": "Qatar",
  "+64": "New Zealand",
  "+81": "Japan",
  "+63": "Philippines",
  "+41": "Switzerland",
};

const INDIAN_CITIES = /\b(bengaluru|bangalore|chennai|mumbai|delhi|new delhi|gurgaon|gurugram|noida|hyderabad|pune|kolkata|ahmedabad|kochi|coimbatore|india)\b/;

/** The job country a phone's calling code belongs to ("+91" -> India), or null when it isn't one we search. */
export function countryFromDialCode(code: string | null | undefined): string | null {
  return DIAL_CODES[(code ?? "").replace(/\s+/g, "")] ?? null;
}

/** The job country a place names ("Chennai, Tamil Nadu" -> India), or null when it names none. */
export function countryFromPlace(place: string | null | undefined): string | null {
  const p = (place ?? "").toLowerCase();
  if (!p.trim()) return null;
  if (INDIAN_CITIES.test(p)) return "India";
  return JOB_COUNTRIES.find((c) => p.includes(c.toLowerCase())) ?? null;
}

/** The user's own country, the first choice in a job search: the place given (a resume's location), else their
 * phone's country, else India. */
export function homeCountry(user: { phone_country_code: string | null } | null | undefined, place = ""): string {
  return countryFromPlace(place) ?? countryFromDialCode(user?.phone_country_code) ?? DEFAULT_COUNTRY;
}

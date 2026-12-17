import { describe, expect, it } from "vitest";

import { JOB_COUNTRIES, countryFromDialCode, countryFromPlace, homeCountry } from "./countries";

describe("job countries", () => {
  it("lists real countries only, India first", () => {
    expect(JOB_COUNTRIES[0]).toBe("India");
    expect(JOB_COUNTRIES.some((c) => c.startsWith("Remote"))).toBe(false);
  });

  it("knows a country from a phone code", () => {
    expect(countryFromDialCode("+91")).toBe("India");
    expect(countryFromDialCode(" +65")).toBe("Singapore");
    expect(countryFromDialCode("+44")).toBe("United Kingdom");
    expect(countryFromDialCode("+94")).toBeNull(); // Sri Lanka: no job country for it
    expect(countryFromDialCode(null)).toBeNull();
  });

  it("knows a country from a place", () => {
    expect(countryFromPlace("Bangalore, Karnataka")).toBe("India");
    expect(countryFromPlace("London, United Kingdom")).toBe("United Kingdom");
    expect(countryFromPlace("Singapore")).toBe("Singapore");
    expect(countryFromPlace("Atlantis")).toBeNull();
    expect(countryFromPlace("")).toBeNull();
  });

  it("starts from the place, then the phone, then India", () => {
    expect(homeCountry({ phone_country_code: "+65" }, "Pune")).toBe("India");
    expect(homeCountry({ phone_country_code: "+65" }, "")).toBe("Singapore");
    expect(homeCountry({ phone_country_code: "+971" })).toBe("United Arab Emirates");
    expect(homeCountry({ phone_country_code: null })).toBe("India");
    expect(homeCountry({ phone_country_code: "+94" }, "Atlantis")).toBe("India");
    expect(homeCountry(null)).toBe("India");
  });
});

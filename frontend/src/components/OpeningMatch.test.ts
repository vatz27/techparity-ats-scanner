import { describe, expect, it } from "vitest";

import { APPLICATION_STATUS_TONE, matchTone } from "./OpeningMatch";

describe("OpeningMatch tones", () => {
  it("marks closed and expired jobs apart from open ones", () => {
    expect(APPLICATION_STATUS_TONE).toEqual({ Open: "success", Closed: "neutral", Expired: "warning" });
  });
  it("colours the match by its band", () => {
    expect([matchTone(80), matchTone(65), matchTone(45), matchTone(44)]).toEqual(["success", "primary", "warning", "neutral"]);
  });
});

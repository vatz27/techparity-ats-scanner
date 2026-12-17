import { describe, expect, it } from "vitest";

import { pageList } from "./page";

describe("pageList", () => {
  it("lists every page when there are few", () => {
    expect(pageList(1, 1)).toEqual([1]);
    expect(pageList(3, 7)).toEqual([1, 2, 3, 4, 5, 6, 7]);
  });
  it("keeps the first, last and a window around the current page", () => {
    expect(pageList(1, 21)).toEqual([1, 2, 3, 4, 5, null, 21]);
    expect(pageList(10, 21)).toEqual([1, null, 9, 10, 11, null, 21]);
    expect(pageList(21, 21)).toEqual([1, null, 17, 18, 19, 20, 21]);
  });
});

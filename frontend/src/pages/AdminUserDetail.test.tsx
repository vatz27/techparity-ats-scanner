import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import { ApiError } from "@/lib/api";

import { loadProblem, UserLoadFailed } from "./AdminUserDetail";

describe("AdminUserDetail for an unknown id", () => {
  it("says the user doesn't exist on a 404, and passes other errors through", () => {
    expect(loadProblem(new ApiError(404, "Not found"))).toMatch(/no user with this id/);
    expect(loadProblem(new ApiError(500, "Database unavailable"))).toBe("Database unavailable");
  });

  it("shows an error state with a link back, not an endless skeleton", () => {
    const html = renderToStaticMarkup(
      <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <UserLoadFailed message="There's no user with this id." />
      </MemoryRouter>,
    );
    expect(html).toMatch(/<h1[^>]*>User not found<\/h1>/);
    expect(html).toContain('href="/admin/users"');
    expect(html).not.toContain("animate-pulse");
  });
});

import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";

vi.mock("./api", () => ({
  api: { get: vi.fn(), post: vi.fn() },
  friendlyError: () => "request failed",
  setAccessToken: vi.fn(),
  clearAccessToken: vi.fn(),
  refreshWebSession: vi.fn(() => new Promise(() => {})),
}));

import { api, refreshWebSession } from "./api";

describe("lazy route loading", () => {
  beforeEach(() => {
    sessionStorage.clear();
    window.history.replaceState({}, "", "/login");
    vi.clearAllMocks();
    refreshWebSession.mockImplementation(() => new Promise(() => {}));
  });

  it("loads the login route without changing the session restoration flow", async () => {
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
    expect(refreshWebSession).toHaveBeenCalledTimes(1);
  });

  it("loads the protected student questionnaire from the stored profile", async () => {
    sessionStorage.setItem("mindful_user", JSON.stringify({ role: "student", email: "student@example.com" }));
    window.history.replaceState({}, "", "/student/survey");
    api.get.mockResolvedValue({ data: { purposes: { journal_lifestyle: { granted: false } } } });

    render(<App />);

    expect(await screen.findByRole("group", { name: "1. Little interest or pleasure in doing things" })).toBeInTheDocument();
    expect(api.get).toHaveBeenCalledWith("/consent");
    expect(refreshWebSession).toHaveBeenCalledTimes(1);
  });
});

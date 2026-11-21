import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "./AuthContext";

vi.mock("./api", () => ({
  api: { get: vi.fn(), post: vi.fn(), put: vi.fn(), patch: vi.fn(), delete: vi.fn() },
  friendlyError: (error) => String(error),
  setAccessToken: vi.fn(),
  clearAccessToken: vi.fn(),
  refreshWebSession: vi.fn(),
}));

import { api, refreshWebSession } from "./api";
import { GuardianDashboard } from "./GuardianDashboard";
import { Planner } from "./Planner";

const denied = { purposes: {
  wellbeing_assessments: { granted: false }, device_usage: { granted: false },
  journal_lifestyle: { granted: false }, cloud_companion: { granted: false },
} };

describe("web purpose gates", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    refreshWebSession.mockResolvedValue({ role: "student", email: "student@example.com", access_token: "restored-token" });
    sessionStorage.setItem("mindful_user", JSON.stringify({ role: "student", email: "student@example.com" }));
    sessionStorage.setItem("mindful_token", "test-token");
    api.get.mockImplementation((path) => {
      if (path === "/consent") return Promise.resolve({ data: denied });
      if (path === "/me/privacy") return Promise.resolve({ data: { consent_active: false, stored_data: [] } });
      if (path === "/me/journal/deletion-index") return Promise.resolve({ data: [] });
      if (path === "/me/planner/deletion-index") return Promise.resolve({ data: { tasks: [], distractions: [], focus_sessions: [], goals: [] } });
      return Promise.reject(new Error(`Unexpected protected read: ${path}`));
    });
  });

  it("does not load protected dashboard resources or transmit Companion/journal/focus payloads while off", async () => {
    render(<MemoryRouter><AuthProvider><GuardianDashboard /></AuthProvider></MemoryRouter>);
    const companion = await screen.findByRole("button", { name: "Ask for ideas" });
    expect(companion).toBeDisabled();
    expect(screen.getByRole("button", { name: "Save entry" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Save preferences" })).toBeDisabled();
    fireEvent.submit(screen.getByLabelText("Ask the wellbeing assistant").closest("form"));
    fireEvent.submit(screen.getByLabelText("Private journal entry").closest("form"));
    await waitFor(() => expect(api.post).not.toHaveBeenCalled());
    expect(api.get).not.toHaveBeenCalledWith("/me/journal");
    expect(api.get).not.toHaveBeenCalledWith("/me/guardian/focus-sessions");
    expect(api.get).not.toHaveBeenCalledWith("/me/goals");
    expect(api.get).not.toHaveBeenCalledWith("/me/guardian/settings");
  });

  it("does not fetch or send planner data while journal and lifestyle consent is off", async () => {
    render(<MemoryRouter><AuthProvider><Planner /></AuthProvider></MemoryRouter>);
    expect(await screen.findByText(/Planner cloud features are disabled/)).toBeInTheDocument();
    expect(api.get).not.toHaveBeenCalledWith("/me/planner/tasks");
    expect(api.get).not.toHaveBeenCalledWith("/me/planner/preferences");
    expect(api.get).not.toHaveBeenCalledWith("/me/planner/distractions");
    expect(api.post).not.toHaveBeenCalled();
    expect(api.put).not.toHaveBeenCalled();
    expect(screen.queryByLabelText("Task title")).not.toBeInTheDocument();
    expect(api.post).not.toHaveBeenCalled();
  });
});

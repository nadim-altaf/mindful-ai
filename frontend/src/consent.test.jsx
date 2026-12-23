import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AuthProvider } from "./AuthContext";

vi.mock("./api", () => ({
  api: { get: vi.fn(), put: vi.fn() },
  friendlyError: (error) => String(error),
  setAccessToken: vi.fn(),
  clearAccessToken: vi.fn(),
  refreshWebSession: vi.fn(),
}));

import { api, refreshWebSession } from "./api";
import { Consent } from "./pages";

describe("purpose-specific consent settings", () => {
  beforeEach(() => {
    sessionStorage.setItem("mindful_user", JSON.stringify({ role: "student", email: "student@example.com" }));
    sessionStorage.setItem("mindful_token", "test-token");
    vi.clearAllMocks();
    refreshWebSession.mockResolvedValue({ role: "student", email: "student@example.com", access_token: "restored-token" });
  });

  it("loads saved purposes before editing and preserves unrelated choices", async () => {
    api.get.mockResolvedValue({ data: { purposes: {
      wellbeing_assessments: { granted: true },
      device_usage: { granted: false },
      journal_lifestyle: { granted: true },
      cloud_companion: { granted: false },
    } } });
    api.put.mockResolvedValue({ data: {} });
    render(<MemoryRouter initialEntries={["/consent"]}><AuthProvider><Consent /></AuthProvider></MemoryRouter>);

    const toggles = await screen.findAllByRole("checkbox");
    expect(screen.getByRole("link", { name: "Manage stored data or request deletion" }))
      .toHaveAttribute("href", "/student/focus#data-deletion");
    expect(toggles.map((toggle) => toggle.checked)).toEqual([true, false, true, false]);
    fireEvent.click(toggles[1]);
    fireEvent.click(screen.getByRole("button", { name: "Save choices" }));

    await waitFor(() => expect(api.put).toHaveBeenCalledWith("/consent", { purposes: {
      wellbeing_assessments: true,
      device_usage: true,
      journal_lifestyle: true,
      cloud_companion: false,
    } }));
  });
});

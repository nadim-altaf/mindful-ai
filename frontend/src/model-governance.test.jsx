import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "./AuthContext";

vi.mock("./api", () => ({
  api: { get: vi.fn() },
  friendlyError: (error) => String(error),
  setAccessToken: vi.fn(),
  clearAccessToken: vi.fn(),
  refreshWebSession: vi.fn(),
}));

import { api, refreshWebSession } from "./api";
import { StudentSummary } from "./pages";

describe("model governance language", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    sessionStorage.setItem("mindful_user", JSON.stringify({ role: "student", email: "student@example.com" }));
    sessionStorage.setItem("mindful_token", "test-token");
    refreshWebSession.mockResolvedValue({ role: "student", email: "student@example.com", access_token: "restored-token" });
    api.get.mockImplementation((path) => {
      if (path === "/me/summary") return Promise.resolve({ data: {
        prediction_availability: { status: "provenance_unverified", individualized_predictions_allowed: false },
        latest_prediction: null,
        previous_prediction: null,
        latest_self_reported_screening: { phq9_total: 7, gad7_total: 5, submitted_at: "2026-01-01T00:00:00Z" },
        changes: { message: "No comparison yet.", available: false, reported_inputs: [], risk_indicators: [] },
      } });
      if (path === "/me/intelligence") return Promise.resolve({ data: { available: false, patterns: [], suggestions: [], limitations: [] } });
      return Promise.reject(new Error(`Unexpected request ${path}`));
    });
  });

  it("labels questionnaire totals as self-reported and never presents them as model predictions", async () => {
    render(<MemoryRouter><AuthProvider><StudentSummary /></AuthProvider></MemoryRouter>);
    expect(await screen.findByText("Your self-reported screening scores")).toBeInTheDocument();
    expect(screen.getByText("PHQ-9 self-reported total")).toBeInTheDocument();
    expect(screen.getByText("GAD-7 self-reported total")).toBeInTheDocument();
    expect(screen.getByText(/not an ML-generated prediction, diagnosis, or clinical conclusion/i)).toBeInTheDocument();
    expect(screen.getByText(/lack verified provenance and governance approval/i)).toBeInTheDocument();
    expect(screen.queryByText(/Why the model/i)).not.toBeInTheDocument();
  });
});

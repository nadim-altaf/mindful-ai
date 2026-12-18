import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "./AuthContext";

vi.mock("./api", () => ({
  api: { get: vi.fn(), post: vi.fn() },
  friendlyError: (error) => error?.response?.data?.detail || "request failed",
  setAccessToken: vi.fn(),
  clearAccessToken: vi.fn(),
  refreshWebSession: vi.fn(),
}));

import { api, refreshWebSession } from "./api";
import { StudentSummary, Survey } from "./pages";

const consent = ({ assessments = true, lifestyle = false } = {}) => ({ data: { purposes: {
  wellbeing_assessments: { granted: assessments },
  journal_lifestyle: { granted: lifestyle },
  device_usage: { granted: false },
  cloud_companion: { granted: false },
} } });

const newPrediction = {
  stress_risk: "Low",
  anxiety_risk: "Moderate",
  depression_risk: "Low",
  confidence: { stress_risk: 0.8, anxiety_risk: 0.7, depression_risk: 0.9 },
  top_factors: { stress_risk: [], anxiety_risk: [], depression_risk: [] },
};

async function renderSurvey() {
  return render(<MemoryRouter initialEntries={["/student/survey"]}>
    <AuthProvider><Routes>
      <Route path="/student/survey" element={<Survey />} />
      <Route path="/student/summary" element={<StudentSummary />} />
    </Routes></AuthProvider>
  </MemoryRouter>);
}

async function completeQuestionnaire() {
  fireEvent.click(screen.getByRole("button", { name: "Continue" }));
  await waitFor(() => expect(screen.getByText("GAD-7 worry check")).toBeInTheDocument());
  fireEvent.click(screen.getByRole("button", { name: "Continue" }));
  await waitFor(() => expect(screen.getByRole("button", { name: /Complete check-in|Save assessment/ })).toBeInTheDocument());
  fireEvent.click(screen.getByRole("button", { name: /Complete check-in|Save assessment/ }));
}

describe("assessment-only consent workflow", () => {
  beforeEach(() => {
    sessionStorage.clear();
    sessionStorage.setItem("mindful_user", JSON.stringify({ role: "student", email: "student@example.com" }));
    vi.clearAllMocks();
    refreshWebSession.mockImplementation(() => new Promise(() => {}));
    api.post.mockImplementation((path) => {
      if (path === "/surveys") return Promise.resolve({ data: { id: 41 } });
      if (path === "/lifestyle") return Promise.resolve({ data: { id: 51 } });
      if (path === "/predictions/run") return Promise.resolve({ data: newPrediction });
      return Promise.reject(new Error(`Unexpected POST ${path}`));
    });
  });

  it("saves assessment only and explains that separate lifestyle permission was not granted", async () => {
    api.get.mockResolvedValue(consent({ assessments: true, lifestyle: false }));
    await renderSurvey();
    await completeQuestionnaire();

    expect(await screen.findByRole("heading", { name: "Your assessment was saved" })).toBeInTheDocument();
    expect(screen.getByText(/no new prediction was requested because separate lifestyle permission was not granted/i)).toBeInTheDocument();
    expect(screen.getByText("PHQ-9 self-reported total")).toBeInTheDocument();
    expect(screen.getByText("GAD-7 self-reported total")).toBeInTheDocument();
    expect(screen.queryByLabelText("Average sleep hours")).not.toBeInTheDocument();
    expect(api.post).toHaveBeenCalledTimes(1);
    expect(api.post).toHaveBeenCalledWith("/surveys", expect.any(Object));
    expect(api.post).not.toHaveBeenCalledWith("/lifestyle", expect.anything());
    expect(api.post).not.toHaveBeenCalledWith("/predictions/run");
    expect(api.get.mock.calls.filter(([path]) => path === "/me/summary")).toHaveLength(0);
  });

  it("uses the existing authorized prediction endpoint when both purposes remain granted", async () => {
    api.get.mockResolvedValue(consent({ assessments: true, lifestyle: true }));
    await renderSurvey();
    await completeQuestionnaire();

    expect(await screen.findByRole("heading", { name: "New model-generated indicators for this check-in" })).toBeInTheDocument();
    expect(screen.getByText("PHQ-9 self-reported total")).toBeInTheDocument();
    expect(screen.getByText("Stress indicator")).toBeInTheDocument();
    expect(api.post.mock.calls.map(([path]) => path)).toEqual(["/surveys", "/lifestyle", "/predictions/run"]);
    expect(api.post).toHaveBeenCalledWith("/predictions/run", { survey_id: 41, lifestyle_id: 51 });
    expect(api.get).toHaveBeenCalledTimes(4);
  });

  it("does not submit lifestyle or request a prediction if lifestyle consent is withdrawn after assessment save", async () => {
    api.get.mockResolvedValueOnce(consent({ assessments: true, lifestyle: true }))
      .mockResolvedValueOnce(consent({ assessments: true, lifestyle: true }))
      .mockResolvedValueOnce(consent({ assessments: true, lifestyle: false }));
    await renderSurvey();
    await completeQuestionnaire();

    expect(await screen.findByText(/lifestyle permission was no longer active/i)).toBeInTheDocument();
    expect(api.post.mock.calls.map(([path]) => path)).toEqual(["/surveys"]);
    expect(api.get).toHaveBeenCalledTimes(3);
  });

  it("does not invent or send routine details when consent is granted only after the assessment-only screen was shown", async () => {
    api.get.mockResolvedValueOnce(consent({ assessments: true, lifestyle: false }))
      .mockResolvedValueOnce(consent({ assessments: true, lifestyle: true }))
      .mockResolvedValueOnce(consent({ assessments: true, lifestyle: true }));
    await renderSurvey();
    await completeQuestionnaire();

    expect(await screen.findByText(/routine details were not collected or sent/i)).toBeInTheDocument();
    expect(api.post.mock.calls.map(([path]) => path)).toEqual(["/surveys"]);
  });

  it("honors assessment consent withdrawal before saving any answers", async () => {
    api.get.mockResolvedValue(consent({ assessments: false, lifestyle: true }));
    await renderSurvey();
    await completeQuestionnaire();

    expect(await screen.findByText(/assessment consent is not active/i)).toBeInTheDocument();
    expect(api.post).not.toHaveBeenCalled();
  });

  it("stops the combined workflow and hides assessment scores if assessment consent is withdrawn after save", async () => {
    api.get.mockResolvedValueOnce(consent({ assessments: true, lifestyle: true }))
      .mockResolvedValueOnce(consent({ assessments: true, lifestyle: true }))
      .mockResolvedValueOnce(consent({ assessments: false, lifestyle: true }));
    await renderSurvey();
    await completeQuestionnaire();

    expect(await screen.findByText(/assessment permission is now off/i)).toBeInTheDocument();
    expect(screen.queryByText("PHQ-9 self-reported total")).not.toBeInTheDocument();
    expect(api.post.mock.calls.map(([path]) => path)).toEqual(["/surveys"]);
    expect(api.get).toHaveBeenCalledTimes(3);
  });

  it("honors a backend lifestyle-consent rejection in the withdrawal race window", async () => {
    api.get.mockResolvedValue(consent({ assessments: true, lifestyle: true }));
    api.post.mockImplementation((path) => {
      if (path === "/surveys") return Promise.resolve({ data: { id: 41 } });
      if (path === "/lifestyle") return Promise.reject({ response: { status: 403 } });
      return Promise.resolve({ data: newPrediction });
    });
    await renderSurvey();
    await completeQuestionnaire();

    expect(await screen.findByText(/lifestyle permission was no longer active/i)).toBeInTheDocument();
    expect(api.post.mock.calls.map(([path]) => path)).toEqual(["/surveys", "/lifestyle"]);
    expect(api.post).not.toHaveBeenCalledWith("/predictions/run");
  });

  it("does not show an older account prediction as the outcome of a new assessment-only submission", async () => {
    api.get.mockImplementation((path) => {
      if (path === "/consent") return Promise.resolve(consent({ assessments: true, lifestyle: false }));
      if (path === "/me/summary") return Promise.resolve({ data: { latest_prediction: { stress_risk: "High" } } });
      return Promise.reject(new Error(`Unexpected GET ${path}`));
    });
    await renderSurvey();
    await completeQuestionnaire();

    await waitFor(() => expect(screen.getByRole("heading", { name: "Your assessment was saved" })).toBeInTheDocument());
    expect(screen.queryByText("High")).not.toBeInTheDocument();
    expect(api.get.mock.calls.some(([path]) => path === "/me/summary" || path === "/me/intelligence")).toBe(false);
  });

  it("does not show an older prediction when the authorized new prediction request fails", async () => {
    api.get.mockImplementation((path) => {
      if (path === "/consent") return Promise.resolve(consent({ assessments: true, lifestyle: true }));
      if (path === "/me/summary") return Promise.resolve({ data: { latest_prediction: { stress_risk: "High" } } });
      return Promise.reject(new Error(`Unexpected GET ${path}`));
    });
    api.post.mockImplementation((path) => {
      if (path === "/surveys") return Promise.resolve({ data: { id: 41 } });
      if (path === "/lifestyle") return Promise.resolve({ data: { id: 51 } });
      return Promise.reject({ response: { status: 503 } });
    });
    await renderSurvey();
    await completeQuestionnaire();

    expect(await screen.findByText(/a new prediction was not returned for this submission/i)).toBeInTheDocument();
    expect(screen.queryByText("High")).not.toBeInTheDocument();
    expect(api.get.mock.calls.some(([path]) => path === "/me/summary")).toBe(false);
  });

  it("finishes with one consent refresh path and no repeated consent prompt", async () => {
    api.get.mockResolvedValue(consent({ assessments: true, lifestyle: false }));
    await renderSurvey();
    await completeQuestionnaire();

    await screen.findByRole("heading", { name: "Your assessment was saved" });
    expect(api.get.mock.calls.filter(([path]) => path === "/consent")).toHaveLength(3);
    expect(screen.queryByRole("button", { name: /grant.*consent|review.*consent/i })).not.toBeInTheDocument();
    expect(screen.getByText(/no additional permission is required to leave this page/i)).toBeInTheDocument();
  });
});

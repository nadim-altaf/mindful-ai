import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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
  const rendered = render(<MemoryRouter initialEntries={["/student/survey"]}>
    <AuthProvider><Routes>
      <Route path="/student/survey" element={<Survey />} />
      <Route path="/student/summary" element={<StudentSummary />} />
    </Routes></AuthProvider>
  </MemoryRouter>);
  await screen.findByRole("group", { name: "1. Little interest or pleasure in doing things" });
  return rendered;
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

  it("exposes every PHQ-9 and GAD-7 item as a question-labeled radio group", async () => {
    api.get.mockResolvedValue(consent());
    await renderSurvey();

    const phqGroups = screen.getAllByRole("group");
    expect(phqGroups).toHaveLength(9);
    expect(phqGroups.map((group) => group.getAttribute("aria-label") || group.querySelector("legend")?.textContent)).toEqual([
      "1. Little interest or pleasure in doing things",
      "2. Feeling down, depressed, or hopeless",
      "3. Trouble sleeping or sleeping too much",
      "4. Feeling tired or having little energy",
      "5. Poor appetite or overeating",
      "6. Feeling bad about yourself",
      "7. Trouble concentrating",
      "8. Moving or speaking slowly or feeling restless",
      "9. Thoughts that you would be better off dead or hurting yourself",
    ]);

    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    const gadGroups = screen.getAllByRole("group");
    expect(gadGroups).toHaveLength(7);
    expect(gadGroups.map((group) => group.querySelector("legend")?.textContent)).toEqual([
      "1. Feeling nervous, anxious, or on edge",
      "2. Not being able to stop or control worrying",
      "3. Worrying too much about different things",
      "4. Trouble relaxing",
      "5. Being so restless it is hard to sit still",
      "6. Becoming easily annoyed or irritable",
      "7. Feeling afraid as if something awful might happen",
    ]);
  });

  it("gives answer radios meaningful names and exposes the controlled selected state", async () => {
    api.get.mockResolvedValue(consent());
    await renderSurvey();
    const group = screen.getByRole("group", { name: "1. Little interest or pleasure in doing things" });

    expect(within(group).getByRole("radio", { name: "Not at all" })).toBeChecked();
    expect(within(group).getByRole("radio", { name: "Several days" })).not.toBeChecked();
    expect(within(group).getByRole("radio", { name: "Often" })).not.toBeChecked();
    expect(within(group).getByRole("radio", { name: "Nearly daily" })).not.toBeChecked();
    expect(within(group).getAllByRole("radio", { checked: true })).toHaveLength(1);
  });

  it("updates a response with keyboard radio navigation and keeps one tab stop per question", async () => {
    api.get.mockResolvedValue(consent());
    const user = userEvent.setup();
    await renderSurvey();
    const firstGroup = screen.getByRole("group", { name: "1. Little interest or pleasure in doing things" });
    const nextGroup = screen.getByRole("group", { name: "2. Feeling down, depressed, or hopeless" });
    const firstChoice = within(firstGroup).getByRole("radio", { name: "Not at all" });
    const secondChoice = within(firstGroup).getByRole("radio", { name: "Several days" });

    firstChoice.focus();
    expect(firstChoice).toHaveFocus();
    await user.keyboard("{ArrowRight}");
    expect(secondChoice).toBeChecked();
    expect(secondChoice).toHaveFocus();
    await user.tab();
    expect(within(nextGroup).getByRole("radio", { name: "Not at all" })).toHaveFocus();
  });

  it("preserves PHQ-9 and GAD-7 scoring without logging answers or sending them to analytics", async () => {
    api.get.mockResolvedValue(consent({ assessments: true, lifestyle: false }));
    const loggers = ["debug", "info", "log", "warn"].map((method) =>
      vi.spyOn(console, method).mockImplementation(() => {}),
    );
    await renderSurvey();

    fireEvent.click(within(screen.getByRole("group", { name: "1. Little interest or pleasure in doing things" })).getByRole("radio", { name: "Several days" }));
    fireEvent.click(within(screen.getByRole("group", { name: "2. Feeling down, depressed, or hopeless" })).getByRole("radio", { name: "Often" }));
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    fireEvent.click(within(screen.getByRole("group", { name: "1. Feeling nervous, anxious, or on edge" })).getByRole("radio", { name: "Nearly daily" }));
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    await userEvent.click(await screen.findByRole("button", { name: "Save assessment" }));

    await screen.findByRole("heading", { name: "Your assessment was saved" });
    expect(screen.getByText("PHQ-9 self-reported total").parentElement).toHaveTextContent("3");
    expect(screen.getByText("GAD-7 self-reported total").parentElement).toHaveTextContent("3");
    expect(api.post.mock.calls.map(([path]) => path)).toEqual(["/surveys"]);
    expect(api.post.mock.calls.some(([path]) => /analytics|telemetry/i.test(path))).toBe(false);
    loggers.forEach((logger) => {
      expect(logger).not.toHaveBeenCalled();
      logger.mockRestore();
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
    expect(api.post).toHaveBeenNthCalledWith(1, "/surveys", {
      phq9_total: 0,
      gad7_total: 0,
      phq9_item_9: 0,
    });
    expect(api.post).toHaveBeenNthCalledWith(2, "/lifestyle", {
      sleep_hours: 7,
      social_activity_per_week: 3,
      attendance_percentage: 85,
      gpa_trend: "stable",
      stress_level: 3,
      year_of_study: 1,
    });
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

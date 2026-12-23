import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import userEvent from "@testing-library/user-event";
import { AuthProvider, useAuth } from "./AuthContext";

vi.mock("./api", () => ({
  api: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() },
  friendlyError: () => "Request failed.",
  setAccessToken: vi.fn(),
  clearAccessToken: vi.fn(),
  refreshWebSession: vi.fn(),
}));

import { api, refreshWebSession } from "./api";
import { GuardianDashboard } from "./GuardianDashboard";

function SessionProbe() {
  const { user } = useAuth();
  return <p>Session: {user?.email || "signed out"}</p>;
}

function renderDashboard() {
  return render(<MemoryRouter initialEntries={["/student/focus"]}><AuthProvider><GuardianDashboard /><SessionProbe /></AuthProvider></MemoryRouter>);
}

describe("self-service data deletion", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    sessionStorage.clear();
    sessionStorage.setItem("mindful_user", JSON.stringify({ role: "student", email: "student@example.com" }));
    localStorage.setItem("mindful_guardian_active", JSON.stringify({ status: "running" }));
    localStorage.setItem("mindful_guardian_state", JSON.stringify({ focusMinutesToday: 42 }));
    refreshWebSession.mockResolvedValue({ role: "student", email: "student@example.com", access_token: "access" });
    api.get.mockImplementation((path) => {
      if (path === "/consent") return Promise.resolve({ data: { purposes: {} } });
      if (path === "/me/privacy") return Promise.resolve({ data: { consent_active: false, stored_data: [] } });
      if (path === "/me/journal/deletion-index") return Promise.resolve({ data: [] });
      return Promise.reject(new Error("Unexpected protected read"));
    });
  });

  it("requires a separate confirmation and cancellation sends no delete request", async () => {
    renderDashboard();
    fireEvent.click(await screen.findByRole("button", { name: "Delete my data" }));
    expect(screen.getByRole("alertdialog", { name: "Confirm data deletion" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(api.delete).not.toHaveBeenCalled();
  });

  it("keeps keyboard focus in the confirmation and restores it on Escape", async () => {
    const user = userEvent.setup();
    renderDashboard();
    const trigger = await screen.findByRole("button", { name: "Delete my data" });
    await user.click(trigger);
    const cancel = screen.getByRole("button", { name: "Cancel" });
    const confirm = screen.getByRole("button", { name: "Permanently delete data" });
    expect(cancel).toHaveFocus();
    await user.tab({ shift: true });
    expect(confirm).toHaveFocus();
    await user.tab();
    expect(cancel).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
    expect(api.delete).not.toHaveBeenCalled();
  });

  it("reports an expired session without claiming deletion", async () => {
    api.delete.mockRejectedValue({ response: { status: 401 } });
    renderDashboard();
    await userEvent.click(await screen.findByRole("button", { name: "Delete my data" }));
    await userEvent.click(screen.getByRole("button", { name: "Permanently delete data" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("session has expired");
    expect(screen.getByText("Session: student@example.com")).toBeInTheDocument();
  });

  it("clears the session and local focus state only after server confirmation", async () => {
    api.delete.mockResolvedValue({ data: { deleted: true } });
    renderDashboard();
    fireEvent.click(await screen.findByRole("button", { name: "Delete my data" }));
    fireEvent.click(screen.getByRole("button", { name: "Permanently delete data" }));

    await waitFor(() => expect(screen.getByText("Session: signed out")).toBeInTheDocument());
    expect(api.delete).toHaveBeenCalledWith("/me/data");
    expect(sessionStorage.getItem("mindful_user")).toBeNull();
    expect(localStorage.getItem("mindful_guardian_active")).toBeNull();
    expect(localStorage.getItem("mindful_guardian_state")).toBeNull();
  });

  it("retains the browser session and local data when the server does not confirm", async () => {
    api.delete.mockRejectedValue(new Error("offline"));
    renderDashboard();
    fireEvent.click(await screen.findByRole("button", { name: "Delete my data" }));
    fireEvent.click(screen.getByRole("button", { name: "Permanently delete data" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("could not confirm");
    expect(screen.getByText("Session: student@example.com")).toBeInTheDocument();
    expect(sessionStorage.getItem("mindful_user")).not.toBeNull();
    expect(JSON.parse(localStorage.getItem("mindful_guardian_active"))).toEqual({ status: "running" });
    expect(JSON.parse(localStorage.getItem("mindful_guardian_state"))).toEqual({ focusMinutesToday: 42 });
  });
});

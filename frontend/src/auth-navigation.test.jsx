import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AuthProvider, useAuth } from "./AuthContext";
import { AppShell, ProtectedRoute } from "./components";

vi.mock("./api", () => ({
  api: { post: vi.fn() },
}));

import { api } from "./api";

function AuthProbe() {
  const { user, login, logout } = useAuth();
  return <div>
    <span>{user?.email || "signed out"}</span>
    <button onClick={() => login("student@example.com", "password123")}>login</button>
    <button onClick={logout}>logout</button>
  </div>;
}

describe("authentication and navigation interactions", () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.clearAllMocks();
  });

  it("logs in, persists the profile, and logs out", async () => {
    api.post.mockResolvedValue({ data: { access_token: "token", role: "student" } });
    render(<AuthProvider><AuthProbe /></AuthProvider>);
    fireEvent.click(screen.getByRole("button", { name: "login" }));
    await waitFor(() => expect(screen.getByText("student@example.com")).toBeInTheDocument());
    expect(sessionStorage.getItem("mindful_token")).toBe("token");
    fireEvent.click(screen.getByRole("button", { name: "logout" }));
    expect(screen.getByText("signed out")).toBeInTheDocument();
    expect(sessionStorage.getItem("mindful_token")).toBeNull();
  });

  it("recovers from malformed persisted session data", () => {
    sessionStorage.setItem("mindful_user", "{broken");
    sessionStorage.setItem("mindful_token", "stale");
    render(<AuthProvider><AuthProbe /></AuthProvider>);
    expect(screen.getByText("signed out")).toBeInTheDocument();
    expect(sessionStorage.getItem("mindful_token")).toBeNull();
  });

  it("renders student navigation and signs out from the shell", () => {
    sessionStorage.setItem("mindful_user", JSON.stringify({ role: "student", email: "student@example.com" }));
    render(<MemoryRouter><AuthProvider><AppShell><p>content</p></AppShell></AuthProvider></MemoryRouter>);
    expect(screen.getByRole("link", { name: "Check-in" })).toHaveAttribute("href", "/student/survey");
    expect(screen.getByRole("link", { name: "Study planner" })).toHaveAttribute("href", "/student/planner");
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    expect(sessionStorage.getItem("mindful_user")).toBeNull();
  });

  it("redirects unauthorized routes declaratively", () => {
    render(<MemoryRouter initialEntries={["/private"]}><AuthProvider><ProtectedRoute roles={["student"]}><p>private</p></ProtectedRoute></AuthProvider></MemoryRouter>);
    expect(screen.queryByText("private")).not.toBeInTheDocument();
  });
});

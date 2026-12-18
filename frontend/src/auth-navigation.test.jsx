import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AuthProvider, useAuth } from "./AuthContext";
import { AppShell, ProtectedRoute } from "./components";

vi.mock("./api", () => ({
  api: { post: vi.fn() },
  setAccessToken: vi.fn(),
  clearAccessToken: vi.fn(),
  refreshWebSession: vi.fn(),
}));

import { api, clearAccessToken, refreshWebSession, setAccessToken } from "./api";

function AuthProbe() {
  const { user, login, register, logout } = useAuth();
  return <div>
    <span>{user?.email || "signed out"}</span>
    <button onClick={() => login("student@example.com", "password123")}>login</button>
    <button onClick={() => register({ full_name: "Test Student", email: "student@example.com", password: "password123" })}>register</button>
    <button onClick={logout}>logout</button>
  </div>;
}

describe("authentication and navigation interactions", () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.clearAllMocks();
    refreshWebSession.mockResolvedValue({ role: "student", email: "student@example.com", access_token: "restored-token" });
    api.post.mockResolvedValue({ data: { access_token: "token", role: "student" } });
  });

  it("logs in, persists the profile, and logs out", async () => {
    api.post.mockResolvedValue({ data: { access_token: "token", role: "student" } });
    render(<AuthProvider><AuthProbe /></AuthProvider>);
    fireEvent.click(screen.getByRole("button", { name: "login" }));
    await waitFor(() => expect(screen.getByText("student@example.com")).toBeInTheDocument());
    expect(sessionStorage.getItem("mindful_token")).toBeNull();
    expect(setAccessToken).toHaveBeenCalledWith("token");
    expect(api.post).toHaveBeenCalledWith("/auth/login", { email: "student@example.com", password: "password123" });
    fireEvent.click(screen.getByRole("button", { name: "logout" }));
    expect(screen.getByText("signed out")).toBeInTheDocument();
    expect(api.post).toHaveBeenCalledWith("/auth/logout", null, { skipAuthRefresh: true });
    expect(clearAccessToken).toHaveBeenCalled();
  });

  it("sends the registration fields accepted by the backend and establishes the returned session", async () => {
    render(<AuthProvider><AuthProbe /></AuthProvider>);

    fireEvent.click(screen.getByRole("button", { name: "register" }));

    await waitFor(() => expect(screen.getByText("student@example.com")).toBeInTheDocument());
    expect(api.post).toHaveBeenCalledWith("/auth/register", {
      full_name: "Test Student",
      email: "student@example.com",
      password: "password123",
    });
    expect(setAccessToken).toHaveBeenCalledWith("token");
    expect(JSON.parse(sessionStorage.getItem("mindful_user"))).toEqual({
      role: "student",
      email: "student@example.com",
      full_name: "Test Student",
    });
  });

  it("recovers from malformed persisted session data", () => {
    sessionStorage.setItem("mindful_user", "{broken");
    sessionStorage.setItem("mindful_token", "stale");
    refreshWebSession.mockRejectedValueOnce(new Error("no refresh cookie"));
    render(<AuthProvider><AuthProbe /></AuthProvider>);
    expect(screen.getByText("signed out")).toBeInTheDocument();
    expect(sessionStorage.getItem("mindful_token")).toBeNull();
    expect(refreshWebSession).toHaveBeenCalledOnce();
  });

  it("restores a browser session only through the HttpOnly refresh cookie", async () => {
    sessionStorage.setItem("mindful_user", JSON.stringify({ role: "student", email: "cached@example.com" }));
    sessionStorage.setItem("mindful_token", "legacy-access-token");
    refreshWebSession.mockResolvedValue({
      access_token: "fresh-access-token",
      role: "student",
      email: "verified@example.com",
    });

    render(<AuthProvider><AuthProbe /></AuthProvider>);

    await waitFor(() => expect(screen.getByText("verified@example.com")).toBeInTheDocument());
    expect(refreshWebSession).toHaveBeenCalledOnce();
    expect(sessionStorage.getItem("mindful_token")).toBeNull();
    expect(JSON.parse(sessionStorage.getItem("mindful_user"))).toEqual({
      role: "student", email: "verified@example.com",
    });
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
    refreshWebSession.mockRejectedValueOnce(new Error("no refresh cookie"));
    render(<MemoryRouter initialEntries={["/private"]}><AuthProvider><ProtectedRoute roles={["student"]}><p>private</p></ProtectedRoute></AuthProvider></MemoryRouter>);
    expect(screen.queryByText("private")).not.toBeInTheDocument();
  });
});

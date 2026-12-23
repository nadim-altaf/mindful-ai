import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { SupportResources } from "./SupportResources";

vi.mock("./AuthContext", () => ({
  useAuth: () => ({ user: { role: "student" }, logout: vi.fn() }),
}));

describe("voluntary support information", () => {
  it("offers accessible navigation and switches the support text language locally", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue({});
    try {
      render(<MemoryRouter><SupportResources /></MemoryRouter>);
      const supportLink = screen.getByRole("link", { name: "Human support" });
      expect(supportLink).toHaveAttribute("href", "/student/support");
      const keyboard = userEvent.setup();
      for (let i = 0; i < 7; i++) await keyboard.tab();
      expect(supportLink).toHaveFocus();
      expect(screen.getByRole("heading", { name: "Human support" })).toBeInTheDocument();
      fireEvent.change(screen.getByLabelText("Support language"), { target: { value: "es" } });
      expect(screen.getByRole("heading", { name: "Apoyo humano" }).closest("section")).toHaveAttribute("lang", "es");
      expect(screen.getByText(/Tú decides qué compartir/)).toBeInTheDocument();
      expect(fetchSpy).not.toHaveBeenCalled();
    } finally {
      fetchSpy.mockRestore();
    }
  });
});

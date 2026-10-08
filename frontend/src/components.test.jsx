import { render, screen } from "@testing-library/react";
import { RiskBadge } from "./components";

describe("RiskBadge", () => {
  it("renders a non-clinical risk indicator level", () => {
    render(<RiskBadge level="High" />);
    expect(screen.getByText("High")).toBeInTheDocument();
  });
});

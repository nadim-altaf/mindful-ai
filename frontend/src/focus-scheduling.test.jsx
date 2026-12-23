import { act, render } from "@testing-library/react";
import { vi } from "vitest";
import { FocusMode } from "./pages";

vi.mock("./components", () => ({
  AppShell: ({ children }) => children,
  PageHeading: () => null,
}));

it("does not repeatedly wake the focus page when no session is running", () => {
  vi.useFakeTimers();
  try {
    localStorage.clear();
    const write = vi.spyOn(Storage.prototype, "setItem");
    const view = render(<FocusMode />);
    const initialWrites = write.mock.calls.length;
    act(() => { vi.advanceTimersByTime(60_000); });
    expect(write).toHaveBeenCalledTimes(initialWrites);
    view.unmount();
    expect(vi.getTimerCount()).toBe(0);
    write.mockRestore();
  } finally {
    vi.useRealTimers();
  }
});

import { advanceSession, formatDuration, localDayKey, remainingDailyMinutes, startSession, toggleSession } from "./guardian";

describe("digital wellbeing guardian calculations", () => {
  it("accounts for elapsed time while the page is backgrounded", () => {
    const session = startSession(25, 1000);
    const advanced = advanceSession(session, 31 * 1000);
    expect(advanced.remainingSeconds).toBe(24 * 60 + 30);
    expect(formatDuration(advanced.remainingSeconds)).toBe("24:30");
  });

  it("pauses and resumes without consuming paused time", () => {
    const session = startSession(1, 1000);
    const paused = toggleSession(session, 11 * 1000);
    expect(paused.status).toBe("paused");
    const resumed = toggleSession(paused, 61 * 1000);
    expect(resumed.status).toBe("running");
    expect(resumed.remainingSeconds).toBe(50);
  });

  it("never reports negative daily minutes and uses local calendar days", () => {
    expect(remainingDailyMinutes(60, 75)).toBe(0);
    expect(localDayKey(new Date(2026, 0, 5, 23, 59))).toBe("2026-01-05");
  });
});

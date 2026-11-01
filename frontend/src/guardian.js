export const GUARDIAN_STORAGE_KEY = "mindful_guardian_state";

export function startSession(minutes, now = Date.now()) {
  const durationSeconds = Math.max(1, Math.round(minutes * 60));
  return {
    status: "running",
    durationSeconds,
    remainingSeconds: durationSeconds,
    startedAt: now,
    lastTickAt: now,
  };
}

export function advanceSession(session, now = Date.now()) {
  if (!session || session.status !== "running") return session;
  const elapsed = Math.max(0, Math.floor((now - session.lastTickAt) / 1000));
  const remainingSeconds = Math.max(0, session.remainingSeconds - elapsed);
  return {
    ...session,
    remainingSeconds,
    lastTickAt: now,
    status: remainingSeconds === 0 ? "finished" : "running",
  };
}

export function toggleSession(session, now = Date.now()) {
  if (!session || ["finished", "idle"].includes(session.status)) return session;
  const current = advanceSession(session, now);
  return {
    ...current,
    status: current.status === "running" ? "paused" : "running",
    lastTickAt: now,
  };
}

export function formatDuration(seconds) {
  const safeSeconds = Math.max(0, Math.floor(seconds));
  return `${String(Math.floor(safeSeconds / 60)).padStart(2, "0")}:${String(safeSeconds % 60).padStart(2, "0")}`;
}

export function localDayKey(date = new Date()) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function remainingDailyMinutes(limitMinutes, usedMinutes) {
  return Math.max(0, Number(limitMinutes) - Number(usedMinutes));
}

# Digital wellbeing guardian

## Current implementation

The existing React application now includes a student-only **Guardian dashboard**
at `/student/focus`. It provides:

- 25-, 45-, 60-minute, and custom focus sessions.
- Start, pause, resume, and finish actions.
- Timer persistence in browser local storage while a session is active.
- Elapsed-time correction after browser backgrounding.
- Saved focus-session history and seven-day totals through the authenticated API.
- Configurable focus, screen-time, sleep, break, and warning-threshold goals.
- A private journal with ownership checks and edit/delete API controls.
- A privacy dashboard showing consent state and the unavailable device permission state.
- A weekly report based only on real check-ins and saved focus sessions.
- User-owned personal goals with progress based on actual focus sessions or
  lifestyle check-ins.
- A consent-scoped `/api/me/intelligence` endpoint that compares available
  check-ins, lifestyle logs, aggregate device usage, focus sessions, and
  distraction logs. It returns observed trends, combinations, evidence-backed
  suggestions, and explicit limitations.

Settings, goals, focus sessions, journal entries, and reports require active
student consent. Consent withdrawal makes these endpoints unavailable, and the
existing delete-data control removes the new records as well.

Focus mode is a reminder and timer. It does not block applications, suppress
notifications, monitor the device, or affect emergency calls.

## Android usage access status

There is currently no Flutter project, Android module, Flutter/Dart SDK, or ADB
available in this repository/environment. Therefore the web application does
not claim to read Android usage statistics. It shows usage as unavailable
instead of inventing values.

A future Android client should use Android's `UsageStatsManager` (or a
maintained Flutter plugin that delegates to it) only after:

1. Explaining the permission and its limitations.
2. Sending the user to Android Settings to grant Usage Access.
3. Checking permission and handling revocation on every refresh.
4. Processing detailed app usage on-device by default.
5. Storing only daily totals needed for the user's selected limits.

The client must distinguish a reminder, a focus timer, and actual app blocking.
Ordinary apps should not claim blocking unless a separately reviewed,
user-authorized mechanism is implemented and tested on a real device. An
AccessibilityService must not be used as a disguised automation shortcut.

## Study planner boundary

The separate **Study planner** page at `/student/planner` uses deterministic
rules only. It stores owned tasks, deadlines, priorities, available-time
preferences, and distraction logs behind active consent. It does not access a
calendar, claim an optimal schedule, or fabricate screen-time measurements.
Tasks that do not fit are returned with an explanation. Manual rearrangement
of generated blocks and recurring calendar commitments are future work.

## Wellbeing intelligence boundary

The intelligence engine is deliberately transparent and non-clinical. It
compares recent records and labels changes as observed signals; it does not
predict future illness, diagnose conditions, infer missing usage, or claim
that a correlation is causal. Suggestions are reversible and remain under
student control. A model score must never automatically enable an app
restriction.

## Testing

The pure timer and calendar calculations are covered by
`frontend/src/guardian.test.js`. Android permission behavior, UsageStatsManager
data, notifications, and app blocking remain unverified until an Android
project and physical/emulator device are available.

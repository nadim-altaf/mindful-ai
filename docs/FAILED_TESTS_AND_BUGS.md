# Failed Tests and Bug Status

Date: 2026-11-03

## Fixed

- sklearn artifact deserialization failure involving `_RemainderColsList`;
  artifacts were regenerated with the installed dependency versions.
- Malformed persisted frontend session data could crash startup.
- Protected-route navigation occurred during render.

## Current failures

No newly executed frontend test failure occurred after the interaction test
addition: 8 frontend tests passed across 3 files.

## Outstanding

- Android build/runtime tests cannot run: no `adb`, emulator, Java, Gradle, or
  Gradle wrapper is available.
- No physical-device evidence exists for permissions, overlays, UsageStats
  accuracy, WorkManager, battery restrictions, reboot behavior, or OEM support.
- Exhaustive frontend interaction coverage is not yet complete.
- Backup/restore deletion verification is unavailable.

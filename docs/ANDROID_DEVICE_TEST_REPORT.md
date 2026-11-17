# Android Device Test Report

Date: 2026-11-03

## Environment discovery

| Requirement | Result |
|---|---|
| `adb` | NOT FOUND |
| Android emulator | NOT FOUND |
| Java | NOT FOUND |
| Gradle | NOT FOUND |
| `android\gradlew.bat` | NOT FOUND |
| Physical device | NOT DETECTED |

No Android runtime test was executed. Source and manifest inspection is not
treated as device evidence.

## Required execution matrix

| Test | Required evidence | Status |
|---|---|---|
| UsageStats grant | Device model/version, permission screen, captured usage and timestamp | NOT TESTED |
| UsageStats denial/revocation | Logs before/after revocation and UI recovery state | NOT TESTED |
| Usage accuracy | Ground-truth timed app sessions versus collected minutes | NOT TESTED |
| Accessibility/overlay grant | Settings state and overlay screenshot | NOT TESTED |
| Overlay revocation | Revocation followed by absence of overlay | NOT TESTED |
| Guardian restriction | Selected app, configured limit, mode, overlay and continue path | NOT TESTED |
| Background monitoring | Doze/background logs and usage refresh | NOT TESTED |
| Background synchronization | WorkManager execution/logcat and API request | NOT TESTED |
| Battery optimization | Unrestricted/restricted behavior comparison | NOT TESTED |
| App restart | State and permission recovery after force-stop/relaunch | NOT TESTED |
| Device reboot | State, worker scheduling and permission recovery after reboot | NOT TESTED |
| Android version compatibility | Same script on API 26, current target API 35, and latest API | NOT TESTED |

## Execution instructions

1. Install Android SDK Platform Tools, a JDK, and the Gradle wrapper/toolchain.
2. Connect an authorized physical device and run `adb devices -l`.
3. Build/install the debug APK from `android`.
4. Record manufacturer, model, Android version, API level, security patch,
   battery mode, and whether Usage Access/Accessibility permissions were
   initially absent.
5. Execute each matrix test and retain screenshots, `adb shell dumpsys`
   outputs, logcat extracts, API request timestamps, and expected/actual
   minute calculations.
6. Repeat on each available manufacturer profile. Do not generalize results
   beyond tested devices.

## Safety boundary

No device result, screenshot, compatibility claim, or background-execution
claim is reported as successful in this environment.

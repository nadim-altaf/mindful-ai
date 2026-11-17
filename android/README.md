# Mindful Campus Guardian for Android

This module is a real Android companion for the student wellbeing platform. It
does not estimate or fabricate screen time.

## Supported capabilities

- Reads foreground application duration through Android `UsageStatsManager`.
- Groups visible usage into social, video, gaming, productivity, and other categories.
- Lets the student choose a mode: Focus, Study, Sleep, or Digital Detox.
- Lets the student select packages and set daily minute limits.
- Applies a reversible overlay only when all three conditions are true:
  1. the student granted Usage Access;
  2. the student enabled the Accessibility service;
  3. the student enabled Strict mode and the selected app exceeded its limit.
- Keeps raw app usage on the device unless the student explicitly syncs an
  aggregate summary to the consent-protected API.

## Build and device test

Open the `android/` directory in Android Studio and let it install the Android
Gradle Plugin dependencies. Use an Android 8.0+ device or emulator.

1. Install and launch the app.
2. Tap **Open Usage Access in Settings**, enable access for Mindful Campus Guardian,
   return, and refresh.
3. Select an app and set a short test limit.
4. Choose Focus/Study/Sleep/Digital Detox.
5. Enable Strict mode.
6. Enable the app's Accessibility service in Android Settings.
7. Open the selected app until its limit is exceeded. The Guardian overlay should
   appear. Disable Strict mode or the Accessibility service to reverse it.

Android intentionally requires the student to grant both permissions in Settings.
The app does not use force-stop, hidden device-admin privileges, message access,
keystroke capture, browsing contents, or private communications.

## API integration

The backend accepts aggregate, consented summaries at
`POST /api/me/device-usage` and returns personalized non-clinical suggestions
at `GET /api/me/recommendations`. Raw messages, passwords, keystrokes, and
browsing contents are never part of the integration contract.

The current companion includes:

- student login using the existing FastAPI account;
- Android Keystore-backed encrypted access and refresh-token storage;
- native JSON token rotation and logout;
- explicit privacy-state check before manual or background synchronization;
- manual aggregate synchronization;
- a six-hour network-constrained WorkManager synchronization job;
- explicit handling for inactive consent and unavailable services.

The API base URL is supplied through the Gradle `API_BASE_URL` property. The
default `http://10.0.2.2:8080/` value is for an Android emulator connected to
a local development server. Production builds must use HTTPS, for example:

```text
./gradlew assembleRelease -PAPI_BASE_URL=https://wellbeing.example.edu/
```

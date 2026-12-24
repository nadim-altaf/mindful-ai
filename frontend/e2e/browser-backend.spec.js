import { execFileSync } from "node:child_process";
import { randomBytes, randomUUID } from "node:crypto";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test } from "@playwright/test";

const e2eDir = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(e2eDir, "../..");

function captureTraffic(page) {
  const requests = [];
  const responses = [];
  let accessToken = null;

  page.on("request", (request) => {
    const url = new URL(request.url());
    if (!url.pathname.startsWith("/api/")) return;
    const authorization = request.headers().authorization;
    if (authorization?.startsWith("Bearer ")) accessToken = authorization.slice(7);
    const record = { method: request.method(), path: url.pathname };
    if (["/api/auth/register", "/api/auth/login"].includes(url.pathname) && request.method() === "POST") {
      const body = request.postDataJSON();
      record.payloadShapeValid = typeof body?.email === "string" && typeof body?.password === "string" &&
        (url.pathname !== "/api/auth/register" || typeof body?.full_name === "string");
    }
    if (url.pathname === "/api/consent" && request.method() === "PUT") {
      const body = request.postDataJSON();
      record.consentPurposes = body?.purposes;
    }
    if (url.pathname === "/api/predictions/run" && request.method() === "POST") {
      const body = request.postDataJSON();
      record.predictionIds = { survey_id: body?.survey_id, lifestyle_id: body?.lifestyle_id };
    }
    requests.push(record);
  });

  page.on("response", async (response) => {
    const request = response.request();
    const path = new URL(response.url()).pathname;
    if (path === "/api/predictions/run" && request.method() === "POST") {
      responses.push({ method: request.method(), path, status: response.status() });
      return;
    }
    if (path === "/api/me/data" && request.method() === "DELETE") {
      responses.push({ method: request.method(), path, status: response.status() });
      return;
    }
    if (request.method() !== "POST" || !["/api/surveys", "/api/lifestyle"].includes(path)) return;
    let id;
    try { id = (await response.json())?.id; } catch { /* deletion returns a different shape */ }
    responses.push({ method: request.method(), path, status: response.status(), id });
  });

  return { requests, responses, getAccessToken: () => accessToken };
}

function syntheticAccount() {
  return {
    fullName: "E2E Student",
    email: `student-${randomUUID()}@example.com`,
    password: randomBytes(24).toString("base64url"),
  };
}

async function register(page, account = syntheticAccount()) {
  await page.goto("/register");
  await page.getByLabel("Full name").fill(account.fullName);
  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Password").fill(account.password);
  await page.getByRole("button", { name: "Create account" }).click();
  const passwordField = page.getByLabel("Password");
  if (await passwordField.count()) await passwordField.fill("");
  await expect(page.getByRole("heading", { name: "Choose how your data is used" })).toBeVisible();
  return account;
}

async function saveConsent(page, { assessments, lifestyle = false }) {
  const choices = page.getByRole("checkbox");
  await choices.nth(0).setChecked(assessments);
  await choices.nth(1).setChecked(false);
  await choices.nth(2).setChecked(lifestyle);
  await choices.nth(3).setChecked(false);
  await page.getByRole("button", { name: "Save choices" }).click();
}

async function completeQuestionnaire(page, withLifestyle) {
  await expect(page.getByRole("heading", { name: "PHQ-9 mood check" })).toBeVisible();
  await page.getByRole("radio", { name: "Several days" }).first().check();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("heading", { name: "GAD-7 worry check" })).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();

  if (!withLifestyle) {
    await expect(page.getByRole("heading", { name: "Assessment-only check-in" })).toBeVisible();
    await page.getByRole("button", { name: "Save assessment" }).click();
    return;
  }

  await expect(page.getByRole("heading", { name: "A little about your routine" })).toBeVisible();
  await page.getByRole("button", { name: "Complete check-in" }).click();
}

async function openFocusDashboard(page) {
  // A full navigation exercises the HttpOnly-cookie session restore path and
  // then loads the existing protected local-focus page.
  await page.goto("/student/focus");
  await expect(page.getByRole("heading", { name: "Guardian dashboard" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Privacy dashboard" })).toBeVisible();
}

test("registers, logs out, logs in, and handles invalid credentials through the real API", async ({ page }) => {
  const traffic = captureTraffic(page);
  const account = await register(page);
  await saveConsent(page, { assessments: true });
  await openFocusDashboard(page);

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Password").fill(account.password);
  await page.getByRole("button", { name: "Sign in securely" }).click();
  const passwordField = page.getByLabel("Password");
  if (await passwordField.count()) await passwordField.fill("");
  await expect(page.getByRole("heading", { name: "A moment to reflect" })).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).click();
  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Password").fill("invalid-e2e-credential");
  await page.getByRole("button", { name: "Sign in securely" }).click();
  await page.getByLabel("Password").fill("");
  await expect(page.getByText("Incorrect email or password.", { exact: true })).toBeVisible();
  expect(traffic.requests.filter(({ path }) => path === "/api/auth/register")).toHaveLength(1);
  expect(traffic.requests.find(({ path }) => path === "/api/auth/register")?.payloadShapeValid).toBe(true);
  const loginRequests = traffic.requests.filter(({ path }) => path === "/api/auth/login");
  expect(loginRequests).toHaveLength(2);
  expect(loginRequests.every(({ payloadShapeValid }) => payloadShapeValid)).toBe(true);
});

test("keyboard users enter GAD-7 at its heading and can change labelled answers", async ({ page }) => {
  await register(page);
  await saveConsent(page, { assessments: true });
  const first = page.getByRole("group", { name: "1. Little interest or pleasure in doing things" });
  await first.getByRole("radio", { name: "Not at all" }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(first.getByRole("radio", { name: "Several days" })).toBeChecked();
  for (let i = 0; i < 9; i++) await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: "Continue" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "GAD-7 worry check" })).toBeFocused();
  await page.keyboard.press("Tab");
  const group = page.getByRole("group", { name: "1. Feeling nervous, anxious, or on edge" });
  await expect(group.getByRole("radio", { name: "Not at all", checked: true })).toBeFocused();
  for (const name of ["Several days", "Often", "Nearly daily"]) {
    await page.keyboard.press("ArrowRight");
    await expect(group.getByRole("radio", { name, checked: true })).toBeFocused();
    await expect(group.getByRole("radio", { checked: true })).toHaveCount(1);
  }
  await page.keyboard.press("Tab");
  const next = page.getByRole("group", { name: "2. Not being able to stop or control worrying" });
  await expect(next.getByRole("radio", { name: "Not at all", checked: true })).toBeFocused();
});

test("saves an assessment with assessment-only consent and makes no lifestyle or prediction request", async ({ page }) => {
  const traffic = captureTraffic(page);
  await register(page);
  await saveConsent(page, { assessments: true, lifestyle: false });
  expect(traffic.requests.find(({ path, method }) => path === "/api/consent" && method === "PUT")?.consentPurposes).toEqual({
    wellbeing_assessments: true,
    device_usage: false,
    journal_lifestyle: false,
    cloud_companion: false,
  });
  await completeQuestionnaire(page, false);

  await expect(page.getByRole("heading", { name: "Your assessment was saved" })).toBeVisible();
  await expect(page.getByText("Your assessment was saved. Lifestyle details were not sent, and no new prediction was requested because separate lifestyle permission was not granted.")).toBeVisible();
  await expect(page.getByText("PHQ-9 self-reported total")).toBeVisible();
  await expect(page.getByText("GAD-7 self-reported total")).toBeVisible();
  await expect(page.getByText("1", { exact: true })).toBeVisible();
  await expect(page.getByText("0", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "New model-generated indicators for this check-in" })).toHaveCount(0);

  const submitted = traffic.requests.filter(({ method, path }) => method === "POST" && ["/api/surveys", "/api/lifestyle", "/api/predictions/run"].includes(path));
  expect(submitted.map(({ path }) => path)).toEqual(["/api/surveys"]);
  expect(traffic.responses.find(({ path }) => path === "/api/surveys")?.status).toBe(200);
});

test("binds prediction request to this check-in and displays the safe no-approved-model outcome", async ({ page }) => {
  const traffic = captureTraffic(page);
  await register(page);
  await saveConsent(page, { assessments: true, lifestyle: true });
  await completeQuestionnaire(page, true);

  await expect(page.getByRole("heading", { name: "Your assessment was saved" })).toBeVisible();
  await expect(page.getByText("Your assessment and lifestyle details were saved. A new prediction was not returned for this submission.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "New model-generated indicators for this check-in" })).toHaveCount(0);
  const surveyId = traffic.responses.find(({ path }) => path === "/api/surveys")?.id;
  const lifestyleId = traffic.responses.find(({ path }) => path === "/api/lifestyle")?.id;
  expect(Number.isInteger(surveyId)).toBe(true);
  expect(Number.isInteger(lifestyleId)).toBe(true);
  expect(traffic.requests.find(({ path }) => path === "/api/predictions/run")?.predictionIds).toEqual({
    survey_id: surveyId,
    lifestyle_id: lifestyleId,
  });
  expect(traffic.responses.find(({ path }) => path === "/api/surveys")?.status).toBe(200);
  expect(traffic.responses.find(({ path }) => path === "/api/lifestyle")?.status).toBe(200);
  expect(traffic.responses.find(({ path }) => path === "/api/predictions/run")?.status).toBe(503);
  expect(traffic.requests.some(({ path }) => path === "/api/predictions/run")).toBe(true);
});

test("deletes data only after confirmation and the backend rejects the old session", async ({ page }) => {
  const traffic = captureTraffic(page);
  await register(page);
  await saveConsent(page, { assessments: false });
  await openFocusDashboard(page);
  const oldAccessToken = traffic.getAccessToken();
  expect(typeof oldAccessToken).toBe("string");

  await page.getByRole("button", { name: "Delete my data" }).click();
  await expect(page.getByRole("alertdialog", { name: "Confirm data deletion" })).toBeVisible();
  await page.getByRole("button", { name: "Cancel" }).click();
  expect(traffic.requests.filter(({ path }) => path === "/api/me/data")).toHaveLength(0);

  await page.getByRole("button", { name: "Delete my data" }).click();
  await page.getByRole("button", { name: "Permanently delete data" }).click();
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
  expect(traffic.responses.find(({ path }) => path === "/api/me/data")?.status).toBe(200);

  const oldSessionStatus = await page.evaluate(async (token) => {
    const response = await fetch("/api/me/summary", { headers: { Authorization: `Bearer ${token}` } });
    return response.status;
  }, oldAccessToken);
  expect(oldSessionStatus).toBe(401);
});

test("shows deletion failure and keeps the authenticated session when the isolated backend rejects deletion", async ({ page }) => {
  const traffic = captureTraffic(page);
  await register(page);
  await saveConsent(page, { assessments: false });
  await openFocusDashboard(page);

  execFileSync(process.env.E2E_PYTHON || "python", [
    resolve(e2eDir, "database_guard.py"), "fail-delete",
  ], { cwd: repoRoot, env: process.env, stdio: "ignore" });

  await page.getByRole("button", { name: "Delete my data" }).click();
  await page.getByRole("button", { name: "Permanently delete data" }).click();
  await expect(page.getByRole("alert")).toHaveText("The server could not confirm deletion. Your local data and session were kept; please retry.");
  await expect(page.getByRole("alertdialog", { name: "Confirm data deletion" })).toBeVisible();
  expect(traffic.responses.find(({ path }) => path === "/api/me/data")?.status).toBe(500);

  await page.getByRole("button", { name: "Cancel" }).click();
  await page.reload();
  await expect(page.getByRole("heading", { name: "Guardian dashboard" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Privacy dashboard" })).toBeVisible();
  expect(traffic.requests.some(({ path }) => path === "/api/auth/refresh")).toBe(true);
});

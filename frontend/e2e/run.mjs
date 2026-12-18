import { spawn } from "node:child_process";
import { createServer } from "node:net";
import { randomBytes } from "node:crypto";
import { mkdtemp, mkdir, realpath, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { dirname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const e2eDir = dirname(fileURLToPath(import.meta.url));
const frontendDir = resolve(e2eDir, "..");
const repoRoot = resolve(frontendDir, "..");
const tempParent = await realpath(tmpdir());
const tempRoot = await mkdtemp(join(tempParent, "mindful-ai-e2e-"));
const resolvedTempRoot = await realpath(tempRoot);
const children = new Set();
let shuttingDown = false;

function assertWithin(parent, child) {
  const rel = relative(parent, child);
  if (!rel || rel === ".." || rel.startsWith(`..${sep}`) || resolve(parent, rel) !== child) {
    throw new Error("Refusing to use or remove a path outside the E2E temporary directory.");
  }
}

function getPythonCommand() {
  return process.env.E2E_PYTHON || process.env.PYTHON || "python";
}

function spawnTracked(command, args, options) {
  const child = spawn(command, args, { stdio: "ignore", windowsHide: true, ...options });
  child.once("error", (error) => { child.spawnError = error; });
  children.add(child);
  child.once("close", () => children.delete(child));
  return child;
}

async function stopChild(child) {
  if (!child || child.exitCode !== null || child.signalCode !== null) return;
  await new Promise((resolveClose) => {
    const timer = setTimeout(() => {
      child.kill("SIGKILL");
      resolveClose();
    }, 5_000);
    child.once("close", () => {
      clearTimeout(timer);
      resolveClose();
    });
    child.kill("SIGTERM");
  });
}

async function getFreePort() {
  const server = createServer();
  await new Promise((resolveListen, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", resolveListen);
  });
  const { port } = server.address();
  await new Promise((resolveClose, reject) => server.close((error) => error ? reject(error) : resolveClose()));
  return port;
}

async function waitReady(url, child, label) {
  const deadline = Date.now() + 90_000;
  while (Date.now() < deadline) {
    if (child.spawnError) throw new Error(`${label} could not be started.`);
    if (child.exitCode !== null || child.signalCode !== null) {
      throw new Error(`${label} exited before its readiness check passed.`);
    }
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(2_000) });
      if (response.ok) return;
    } catch {
      // Retry only until the explicit readiness deadline.
    }
    await new Promise((resolveWait) => setTimeout(resolveWait, 250));
  }
  throw new Error(`${label} did not become ready before the deadline.`);
}

async function runPlaywright(env) {
  const cli = join(frontendDir, "node_modules", "@playwright", "test", "cli.js");
  const child = spawn(process.execPath, [cli, "test", "--config=playwright.config.js"], {
    cwd: frontendDir,
    env,
    stdio: "inherit",
    windowsHide: true,
  });
  children.add(child);
  child.once("close", () => children.delete(child));
  const exitCode = await new Promise((resolveExit, reject) => {
    child.once("error", reject);
    child.once("close", (code) => resolveExit(code ?? 1));
  });
  if (exitCode !== 0) throw new Error(`Browser E2E tests exited with status ${exitCode}.`);
}

for (const signal of ["SIGINT", "SIGTERM"]) {
  process.once(signal, () => {
    shuttingDown = true;
    for (const child of children) child.kill("SIGTERM");
  });
}

try {
  const databasePath = join(resolvedTempRoot, "e2e.sqlite3");
  const modelDir = join(resolvedTempRoot, "empty-model-dir");
  assertWithin(resolvedTempRoot, databasePath);
  assertWithin(resolvedTempRoot, modelDir);
  await mkdir(modelDir);

  const databaseUrl = `sqlite:///${databasePath.replaceAll("\\", "/")}`;
  const backendPort = await getFreePort();
  let frontendPort = await getFreePort();
  while (frontendPort === backendPort) frontendPort = await getFreePort();
  const backendUrl = `http://127.0.0.1:${backendPort}`;
  const frontendUrl = `http://127.0.0.1:${frontendPort}`;
  const environment = {
    ...process.env,
    DATABASE_URL: databaseUrl,
    E2E_TMP_ROOT: resolvedTempRoot,
    E2E_PYTHON: getPythonCommand(),
    ENVIRONMENT: "test",
    SECRET_KEY: randomBytes(48).toString("base64url"),
    PSEUDONYM_SALT: randomBytes(48).toString("base64url"),
    MODEL_DIR: modelDir,
    MODEL_GOVERNANCE_PUBLIC_KEY_PATH: "",
    CORS_ORIGINS: frontendUrl,
    SMTP_HOST: "",
    SMTP_USERNAME: "",
    SMTP_PASSWORD: "",
    SMTP_SENDER: "",
    PASSWORD_RESET_URL: "",
    VITE_API_PROXY_TARGET: backendUrl,
    E2E_FRONTEND_URL: frontendUrl,
    E2E_BACKEND_URL: backendUrl,
    PLAYWRIGHT_BROWSERS_PATH: process.env.PLAYWRIGHT_BROWSERS_PATH || join(frontendDir, ".playwright-browsers"),
  };

  const guard = spawn(getPythonCommand(), [join(frontendDir, "e2e", "database_guard.py"), "init"], {
    cwd: repoRoot,
    env: environment,
    stdio: ["ignore", "ignore", "inherit"],
    windowsHide: true,
  });
  const guardCode = await new Promise((resolveExit, reject) => {
    guard.once("error", reject);
    guard.once("close", (code) => resolveExit(code ?? 1));
  });
  if (guardCode !== 0) throw new Error("Dedicated E2E database initialization failed its safety guard.");

  const backend = spawnTracked(getPythonCommand(), [
    "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", String(backendPort), "--no-access-log", "--log-level", "warning",
  ], { cwd: repoRoot, env: environment });
  await waitReady(`${backendUrl}/api/ready`, backend, "FastAPI");

  const vite = spawnTracked(process.execPath, [
    join(frontendDir, "node_modules", "vite", "bin", "vite.js"),
    "--host", "127.0.0.1", "--port", String(frontendPort), "--strictPort",
  ], { cwd: frontendDir, env: environment });
  await waitReady(frontendUrl, vite, "Vite frontend");

  if (shuttingDown) throw new Error("E2E run interrupted.");
  await runPlaywright(environment);
} catch (error) {
  // No process output or request data is included here; failures are summarized safely.
  process.stderr.write(`Browser E2E setup or run failed: ${error.message}\n`);
  process.exitCode = 1;
} finally {
  await Promise.all([...children].map(stopChild));
  const finalRoot = await realpath(resolvedTempRoot);
  assertWithin(tempParent, finalRoot);
  if (!finalRoot.startsWith(`${tempParent}${sep}`)) {
    throw new Error("Refusing to clean an E2E directory outside the operating-system temp directory.");
  }
  await rm(finalRoot, { recursive: true, force: false });
}

import axios from "axios";
import { afterEach, describe, expect, it, vi } from "vitest";

describe("web session refresh during a protected request", () => {
  const originalAdapter = axios.defaults.adapter;

  afterEach(() => {
    axios.defaults.adapter = originalAdapter;
    sessionStorage.clear();
    vi.resetModules();
  });

  it.each(["network", "server"])("keeps the session on a %s refresh failure", async (failure) => {
    axios.defaults.adapter = (config) => {
      if (config.url === "/auth/refresh") {
        return Promise.reject(failure === "network"
          ? { config, message: "Offline" }
          : { config, response: { status: 503 } });
      }
      return Promise.reject({ config, response: { status: 401 } });
    };
    const { api, setAccessToken } = await import("./api");
    setAccessToken("existing-access");
    sessionStorage.setItem("mindful_user", '{"email":"student@example.com"}');

    await expect(api.delete("/me/data")).rejects.toBeDefined();
    expect(sessionStorage.getItem("mindful_user")).toContain("student@example.com");
  });
});

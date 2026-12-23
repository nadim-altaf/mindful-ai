import axios from "axios";

let accessToken = null;
let refreshInFlight = null;
let sessionGeneration = 0;

export const setAccessToken = (token) => {
  accessToken = token || null;
  sessionGeneration += 1;
};

export const clearAccessToken = () => {
  accessToken = null;
  sessionGeneration += 1;
};

export const currentSessionGeneration = () => sessionGeneration;

const refreshClient = axios.create({
  baseURL: "/api",
  timeout: 15000,
  withCredentials: true,
});

export const api = axios.create({
  baseURL: "/api",
  timeout: 15000,
  withCredentials: true,
});

function clearStoredProfile() {
  clearAccessToken();
  sessionStorage.removeItem("mindful_token"); // remove tokens written by older versions
  sessionStorage.removeItem("mindful_user");
}

export async function refreshWebSession() {
  if (!refreshInFlight) {
    const generation = sessionGeneration;
    refreshInFlight = refreshClient
      .post("/auth/refresh")
      .then(({ data }) => {
        if (generation !== sessionGeneration) {
          throw new Error("The browser session changed during refresh.");
        }
        accessToken = data.access_token || null;
        sessionGeneration += 1;
        return data;
      })
      .finally(() => {
        refreshInFlight = null;
      });
  }
  return refreshInFlight;
}

api.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const config = error.config;
    if (error.response?.status !== 401 || !config || config.skipAuthRefresh) {
      return Promise.reject(error);
    }

    const authRequest = /\/auth\/(login|register|mobile\/login|mobile\/register|refresh|logout|password-reset\/request|password-reset\/confirm)/.test(config.url || "");
    if (authRequest || config._authRetried) return Promise.reject(error);

    config._authRetried = true;
    const generation = sessionGeneration;
    try {
      const session = await refreshWebSession();
      config.headers = config.headers || {};
      config.headers.Authorization = `Bearer ${session.access_token}`;
      return api(config);
    } catch (refreshError) {
      // A network or server outage does not establish that the session is invalid.
      if (generation === sessionGeneration && refreshError.response?.status === 401) {
        clearStoredProfile();
        if (window.location.pathname !== "/login" && window.location.pathname !== "/register") {
          window.location.href = "/login";
        }
      }
      return Promise.reject(refreshError);
    }
  }
);

export const friendlyError = (error) =>
  error.response?.data?.detail || "Something went wrong. Please try again.";

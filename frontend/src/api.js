import axios from "axios";

export const api = axios.create({ baseURL: "/api", timeout: 15000 });

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem("mindful_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      sessionStorage.removeItem("mindful_token");
      sessionStorage.removeItem("mindful_user");
      window.location.href = "/login";
    }
    return Promise.reject(error);
  }
);

export const friendlyError = (error) =>
  error.response?.data?.detail || "Something went wrong. Please try again.";

import { createContext, useContext, useMemo, useState } from "react";
import { api } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => JSON.parse(sessionStorage.getItem("mindful_user") || "null"));

  async function login(email, password) {
    const { data } = await api.post("/auth/login", { email, password });
    const profile = { role: data.role, email };
    sessionStorage.setItem("mindful_token", data.access_token);
    sessionStorage.setItem("mindful_user", JSON.stringify(profile));
    setUser(profile);
  }

  async function register(payload) {
    const { data } = await api.post("/auth/register", payload);
    const profile = { role: data.role, email: payload.email, full_name: payload.full_name };
    sessionStorage.setItem("mindful_token", data.access_token);
    sessionStorage.setItem("mindful_user", JSON.stringify(profile));
    setUser(profile);
  }

  function logout() {
    sessionStorage.clear();
    setUser(null);
  }

  const value = useMemo(() => ({ user, login, register, logout }), [user]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);

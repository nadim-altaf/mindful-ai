import { createContext, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api, clearAccessToken, refreshWebSession, setAccessToken } from "./api";

const AuthContext = createContext(null);

function readStoredUser() {
  // Access tokens from older builds are deliberately not restored from JS storage.
  sessionStorage.removeItem("mindful_token");
  try {
    return JSON.parse(sessionStorage.getItem("mindful_user") || "null");
  } catch {
    sessionStorage.removeItem("mindful_user");
    return null;
  }
}

function storeProfile(profile) {
  sessionStorage.setItem("mindful_user", JSON.stringify(profile));
}

function clearLocalSession() {
  clearAccessToken();
  sessionStorage.removeItem("mindful_token");
  sessionStorage.removeItem("mindful_user");
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(readStoredUser);
  const sessionOperation = useRef(0);

  useEffect(() => {
    let active = true;
    const operation = ++sessionOperation.current;
    refreshWebSession()
      .then((session) => {
        if (!active || operation !== sessionOperation.current) return;
        const profile = { role: session.role, email: session.email };
        storeProfile(profile);
        setUser(profile);
      })
      .catch(() => {
        if (!active || operation !== sessionOperation.current) return;
        clearLocalSession();
        setUser(null);
      });
    return () => {
      active = false;
    };
    // Restore once per page load. Login itself establishes the in-memory token.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function login(email, password) {
    sessionOperation.current += 1;
    const { data } = await api.post("/auth/login", { email, password });
    const profile = { role: data.role, email };
    setAccessToken(data.access_token);
    storeProfile(profile);
    setUser(profile);
  }

  async function register(payload) {
    sessionOperation.current += 1;
    const { data } = await api.post("/auth/register", payload);
    const profile = { role: data.role, email: payload.email, full_name: payload.full_name };
    setAccessToken(data.access_token);
    storeProfile(profile);
    setUser(profile);
  }

  function logout() {
    // Drop the browser's access token and profile immediately; revoke the
    // HttpOnly refresh-cookie session on the server when the API is reachable.
    const request = api.post("/auth/logout", null, { skipAuthRefresh: true }).catch(() => undefined);
    sessionOperation.current += 1;
    clearLocalSession();
    setUser(null);
    return request;
  }

  function clearSessionAfterDataDeletion() {
    // The deletion endpoint has already revoked server sessions. Do not send a
    // second request with credentials that the server has just invalidated.
    sessionOperation.current += 1;
    clearLocalSession();
    setUser(null);
  }

  const value = useMemo(() => ({ user, login, register, logout, clearSessionAfterDataDeletion }), [user]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, tokenStorage } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => tokenStorage.getUser());
  const [loading, setLoading] = useState(() => Boolean(tokenStorage.getAccess()));

  const refreshProfile = useCallback(async () => {
    const token = tokenStorage.getAccess();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const res = await api.get("/auth/me");
      setUser(res.data);
      const refresh = tokenStorage.getRefresh();
      if (refresh) {
        tokenStorage.saveSession({ access_token: token, refresh_token: refresh, user: res.data });
      }
    } catch {
      tokenStorage.clear();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshProfile();
    const handleExpired = () => {
      tokenStorage.clear();
      setUser(null);
    };
    window.addEventListener("sentinel:auth-expired", handleExpired);
    return () => window.removeEventListener("sentinel:auth-expired", handleExpired);
  }, [refreshProfile]);

  const login = async (email, password) => {
    const res = await api.post("/auth/login", { email, password });
    tokenStorage.saveSession(res.data);
    setUser(res.data.user);
    return res.data.user;
  };

  const register = async (fullName, email, password) => {
    const res = await api.post("/auth/register", { full_name: fullName, email, password });
    tokenStorage.saveSession(res.data);
    setUser(res.data.user);
    return res.data.user;
  };

  const logout = async () => {
    const refresh = tokenStorage.getRefresh();
    try {
      if (tokenStorage.getAccess()) {
        await api.post("/auth/logout", { refresh_token: refresh });
      }
    } catch {
      // Clear local session regardless of network failure
    } finally {
      tokenStorage.clear();
      setUser(null);
    }
  };

  const canOperate = user?.role === "admin" || user?.role === "developer";
  const isAdmin = user?.role === "admin";

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refreshProfile, canOperate, isAdmin }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

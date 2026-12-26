import React, { createContext, useContext, useEffect, useState } from "react";
import {
  AUTH_EXPIRED_EVENT,
  abortInflightRequests,
  authApi,
  clearStoredTokens,
  getStoredTokens,
  resetLogoutState,
  setStoredTokens,
} from "../api/client";
import type { User, UserRole } from "../types/auth";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  login: (email: string, password: string, portalRole?: UserRole) => Promise<User>;
  register: (payload: {
    email: string;
    full_name: string;
    phone?: string;
    password: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const handleExpired = () => {
      clearStoredTokens();
      setUser(null);
    };
    window.addEventListener(AUTH_EXPIRED_EVENT, handleExpired);

    const { accessToken, refreshToken } = getStoredTokens();
    if (!accessToken && !refreshToken) {
      setIsLoading(false);
      return () => window.removeEventListener(AUTH_EXPIRED_EVENT, handleExpired);
    }
    authApi
      .me()
      .then((me) => setUser(me))
      .catch(() => {
        clearStoredTokens();
        setUser(null);
      })
      .finally(() => setIsLoading(false));

    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, handleExpired);
  }, []);

  async function login(email: string, password: string, portalRole?: UserRole): Promise<User> {
    resetLogoutState();
    const res = await authApi.login(email, password, portalRole);
    if (portalRole && res.user.role !== portalRole) {
      clearStoredTokens();
      setUser(null);
      throw new Error("This account does not belong to the selected portal.");
    }
    setStoredTokens(res.access_token, res.refresh_token);
    setUser(res.user);
    return res.user;
  }

  async function register(payload: {
    email: string;
    full_name: string;
    phone?: string;
    password: string;
  }): Promise<void> {
    await authApi.register(payload);
  }

  async function logout(): Promise<void> {
    const { accessToken, refreshToken } = getStoredTokens();
    abortInflightRequests();
    clearStoredTokens();
    setUser(null);
    try {
      if (accessToken || refreshToken) {
        await authApi.logout(refreshToken, accessToken);
      }
    } catch {
      // Local tokens are already cleared even if network logout fails
    } finally {
      resetLogoutState();
    }
  }

  return (
    <AuthContext.Provider value={{ user, isLoading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

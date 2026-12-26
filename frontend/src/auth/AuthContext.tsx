import React, { createContext, useContext, useEffect, useState } from "react";
import { authApi, clearStoredTokens, getStoredTokens, setStoredTokens } from "../api/client";
import type { User } from "../types/auth";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<User>;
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
    const { accessToken } = getStoredTokens();
    if (!accessToken) {
      setIsLoading(false);
      return;
    }
    authApi
      .me()
      .then((me) => setUser(me))
      .catch(() => {
        clearStoredTokens();
        setUser(null);
      })
      .finally(() => setIsLoading(false));
  }, []);

  async function login(email: string, password: string): Promise<User> {
    const res = await authApi.login(email, password);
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
    const { refreshToken } = getStoredTokens();
    try {
      await authApi.logout(refreshToken);
    } catch {
      // Clear local tokens even if network logout fails
    } finally {
      clearStoredTokens();
      setUser(null);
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

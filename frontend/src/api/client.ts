import type {
  AdminDashboardData,
  BackupEntry,
  InstructorDashboardData,
  StudentDashboardData,
  TokenResponse,
  User,
  UserRole,
} from "../types/auth";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1";

const ACCESS_KEY = "drivex_access_token";
const REFRESH_KEY = "drivex_refresh_token";

export function getStoredTokens(): { accessToken: string | null; refreshToken: string | null } {
  return {
    accessToken: localStorage.getItem(ACCESS_KEY),
    refreshToken: localStorage.getItem(REFRESH_KEY),
  };
}

export function setStoredTokens(accessToken: string, refreshToken: string): void {
  localStorage.setItem(ACCESS_KEY, accessToken);
  localStorage.setItem(REFRESH_KEY, refreshToken);
}

export function clearStoredTokens(): void {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

async function parseError(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") return data.detail;
    if (Array.isArray(data?.detail)) return data.detail.map((d: { msg: string }) => d.msg).join(", ");
  } catch {
    // ignore JSON parse failure
  }
  return `Request failed (${res.status})`;
}

let refreshPromise: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  if (refreshPromise) return refreshPromise;

  const { refreshToken } = getStoredTokens();
  if (!refreshToken) return null;

  refreshPromise = (async () => {
    try {
      const res = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!res.ok) {
        clearStoredTokens();
        return null;
      }
      const data = (await res.json()) as TokenResponse;
      setStoredTokens(data.access_token, data.refresh_token);
      return data.access_token;
    } catch {
      clearStoredTokens();
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

export async function apiFetchRaw(
  path: string,
  options: RequestInit = {},
  retryOnAuth = true
): Promise<Response> {
  const { accessToken } = getStoredTokens();
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  let res = await fetch(`${API_BASE}${path}`, { ...options, headers });

  if (res.status === 401 && retryOnAuth) {
    const newAccess = await refreshAccessToken();
    if (newAccess) {
      headers.set("Authorization", `Bearer ${newAccess}`);
      res = await fetch(`${API_BASE}${path}`, { ...options, headers });
    }
  }

  if (!res.ok) {
    throw new Error(await parseError(res));
  }
  return res;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  retryOnAuth = true
): Promise<T> {
  const res = await apiFetchRaw(path, options, retryOnAuth);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const authApi = {
  login: (email: string, password: string) =>
    apiRequest<TokenResponse>(
      "/auth/login",
      { method: "POST", body: JSON.stringify({ email, password }) },
      false
    ),
  register: (payload: { email: string; full_name: string; phone?: string; password: string }) =>
    apiRequest<User>("/auth/register", { method: "POST", body: JSON.stringify(payload) }, false),
  me: () => apiRequest<User>("/auth/me"),
  logout: (refreshToken: string | null) =>
    apiRequest<void>("/auth/logout", {
      method: "POST",
      body: JSON.stringify({ refresh_token: refreshToken }),
    }),
};

export const dashboardApi = {
  admin: () => apiRequest<AdminDashboardData>("/dashboards/admin"),
  instructor: () => apiRequest<InstructorDashboardData>("/dashboards/instructor"),
  student: () => apiRequest<StudentDashboardData>("/dashboards/student"),
};

export const adminApi = {
  listUsers: () => apiRequest<User[]>("/admin/users"),
  createUser: (payload: {
    email: string;
    full_name: string;
    phone?: string;
    password: string;
    role: UserRole;
  }) => apiRequest<User>("/admin/users", { method: "POST", body: JSON.stringify(payload) }),
  updateUser: (userId: number, payload: { role?: UserRole; is_active?: boolean }) =>
    apiRequest<User>(`/admin/users/${userId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  listBackups: () => apiRequest<BackupEntry[]>("/admin/backups"),
  createBackup: () => apiRequest<BackupEntry>("/admin/backups", { method: "POST" }),
};

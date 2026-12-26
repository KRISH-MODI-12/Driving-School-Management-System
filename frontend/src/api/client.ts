import type {
  AdminAnalyticsData,
  AdminDashboardData,
  AnalyticsRange,
  BackupEntry,
  InstructorAnalyticsData,
  InstructorDashboardData,
  StudentDashboardData,
  StudentPortalFullData,
  TokenResponse,
  User,
  UserRole,
} from "../types/auth";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1";

const ACCESS_KEY = "drivex_access_token";
const REFRESH_KEY = "drivex_refresh_token";
export const AUTH_EXPIRED_EVENT = "drivex:auth-expired";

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

function notifyAuthExpired(): void {
  clearStoredTokens();
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
  }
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
let isLoggingOut = false;
const inflightControllers = new Set<AbortController>();

export function abortInflightRequests(): void {
  isLoggingOut = true;
  for (const ctrl of inflightControllers) {
    ctrl.abort();
  }
  inflightControllers.clear();
}

export function resetLogoutState(): void {
  isLoggingOut = false;
}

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
  const isPublicOrLogout =
    path === "/auth/logout" || path === "/auth/login" || path === "/auth/register";
  if (isLoggingOut && !isPublicOrLogout) {
    throw new DOMException("Request cancelled during logout", "AbortError");
  }

  const { accessToken } = getStoredTokens();
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  const controller = new AbortController();
  const externalSignal = options.signal;
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort();
    } else {
      externalSignal.addEventListener("abort", () => controller.abort(), { once: true });
    }
  }
  if (!isPublicOrLogout) {
    inflightControllers.add(controller);
  }

  try {
    let res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
      signal: controller.signal,
    });

    if (res.status === 401 && retryOnAuth && !isLoggingOut) {
      const newAccess = await refreshAccessToken();
      if (newAccess && !isLoggingOut) {
        headers.set("Authorization", `Bearer ${newAccess}`);
        res = await fetch(`${API_BASE}${path}`, {
          ...options,
          headers,
          signal: controller.signal,
        });
        if (res.status === 401) {
          notifyAuthExpired();
        }
      } else if (!isLoggingOut) {
        notifyAuthExpired();
      }
    }

    if (!res.ok) {
      throw new Error(await parseError(res));
    }
    return res;
  } finally {
    inflightControllers.delete(controller);
  }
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
  login: (email: string, password: string, portalRole?: UserRole) =>
    apiRequest<TokenResponse>(
      "/auth/login",
      {
        method: "POST",
        body: JSON.stringify({
          email,
          password,
          ...(portalRole ? { portal_role: portalRole } : {}),
        }),
      },
      false
    ),
  register: (payload: { email: string; full_name: string; phone?: string; password: string }) =>
    apiRequest<User>("/auth/register", { method: "POST", body: JSON.stringify(payload) }, false),
  me: () => apiRequest<User>("/auth/me"),
  logout: (refreshToken: string | null, accessToken?: string | null) =>
    apiRequest<void>(
      "/auth/logout",
      {
        method: "POST",
        headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : undefined,
        body: JSON.stringify({ refresh_token: refreshToken }),
      },
      false
    ),
};

export const dashboardApi = {
  admin: () => apiRequest<AdminDashboardData>("/dashboards/admin"),
  adminAnalytics: (range: AnalyticsRange = "6m") =>
    apiRequest<AdminAnalyticsData>(`/dashboards/admin/analytics?range=${range}`),
  instructor: () => apiRequest<InstructorDashboardData>("/dashboards/instructor"),
  instructorAnalytics: (range: AnalyticsRange = "6m") =>
    apiRequest<InstructorAnalyticsData>(`/dashboards/instructor/analytics?range=${range}`),
  student: () => apiRequest<StudentDashboardData>("/dashboards/student"),
  studentPortal: () => apiRequest<StudentPortalFullData>("/dashboards/student/portal"),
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

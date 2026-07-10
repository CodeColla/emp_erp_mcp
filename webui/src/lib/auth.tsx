import { createContext, useContext, useState, type ReactNode } from "react";
import api, { TOKEN_KEY, USER_KEY, clearAuth } from "./api";

export interface AuthUser {
  email: string;
  role: "admin" | "hr" | "payroll_admin" | "employee";
  employee_id: number | null;
}

interface AuthContextValue {
  user: AuthUser | null;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function loadUser(): AuthUser | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw && localStorage.getItem(TOKEN_KEY) ? (JSON.parse(raw) as AuthUser) : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(loadUser);

  const login = async (email: string, password: string) => {
    // OAuth2 password flow: form-encoded username/password
    const body = new URLSearchParams({ username: email, password });
    const { data } = await api.post("/auth/login", body, {
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
    });
    const nextUser: AuthUser = {
      email: data.email,
      role: data.role,
      employee_id: data.employee_id,
    };
    localStorage.setItem(TOKEN_KEY, data.access_token);
    localStorage.setItem(USER_KEY, JSON.stringify(nextUser));
    setUser(nextUser);
  };

  const logout = () => {
    clearAuth();
    setUser(null);
    window.location.href = "/login";
  };

  return <AuthContext.Provider value={{ user, login, logout }}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

/** Roles allowed to see compensation data — mirror of the API's RBAC. The API
 * is the enforcement point; this only controls what the UI offers. */
export const PAYROLL_ROLES = ["admin", "hr", "payroll_admin"] as const;

import { createContext, useContext, useState, type ReactNode } from "react";
import api, { TOKEN_KEY, USER_KEY, clearAuth } from "./api";

export type Role = "admin" | "hr" | "payroll_admin" | "facilities" | "employee";

export interface AuthUser {
  email: string;
  role: Role; // primary, for display
  roles: Role[]; // full set — drives workspace access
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
    if (!raw || !localStorage.getItem(TOKEN_KEY)) return null;
    const u = JSON.parse(raw) as AuthUser;
    if (!u.roles) u.roles = [u.role]; // tolerate older stored shape
    return u;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(loadUser);

  const login = async (email: string, password: string) => {
    const body = new URLSearchParams({ username: email, password });
    const { data } = await api.post("/auth/login", body, {
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
    });
    const nextUser: AuthUser = {
      email: data.email,
      role: data.role,
      roles: data.roles ?? [data.role],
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

export function hasRole(user: AuthUser | null, ...roles: Role[]): boolean {
  if (!user) return false;
  if (user.roles.includes("admin")) return true;
  return roles.some((r) => user.roles.includes(r));
}

/** Roles allowed to see compensation data — mirror of the API's RBAC. */
export const PAYROLL_ROLES: Role[] = ["admin", "hr", "payroll_admin"];

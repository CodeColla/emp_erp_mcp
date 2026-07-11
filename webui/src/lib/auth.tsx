import { createContext, useContext, useState, type ReactNode } from "react";
import api, { TOKEN_KEY, USER_KEY, clearAuth } from "./api";

export type Role = "super_admin" | "admin" | "hr" | "payroll_admin" | "facilities" | "employee";

export interface OrgRef { id: number; name: string; roles: Role[] }

export interface AuthUser {
  email: string;
  org_id: number | null;
  org_name: string | null;
  role: Role;
  roles: Role[];
  employee_id: number | null;
  organizations: OrgRef[];
}

interface AuthContextValue {
  user: AuthUser | null;
  login: (email: string, password: string) => Promise<void>;
  signup: (email: string, password: string, org: Record<string, string>) => Promise<void>;
  switchOrg: (orgId: number) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function toUser(data: any): AuthUser {
  return {
    email: data.email,
    org_id: data.org_id ?? null,
    org_name: data.org_name ?? null,
    role: data.role,
    roles: data.roles ?? [data.role],
    employee_id: data.employee_id ?? null,
    organizations: data.organizations ?? [],
  };
}

function persist(data: any): AuthUser {
  const u = toUser(data);
  localStorage.setItem(TOKEN_KEY, data.access_token);
  localStorage.setItem(USER_KEY, JSON.stringify(u));
  return u;
}

function loadUser(): AuthUser | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    if (!raw || !localStorage.getItem(TOKEN_KEY)) return null;
    return JSON.parse(raw) as AuthUser;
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
    setUser(persist(data));
  };

  const signup = async (email: string, password: string, org: Record<string, string>) => {
    const { data } = await api.post("/auth/signup", { email, password, organization: org });
    setUser(persist(data));
  };

  const switchOrg = async (orgId: number) => {
    const { data } = await api.post("/auth/switch-org", { org_id: orgId });
    setUser(persist(data));
    window.location.href = "/"; // reload into the newly-active org
  };

  const logout = () => {
    clearAuth();
    setUser(null);
    window.location.href = "/login";
  };

  return (
    <AuthContext.Provider value={{ user, login, signup, switchOrg, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

const SUPERUSER: Role[] = ["super_admin", "admin"];

export function hasRole(user: AuthUser | null, ...roles: Role[]): boolean {
  if (!user) return false;
  if (user.roles.some((r) => SUPERUSER.includes(r))) return true;
  return roles.some((r) => user.roles.includes(r));
}

export function isSuperAdmin(user: AuthUser | null): boolean {
  return !!user && user.roles.some((r) => SUPERUSER.includes(r));
}

/** Roles allowed to see compensation data — mirror of the API's RBAC. */
export const PAYROLL_ROLES: Role[] = ["super_admin", "admin", "hr", "payroll_admin"];

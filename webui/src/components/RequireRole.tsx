import { Navigate, Outlet } from "react-router-dom";
import { useAuth, type AuthUser } from "../lib/auth";

/** Route-level role gate — the API enforces the real RBAC; this only stops
 * users landing on pages that would just show 403s. */
export default function RequireRole({ roles }: { roles: AuthUser["role"][] }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (!roles.includes(user.role)) {
    return <Navigate to={user.role === "employee" ? "/me" : "/"} replace />;
  }
  return <Outlet />;
}

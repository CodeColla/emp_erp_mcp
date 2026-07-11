import { Navigate, Outlet } from "react-router-dom";
import { useAuth, hasRole, type Role } from "../lib/auth";
import { availableWorkspaces } from "../lib/workspaces";

/** Route-level role gate — the API enforces the real RBAC; this only stops
 * users landing on pages that would just show 403s. */
export default function RequireRole({ roles }: { roles: Role[] }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (!hasRole(user, ...roles)) {
    const home = availableWorkspaces(user)[0]?.home ?? "/me";
    return <Navigate to={home} replace />;
  }
  return <Outlet />;
}

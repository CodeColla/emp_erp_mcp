import {
  LayoutDashboard, Users, FileCheck2, ClipboardList, CalendarDays,
  CalendarCheck, Building2, BarChart3, Sparkles, Wrench, Boxes, Store,
  MapPin, Wallet, Receipt, ShieldCheck, FileText, UserRound, FolderUp,
  ListChecks, type LucideIcon,
} from "lucide-react";
import type { AuthUser, Role } from "./auth";

export type WorkspaceId = "hr" | "fac" | "pay" | "portal";

export interface NavItem {
  label: string;
  path: string;
  icon: LucideIcon;
  badge?: "docsQueue" | "leaveQueue"; // dynamic count keys resolved in the Sidebar
}

export interface Workspace {
  id: WorkspaceId;
  label: string;
  description: string;
  accent: string; // dot color (design's workspace accents)
  grantedBy: Role[]; // roles that unlock this workspace (admin unlocks all staff ws)
  home: string;
  nav: NavItem[];
}

export const WORKSPACES: Workspace[] = [
  {
    id: "hr",
    label: "HR",
    description: "People, documents, onboarding, leave",
    accent: "#3B52E0",
    grantedBy: ["hr"],
    home: "/hr/dashboard",
    nav: [
      { label: "Dashboard", path: "/hr/dashboard", icon: LayoutDashboard },
      { label: "Employees", path: "/hr/employees", icon: Users },
      { label: "Documents", path: "/hr/documents", icon: FileCheck2, badge: "docsQueue" },
      { label: "Onboarding", path: "/hr/onboarding", icon: ClipboardList },
      { label: "Leave", path: "/hr/leave", icon: CalendarDays, badge: "leaveQueue" },
      { label: "Attendance", path: "/hr/attendance", icon: CalendarCheck },
      { label: "Organization", path: "/hr/organization", icon: Building2 },
      { label: "Reports", path: "/hr/reports", icon: BarChart3 },
      { label: "AI Assistant", path: "/hr/assistant", icon: Sparkles },
    ],
  },
  {
    id: "fac",
    label: "Facilities",
    description: "Premises, maintenance, assets, vendors",
    accent: "#12805C",
    grantedBy: ["facilities"],
    home: "/fac/dashboard",
    nav: [
      { label: "Dashboard", path: "/fac/dashboard", icon: LayoutDashboard },
      { label: "Maintenance", path: "/fac/maintenance", icon: Wrench },
      { label: "Assets & Inventory", path: "/fac/assets", icon: Boxes },
      { label: "Vendors & AMCs", path: "/fac/vendors", icon: Store },
      { label: "Premises & Seating", path: "/fac/premises", icon: MapPin },
      { label: "Reports", path: "/fac/reports", icon: BarChart3 },
    ],
  },
  {
    id: "pay",
    label: "Payroll",
    description: "Salary, runs, statutory, payslips",
    accent: "#6B4BD6",
    grantedBy: ["payroll_admin"],
    home: "/pay/dashboard",
    nav: [
      { label: "Dashboard", path: "/pay/dashboard", icon: LayoutDashboard },
      { label: "Payroll Runs", path: "/pay/runs", icon: Wallet },
      { label: "Salary Structures", path: "/pay/salary", icon: FileText },
      { label: "Statutory", path: "/pay/statutory", icon: ShieldCheck },
      { label: "Payslips", path: "/pay/payslips", icon: Receipt },
      { label: "Reports", path: "/pay/reports", icon: BarChart3 },
    ],
  },
  {
    id: "portal",
    label: "Employee self-service",
    description: "Your profile, documents, onboarding, leave",
    accent: "#A3AAB6",
    grantedBy: [], // granted by having a linked employee record, not a role
    home: "/me",
    nav: [
      { label: "My Profile", path: "/me", icon: UserRound },
      { label: "My Documents", path: "/me/documents", icon: FolderUp },
      { label: "My Onboarding", path: "/me/onboarding", icon: ListChecks },
      { label: "My Leave", path: "/me/leave", icon: CalendarDays },
    ],
  },
];

const BY_ID: Record<WorkspaceId, Workspace> = Object.fromEntries(
  WORKSPACES.map((w) => [w.id, w]),
) as Record<WorkspaceId, Workspace>;

export function getWorkspace(id: WorkspaceId): Workspace {
  return BY_ID[id];
}

/** Workspaces this user may open (admin unlocks all staff workspaces; a linked
 * employee record unlocks the self-service portal). */
export function availableWorkspaces(user: AuthUser | null): Workspace[] {
  if (!user) return [];
  const isAdmin = user.roles.includes("admin") || user.roles.includes("super_admin");
  return WORKSPACES.filter((w) => {
    if (w.id === "portal") return user.employee_id != null;
    return isAdmin || w.grantedBy.some((r) => user.roles.includes(r));
  });
}

/** Derive the active workspace from the URL path. */
export function workspaceForPath(pathname: string): WorkspaceId {
  if (pathname.startsWith("/fac")) return "fac";
  if (pathname.startsWith("/pay")) return "pay";
  if (pathname.startsWith("/me")) return "portal";
  return "hr";
}

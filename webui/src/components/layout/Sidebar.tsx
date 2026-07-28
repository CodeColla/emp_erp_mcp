import { NavLink } from "react-router-dom";
import { Settings, UsersRound, ScrollText, Building, type LucideIcon } from "lucide-react";
import { cn } from "../../lib/utils";
import { useAuth, isSuperAdmin } from "../../lib/auth";
import { getWorkspace, type WorkspaceId, type NavItem } from "../../lib/workspaces";
import { useDocumentQueue } from "../../hooks/useDocuments";
import { useLeaveApprovals } from "../../hooks/useLeaves";

const ADMIN_NAV: { label: string; path: string; icon: LucideIcon }[] = [
  { label: "Users & Roles", path: "/admin/users", icon: UsersRound },
  { label: "Settings", path: "/admin/settings", icon: Settings },
  { label: "Company profile", path: "/admin/company", icon: Building },
  { label: "Audit Log", path: "/admin/audit", icon: ScrollText },
];

function itemClass(isActive: boolean) {
  return cn(
    "flex items-center gap-3 px-3 py-2 rounded-lg text-[13px] font-medium transition-colors relative",
    isActive
      ? "bg-primary-tint text-primary"
      : "text-muted hover:bg-surface-2 hover:text-ink",
  );
}

function Item({ item, badge }: { item: NavItem; badge?: number }) {
  const Icon = item.icon;
  return (
    <NavLink to={item.path} end={item.path.split("/").length <= 2} className={({ isActive }) => itemClass(isActive)}>
      {({ isActive }) => (
        <>
          {isActive && <span className="absolute left-0 top-1/2 -translate-y-1/2 w-[3px] h-4 rounded-r bg-primary" />}
          <Icon size={17} />
          <span className="flex-1">{item.label}</span>
          {badge != null && badge > 0 && (
            <span className="text-[11px] font-semibold bg-primary text-white px-1.5 py-0.5 rounded-full">{badge}</span>
          )}
        </>
      )}
    </NavLink>
  );
}

export default function Sidebar({ activeWorkspace }: { activeWorkspace: WorkspaceId }) {
  const { user } = useAuth();
  const ws = getWorkspace(activeWorkspace);
  const showAdmin = isSuperAdmin(user);

  // Live pending-documents count for the HR "Documents" badge.
  const { data: queue } = useDocumentQueue(activeWorkspace === "hr");
  const docsCount = queue?.length ?? 0;
  // Pending leave decisions the signed-in user is actually allowed to make.
  const { data: leaveQueue } = useLeaveApprovals(activeWorkspace === "hr");
  const leaveCount = leaveQueue?.length ?? 0;

  return (
    <aside className="w-[236px] bg-surface border-r border-line flex flex-col flex-shrink-0">
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto su-sc">
        {ws.nav.map((item) => (
          <Item key={item.path} item={item} badge={item.badge === "docsQueue" ? docsCount : item.badge === "leaveQueue" ? leaveCount : undefined} />
        ))}

        {showAdmin && (
          <>
            <p className="px-3 pt-5 pb-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-faint">
              Administration
            </p>
            {ADMIN_NAV.map((item) => (
              <Item key={item.path} item={item} />
            ))}
          </>
        )}
      </nav>
    </aside>
  );
}

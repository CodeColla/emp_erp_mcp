import { Moon, Search, Sun, LogOut } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { useTheme } from "../../lib/theme";
import { initials } from "../../lib/utils";
import WorkspaceSwitcher from "./WorkspaceSwitcher";
import OrgSwitcher from "./OrgSwitcher";
import type { WorkspaceId } from "../../lib/workspaces";

const ROLE_LABEL: Record<string, string> = {
  admin: "Admin", hr: "HR", payroll_admin: "Payroll", facilities: "Facilities", employee: "Employee",
};

export default function TopBar({ activeWorkspace }: { activeWorkspace: WorkspaceId }) {
  const { user, logout } = useAuth();
  const { theme, toggle } = useTheme();

  return (
    <header className="h-14 flex items-center gap-3 px-4 border-b border-line bg-surface flex-shrink-0">
      {/* Logo */}
      <div className="flex items-center gap-2.5 pr-1">
        <div className="w-7 h-7 rounded-lg bg-primary grid grid-cols-2 grid-rows-2 gap-0.5 place-content-center p-1.5">
          <span className="w-1 h-1 rounded-full bg-white/90" />
          <span className="w-1 h-1 rounded-full bg-white/60" />
          <span className="w-1 h-1 rounded-full bg-white/60" />
          <span className="w-1 h-1 rounded-full bg-white/90" />
        </div>
        <span className="text-[15px] font-bold text-ink tracking-tight hidden sm:block">TechCorp ERP</span>
      </div>

      <OrgSwitcher />
      <span className="text-line">/</span>
      <WorkspaceSwitcher activeId={activeWorkspace} />

      {/* Search (visual placeholder for now) */}
      <div className="flex-1 max-w-md hidden md:flex items-center gap-2 px-3 py-1.5 rounded-lg border border-line bg-surface-2">
        <Search size={14} className="text-faint" />
        <input
          placeholder="Search…"
          className="bg-transparent text-[13px] text-ink placeholder:text-faint outline-none w-full"
        />
      </div>

      <div className="flex-1 md:hidden" />

      {/* Theme toggle */}
      <button
        onClick={toggle}
        title={theme === "dark" ? "Switch to light" : "Switch to dark"}
        className="p-2 rounded-lg text-muted hover:bg-surface-2 hover:text-ink transition-colors"
      >
        {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
      </button>

      {/* User chip */}
      {user && (
        <div className="flex items-center gap-2 pl-1">
          <div className="w-7 h-7 rounded-full bg-primary-tint text-primary grid place-content-center text-[11px] font-semibold">
            {initials(user.email[0], user.email[1])}
          </div>
          <div className="hidden lg:block leading-tight">
            <p className="text-[12.5px] font-medium text-ink max-w-[160px] truncate">{user.email}</p>
            <p className="text-[11px] text-faint">{user.roles.map((r) => ROLE_LABEL[r] ?? r).join(" · ")}</p>
          </div>
          <button
            onClick={logout}
            title="Sign out"
            className="p-2 rounded-lg text-muted hover:bg-surface-2 hover:text-ink transition-colors"
          >
            <LogOut size={15} />
          </button>
        </div>
      )}
    </header>
  );
}

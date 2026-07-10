import { NavLink } from "react-router-dom";
import {
  LayoutDashboard, Users, Building2, UsersRound,
  FileBarChart, FileText, MessageSquare, ChevronDown, LogOut,
} from "lucide-react";
import { useState } from "react";
import { cn } from "../../lib/utils";
import { useAuth, PAYROLL_ROLES } from "../../lib/auth";

const LINKS = [
  { to: "/", icon: LayoutDashboard, label: "Dashboard", exact: true },
  { to: "/employees", icon: Users, label: "Employees" },
  { to: "/departments", icon: Building2, label: "Departments" },
  { to: "/teams", icon: UsersRound, label: "Teams" },
];

const ROLE_LABELS: Record<string, string> = {
  admin: "Admin",
  hr: "HR",
  payroll_admin: "Payroll",
  employee: "Employee",
};

export default function Sidebar() {
  const [reportsOpen, setReportsOpen] = useState(true);
  const { user, logout } = useAuth();

  // Payroll report is 403 for the employee role — don't offer the link.
  const canSeePayroll = !!user && (PAYROLL_ROLES as readonly string[]).includes(user.role);
  const REPORT_LINKS = [
    { to: "/reports/attendance", icon: FileBarChart, label: "Attendance" },
    ...(canSeePayroll ? [{ to: "/reports/payroll", icon: FileText, label: "Payroll" }] : []),
  ];

  return (
    <aside className="w-64 min-h-screen bg-slate-900 text-slate-200 flex flex-col shadow-xl flex-shrink-0">
      {/* Logo */}
      <div className="px-6 py-5 border-b border-slate-700">
        <h1 className="text-xl font-bold text-white">TechCorp ERP</h1>
        <p className="text-xs text-slate-400 mt-0.5">Employee Management</p>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 py-4 space-y-1">
        {LINKS.map(({ to, icon: Icon, label, exact }) => (
          <NavLink
            key={to}
            to={to}
            end={exact}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors",
                isActive
                  ? "bg-blue-600 text-white"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              )
            }
          >
            <Icon size={18} />
            {label}
          </NavLink>
        ))}

        {/* Reports accordion */}
        <div>
          <button
            onClick={() => setReportsOpen(o => !o)}
            className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium text-slate-300 hover:bg-slate-800 hover:text-white transition-colors"
          >
            <FileBarChart size={18} />
            <span className="flex-1 text-left">Reports</span>
            <ChevronDown size={16} className={cn("transition-transform", reportsOpen && "rotate-180")} />
          </button>
          {reportsOpen && (
            <div className="ml-6 mt-1 space-y-1">
              {REPORT_LINKS.map(({ to, icon: Icon, label }) => (
                <NavLink
                  key={to}
                  to={to}
                  className={({ isActive }) =>
                    cn(
                      "flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors",
                      isActive
                        ? "bg-blue-600 text-white"
                        : "text-slate-400 hover:bg-slate-800 hover:text-white"
                    )
                  }
                >
                  <Icon size={15} />
                  {label}
                </NavLink>
              ))}
            </div>
          )}
        </div>

        {/* AI Chat */}
        <NavLink
          to="/chat"
          className={({ isActive }) =>
            cn(
              "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors",
              isActive
                ? "bg-purple-600 text-white"
                : "text-slate-300 hover:bg-slate-800 hover:text-white"
            )
          }
        >
          <MessageSquare size={18} />
          AI Assistant
          <span className="ml-auto text-xs bg-purple-700 px-1.5 py-0.5 rounded text-purple-200">Beta</span>
        </NavLink>
      </nav>

      {/* Signed-in user */}
      {user && (
        <div className="px-4 py-3 border-t border-slate-700">
          <div className="flex items-center gap-2">
            <div className="flex-1 min-w-0">
              <p className="text-sm text-slate-200 truncate">{user.email}</p>
              <p className="text-xs text-slate-500">{ROLE_LABELS[user.role] ?? user.role}</p>
            </div>
            <button
              onClick={logout}
              title="Sign out"
              className="p-2 rounded-lg text-slate-400 hover:bg-slate-800 hover:text-white transition-colors"
            >
              <LogOut size={16} />
            </button>
          </div>
        </div>
      )}
      <div className="px-4 py-2 border-t border-slate-800 text-xs text-slate-600">
        v1.0.0 &mdash; TechCorp ERP
      </div>
    </aside>
  );
}

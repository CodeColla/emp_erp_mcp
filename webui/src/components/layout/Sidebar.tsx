import { NavLink } from "react-router-dom";
import {
  LayoutDashboard, Users, Building2, FileBarChart, FileText,
  MessageSquare, ChevronDown, LogOut, FileCheck2, ClipboardList,
  UserRound, FolderUp, ListChecks, ScrollText,
} from "lucide-react";
import { useState } from "react";
import { cn } from "../../lib/utils";
import { useAuth, PAYROLL_ROLES } from "../../lib/auth";
import { useDocumentQueue } from "../../hooks/useDocuments";

const ROLE_LABELS: Record<string, string> = {
  admin: "Admin",
  hr: "HR",
  payroll_admin: "Payroll",
  employee: "Employee",
};

const linkClass = (isActive: boolean, accent = "bg-blue-600") =>
  cn(
    "flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors",
    isActive ? `${accent} text-white` : "text-slate-300 hover:bg-slate-800 hover:text-white"
  );

export default function Sidebar() {
  const [reportsOpen, setReportsOpen] = useState(true);
  const { user, logout } = useAuth();

  const isStaff = !!user && user.role !== "employee"; // hr | payroll_admin | admin
  const isHR = !!user && (user.role === "hr" || user.role === "admin");
  const isAdmin = user?.role === "admin";
  const canSeePayroll = !!user && (PAYROLL_ROLES as readonly string[]).includes(user.role);
  const hasEmployeeRecord = user?.employee_id != null;

  // Pending-documents badge for the HR queue
  const { data: queue } = useDocumentQueue(isHR);
  const pendingCount = queue?.length ?? 0;

  return (
    <aside className="w-64 min-h-screen bg-slate-900 text-slate-200 flex flex-col shadow-xl flex-shrink-0">
      <div className="px-6 py-5 border-b border-slate-700">
        <h1 className="text-xl font-bold text-white">TechCorp ERP</h1>
        <p className="text-xs text-slate-400 mt-0.5">Employee Management</p>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {isStaff && (
          <>
            <NavLink to="/" end className={({ isActive }) => linkClass(isActive)}>
              <LayoutDashboard size={18} /> Dashboard
            </NavLink>
            <NavLink to="/employees" className={({ isActive }) => linkClass(isActive)}>
              <Users size={18} /> Employees
            </NavLink>
            {isHR && (
              <NavLink to="/documents" className={({ isActive }) => linkClass(isActive)}>
                <FileCheck2 size={18} />
                <span className="flex-1">Documents</span>
                {pendingCount > 0 && (
                  <span className="text-xs bg-amber-500 text-slate-900 font-semibold px-1.5 py-0.5 rounded-full">
                    {pendingCount}
                  </span>
                )}
              </NavLink>
            )}
            {isHR && (
              <NavLink to="/onboarding" className={({ isActive }) => linkClass(isActive)}>
                <ClipboardList size={18} /> Onboarding
              </NavLink>
            )}
            <NavLink to="/departments" className={({ isActive }) => linkClass(isActive)}>
              <Building2 size={18} /> Departments
            </NavLink>

            {/* Reports accordion */}
            <div>
              <button
                onClick={() => setReportsOpen((o) => !o)}
                className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium text-slate-300 hover:bg-slate-800 hover:text-white transition-colors"
              >
                <FileBarChart size={18} />
                <span className="flex-1 text-left">Reports</span>
                <ChevronDown size={16} className={cn("transition-transform", reportsOpen && "rotate-180")} />
              </button>
              {reportsOpen && (
                <div className="ml-6 mt-1 space-y-1">
                  <NavLink to="/reports/attendance" className={({ isActive }) => linkClass(isActive)}>
                    <FileBarChart size={15} /> Attendance
                  </NavLink>
                  {canSeePayroll && (
                    <NavLink to="/reports/payroll" className={({ isActive }) => linkClass(isActive)}>
                      <FileText size={15} /> Payroll
                    </NavLink>
                  )}
                </div>
              )}
            </div>

            <NavLink to="/chat" className={({ isActive }) => linkClass(isActive, "bg-purple-600")}>
              <MessageSquare size={18} />
              AI Assistant
              <span className="ml-auto text-xs bg-purple-700 px-1.5 py-0.5 rounded text-purple-200">Beta</span>
            </NavLink>

            {isAdmin && (
              <NavLink to="/audit" className={({ isActive }) => linkClass(isActive)}>
                <ScrollText size={18} /> Audit Log
              </NavLink>
            )}
          </>
        )}

        {/* Self-service — anyone linked to an employee record (incl. HR staff) */}
        {hasEmployeeRecord && (
          <>
            {isStaff && (
              <p className="px-3 pt-4 pb-1 text-xs font-semibold uppercase tracking-wider text-slate-500">
                Me
              </p>
            )}
            <NavLink to="/me" end className={({ isActive }) => linkClass(isActive, "bg-teal-600")}>
              <UserRound size={18} /> My Profile
            </NavLink>
            <NavLink to="/me/documents" className={({ isActive }) => linkClass(isActive, "bg-teal-600")}>
              <FolderUp size={18} /> My Documents
            </NavLink>
            <NavLink to="/me/onboarding" className={({ isActive }) => linkClass(isActive, "bg-teal-600")}>
              <ListChecks size={18} /> My Onboarding
            </NavLink>
          </>
        )}
      </nav>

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
    </aside>
  );
}

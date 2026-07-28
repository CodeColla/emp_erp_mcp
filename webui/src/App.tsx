import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { queryClient } from "./lib/queryClient";
import { AuthProvider, useAuth } from "./lib/auth";
import { ThemeProvider } from "./lib/theme";
import { ToastProvider } from "./components/ui/Toast";
import { availableWorkspaces } from "./lib/workspaces";
import RequireAuth from "./components/RequireAuth";
import RequireRole from "./components/RequireRole";
import AppLayout from "./components/layout/AppLayout";
import LoginPage from "./pages/Login";
import SignupPage from "./pages/Signup";
import UsersRolesPage from "./pages/Admin/UsersRolesPage";
import CompanyProfilePage from "./pages/Admin/CompanyProfilePage";
import SettingsPage from "./pages/Admin/SettingsPage";
import Dashboard from "./pages/Dashboard";
import EmployeesPage from "./pages/Employees/EmployeesPage";
import EmployeeProfilePage from "./pages/Employees/EmployeeProfilePage";
import DepartmentsPage from "./pages/Departments/DepartmentsPage";
import DepartmentDetailPage from "./pages/Departments/DepartmentDetailPage";
import AttendanceReportPage from "./pages/Reports/AttendanceReportPage";
import PayrollReportPage from "./pages/Reports/PayrollReportPage";
import ChatPage from "./pages/Chat/ChatPage";
import DocumentsQueuePage from "./pages/Documents/DocumentsQueuePage";
import OnboardingPage from "./pages/Onboarding/OnboardingPage";
import LeavePage from "./pages/Leave/LeavePage";
import AuditLogPage from "./pages/Audit/AuditLogPage";
import MyProfilePage from "./pages/Me/MyProfilePage";
import MyDocumentsPage from "./pages/Me/MyDocumentsPage";
import MyOnboardingPage from "./pages/Me/MyOnboardingPage";
import MyLeavePage from "./pages/Me/MyLeavePage";
import ComingSoon from "./pages/ComingSoon";
import PayrollDashboard from "./pages/Payroll/PayrollDashboard";
import PayrollRunsPage from "./pages/Payroll/PayrollRunsPage";
import PayrollRunDetailPage from "./pages/Payroll/PayrollRunDetailPage";
import SalaryStructuresPage from "./pages/Payroll/SalaryStructuresPage";
import StatutoryRegisterPage from "./pages/Payroll/StatutoryRegisterPage";
import PayslipsPage from "./pages/Payroll/PayslipsPage";
import FacilitiesDashboard from "./pages/Facilities/FacilitiesDashboard";
import MaintenancePage from "./pages/Facilities/MaintenancePage";
import AssetsPage from "./pages/Facilities/AssetsPage";
import VendorsPage from "./pages/Facilities/VendorsPage";
import PremisesPage from "./pages/Facilities/PremisesPage";
import FacilitiesReportsPage from "./pages/Facilities/FacilitiesReportsPage";

/** Send each user to the home of their first available workspace. */
function Home() {
  const { user } = useAuth();
  const home = availableWorkspaces(user)[0]?.home ?? "/me";
  return <Navigate to={home} replace />;
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
            <Route path="/signup" element={<SignupPage />} />
              <Route element={<RequireAuth />}>
                <Route element={<AppLayout />}>
                  <Route path="/" element={<Home />} />

                  {/* ── HR workspace ── */}
                  <Route element={<RequireRole roles={["hr"]} />}>
                    <Route path="/hr/dashboard" element={<Dashboard />} />
                    <Route path="/hr/employees" element={<EmployeesPage />} />
                    <Route path="/hr/employees/:id" element={<EmployeeProfilePage />} />
                    <Route path="/hr/documents" element={<DocumentsQueuePage />} />
                    <Route path="/hr/onboarding" element={<OnboardingPage />} />
                    <Route path="/hr/leave" element={<LeavePage />} />
                    <Route path="/hr/attendance" element={<AttendanceReportPage />} />
                    <Route path="/hr/organization" element={<DepartmentsPage />} />
                    <Route path="/hr/organization/:id" element={<DepartmentDetailPage />} />
                    <Route path="/hr/reports" element={<ComingSoon title="Reports & Analytics" />} />
                    <Route path="/hr/assistant" element={<ChatPage />} />
                  </Route>

                  {/* ── Facilities workspace ── */}
                  <Route element={<RequireRole roles={["facilities"]} />}>
                    <Route path="/fac/dashboard" element={<FacilitiesDashboard />} />
                    <Route path="/fac/maintenance" element={<MaintenancePage />} />
                    <Route path="/fac/assets" element={<AssetsPage />} />
                    <Route path="/fac/vendors" element={<VendorsPage />} />
                    <Route path="/fac/premises" element={<PremisesPage />} />
                    <Route path="/fac/reports" element={<FacilitiesReportsPage />} />
                  </Route>

                  {/* ── Payroll workspace ── */}
                  <Route element={<RequireRole roles={["payroll_admin"]} />}>
                    <Route path="/pay/dashboard" element={<PayrollDashboard />} />
                    <Route path="/pay/runs" element={<PayrollRunsPage />} />
                    <Route path="/pay/runs/:id" element={<PayrollRunDetailPage />} />
                    <Route path="/pay/salary" element={<SalaryStructuresPage />} />
                    <Route path="/pay/statutory" element={<StatutoryRegisterPage />} />
                    <Route path="/pay/payslips" element={<PayslipsPage />} />
                    <Route path="/pay/reports" element={<PayrollReportPage />} />
                  </Route>

                  {/* ── Employee self-service portal ── */}
                  <Route path="/me" element={<MyProfilePage />} />
                  <Route path="/me/documents" element={<MyDocumentsPage />} />
                  <Route path="/me/onboarding" element={<MyOnboardingPage />} />
                  <Route path="/me/leave" element={<MyLeavePage />} />

                  {/* ── Administration (admin) ── */}
                  <Route element={<RequireRole roles={["super_admin", "admin"]} />}>
                    <Route path="/admin/users" element={<UsersRolesPage />} />
                    <Route path="/admin/settings" element={<SettingsPage />} />
                    <Route path="/admin/company" element={<CompanyProfilePage />} />
                    <Route path="/admin/audit" element={<AuditLogPage />} />
                  </Route>
                </Route>
              </Route>
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

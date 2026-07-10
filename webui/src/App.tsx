import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { queryClient } from "./lib/queryClient";
import { AuthProvider, useAuth } from "./lib/auth";
import RequireAuth from "./components/RequireAuth";
import RequireRole from "./components/RequireRole";
import AppLayout from "./components/layout/AppLayout";
import LoginPage from "./pages/Login";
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
import AuditLogPage from "./pages/Audit/AuditLogPage";
import MyProfilePage from "./pages/Me/MyProfilePage";
import MyDocumentsPage from "./pages/Me/MyDocumentsPage";
import MyOnboardingPage from "./pages/Me/MyOnboardingPage";

/** Employees land in their self-service portal; staff get the dashboard. */
function Home() {
  const { user } = useAuth();
  if (user?.role === "employee") return <Navigate to="/me" replace />;
  return <Dashboard />;
}

const STAFF = ["hr", "admin", "payroll_admin"] as const;

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route element={<RequireAuth />}>
              <Route element={<AppLayout />}>
                <Route path="/" element={<Home />} />

                {/* Self-service (any authenticated user with an employee link) */}
                <Route path="/me" element={<MyProfilePage />} />
                <Route path="/me/documents" element={<MyDocumentsPage />} />
                <Route path="/me/onboarding" element={<MyOnboardingPage />} />

                {/* Staff-only */}
                <Route element={<RequireRole roles={[...STAFF]} />}>
                  <Route path="/employees" element={<EmployeesPage />} />
                  <Route path="/employees/:id" element={<EmployeeProfilePage />} />
                  <Route path="/departments" element={<DepartmentsPage />} />
                  <Route path="/departments/:id" element={<DepartmentDetailPage />} />
                  <Route path="/reports/attendance" element={<AttendanceReportPage />} />
                  <Route path="/chat" element={<ChatPage />} />
                </Route>

                {/* HR/admin-only */}
                <Route element={<RequireRole roles={["hr", "admin"]} />}>
                  <Route path="/documents" element={<DocumentsQueuePage />} />
                  <Route path="/onboarding" element={<OnboardingPage />} />
                </Route>

                {/* Payroll-data roles */}
                <Route element={<RequireRole roles={["hr", "admin", "payroll_admin"]} />}>
                  <Route path="/reports/payroll" element={<PayrollReportPage />} />
                </Route>

                {/* Admin-only */}
                <Route element={<RequireRole roles={["admin"]} />}>
                  <Route path="/audit" element={<AuditLogPage />} />
                </Route>
              </Route>
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

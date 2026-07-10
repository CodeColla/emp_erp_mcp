import { BrowserRouter, Routes, Route } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { queryClient } from "./lib/queryClient";
import { AuthProvider } from "./lib/auth";
import RequireAuth from "./components/RequireAuth";
import AppLayout from "./components/layout/AppLayout";
import LoginPage from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import EmployeesPage from "./pages/Employees/EmployeesPage";
import EmployeeProfilePage from "./pages/Employees/EmployeeProfilePage";
import DepartmentsPage from "./pages/Departments/DepartmentsPage";
import DepartmentDetailPage from "./pages/Departments/DepartmentDetailPage";
import TeamsPage from "./pages/Teams/TeamsPage";
import TeamDetailPage from "./pages/Teams/TeamDetailPage";
import AttendanceReportPage from "./pages/Reports/AttendanceReportPage";
import PayrollReportPage from "./pages/Reports/PayrollReportPage";
import ChatPage from "./pages/Chat/ChatPage";

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route element={<RequireAuth />}>
              <Route element={<AppLayout />}>
                <Route path="/" element={<Dashboard />} />
                <Route path="/employees" element={<EmployeesPage />} />
                <Route path="/employees/:id" element={<EmployeeProfilePage />} />
                <Route path="/departments" element={<DepartmentsPage />} />
                <Route path="/departments/:id" element={<DepartmentDetailPage />} />
                <Route path="/teams" element={<TeamsPage />} />
                <Route path="/teams/:id" element={<TeamDetailPage />} />
                <Route path="/reports/attendance" element={<AttendanceReportPage />} />
                <Route path="/reports/payroll" element={<PayrollReportPage />} />
                <Route path="/chat" element={<ChatPage />} />
              </Route>
            </Route>
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

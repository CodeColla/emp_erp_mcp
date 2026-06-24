import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import api from "../../lib/api";
import PageHeader from "../../components/layout/PageHeader";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { useDepartments } from "../../hooks/useDepartments";

export default function AttendanceReportPage() {
  const today = new Date();
  const [month, setMonth] = useState(today.getMonth() + 1);
  const [year, setYear] = useState(today.getFullYear());
  const [deptId, setDeptId] = useState("");

  const { data: depts } = useDepartments();

  const { data, isLoading } = useQuery({
    queryKey: ["reports", "attendance", month, year, deptId],
    queryFn: () =>
      api.get("/reports/attendance", {
        params: { month, year, ...(deptId ? { dept_id: deptId } : {}) },
      }).then(r => r.data),
  });

  const MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];

  return (
    <div className="flex flex-col h-full">
      <PageHeader title="Attendance Report" subtitle="Monthly attendance summary by employee" />

      {/* Filters */}
      <div className="bg-white border-b px-6 py-3 flex flex-wrap gap-3 items-end">
        <div>
          <label className="text-xs text-slate-500 block mb-1">Month</label>
          <select className="border rounded-lg px-3 py-2 text-sm" value={month} onChange={e => setMonth(Number(e.target.value))}>
            {MONTHS.map((m, i) => <option key={i} value={i + 1}>{m}</option>)}
          </select>
        </div>
        <div>
          <label className="text-xs text-slate-500 block mb-1">Year</label>
          <select className="border rounded-lg px-3 py-2 text-sm" value={year} onChange={e => setYear(Number(e.target.value))}>
            {[2024, 2025, 2026].map(y => <option key={y}>{y}</option>)}
          </select>
        </div>
        <div>
          <label className="text-xs text-slate-500 block mb-1">Department</label>
          <select className="border rounded-lg px-3 py-2 text-sm" value={deptId} onChange={e => setDeptId(e.target.value)}>
            <option value="">All Departments</option>
            {depts?.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </div>
      </div>

      {/* Summary stats */}
      {data && (
        <div className="bg-blue-50 border-b px-6 py-3 flex gap-6 text-sm">
          <span><span className="font-semibold text-slate-700">{data.total_employees}</span> <span className="text-slate-500">employees</span></span>
          <span><span className="font-semibold text-slate-700">{data.avg_attendance_pct}%</span> <span className="text-slate-500">avg attendance</span></span>
          <span className="text-slate-500">Period: {MONTHS[month - 1]} {year}</span>
        </div>
      )}

      {/* Table */}
      <div className="flex-1 overflow-auto">
        {isLoading ? <LoadingSpinner /> : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b sticky top-0 z-10">
              <tr>
                <th className="text-left px-4 py-3 font-semibold text-slate-600">Employee</th>
                <th className="text-left px-4 py-3 font-semibold text-slate-600">Department</th>
                <th className="text-center px-3 py-3 font-semibold text-green-600">Present</th>
                <th className="text-center px-3 py-3 font-semibold text-blue-600">WFH</th>
                <th className="text-center px-3 py-3 font-semibold text-orange-500">Half-Day</th>
                <th className="text-center px-3 py-3 font-semibold text-yellow-600">Leave</th>
                <th className="text-center px-3 py-3 font-semibold text-red-500">Absent</th>
                <th className="text-center px-3 py-3 font-semibold text-slate-600">Working Days</th>
                <th className="text-center px-3 py-3 font-semibold text-slate-600">Attendance%</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data?.rows?.map((row: any) => (
                <tr key={row.employee_id} className="hover:bg-slate-50">
                  <td className="px-4 py-3">
                    <p className="font-medium text-slate-700">{row.employee_name}</p>
                    <p className="text-xs text-slate-400">{row.emp_code}</p>
                  </td>
                  <td className="px-4 py-3 text-slate-500">{row.department}</td>
                  <td className="px-3 py-3 text-center font-semibold text-green-700">{row.present}</td>
                  <td className="px-3 py-3 text-center font-semibold text-blue-700">{row.wfh}</td>
                  <td className="px-3 py-3 text-center font-semibold text-orange-600">{row.half_day}</td>
                  <td className="px-3 py-3 text-center font-semibold text-yellow-600">{row.on_leave}</td>
                  <td className="px-3 py-3 text-center font-semibold text-red-600">{row.absent}</td>
                  <td className="px-3 py-3 text-center text-slate-600">{row.total_working_days}</td>
                  <td className="px-3 py-3 text-center">
                    <span className={`font-semibold ${row.attendance_pct >= 90 ? "text-green-600" : row.attendance_pct >= 75 ? "text-yellow-600" : "text-red-600"}`}>
                      {row.attendance_pct}%
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

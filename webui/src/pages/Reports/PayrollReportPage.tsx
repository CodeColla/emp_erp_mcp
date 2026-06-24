import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import api from "../../lib/api";
import PageHeader from "../../components/layout/PageHeader";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import StatusBadge from "../../components/common/StatusBadge";
import { useDepartments } from "../../hooks/useDepartments";
import { formatINR } from "../../lib/utils";

export default function PayrollReportPage() {
  const today = new Date();
  const [month, setMonth] = useState(today.getMonth() + 1);
  const [year, setYear] = useState(today.getFullYear());
  const [deptId, setDeptId] = useState("");

  const { data: depts } = useDepartments();

  const { data, isLoading } = useQuery({
    queryKey: ["reports", "payroll", month, year, deptId],
    queryFn: () =>
      api.get("/reports/payroll", {
        params: { month, year, ...(deptId ? { dept_id: deptId } : {}) },
      }).then(r => r.data),
  });

  const MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];

  return (
    <div className="flex flex-col h-full">
      <PageHeader title="Payroll Report" subtitle="Monthly payroll summary" />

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

      {data && (
        <div className="bg-green-50 border-b px-6 py-3 flex gap-8 text-sm">
          <span><span className="font-bold text-slate-700">{data.total_employees}</span> <span className="text-slate-500">employees</span></span>
          <span>Gross: <span className="font-bold text-slate-700">{formatINR(data.total_gross)}</span></span>
          <span>Deductions: <span className="font-bold text-red-600">{formatINR(data.total_deductions)}</span></span>
          <span>Net Pay: <span className="font-bold text-green-700">{formatINR(data.total_net)}</span></span>
        </div>
      )}

      <div className="flex-1 overflow-auto">
        {isLoading ? <LoadingSpinner /> : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b sticky top-0 z-10">
              <tr>
                <th className="text-left px-4 py-3 font-semibold text-slate-600">Employee</th>
                <th className="text-left px-4 py-3 font-semibold text-slate-600">Department</th>
                <th className="text-left px-4 py-3 font-semibold text-slate-600">Designation</th>
                <th className="text-right px-4 py-3 font-semibold text-slate-600">Gross</th>
                <th className="text-right px-4 py-3 font-semibold text-red-500">Deductions</th>
                <th className="text-right px-4 py-3 font-semibold text-green-600">Net Pay</th>
                <th className="text-center px-4 py-3 font-semibold text-slate-600">Status</th>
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
                  <td className="px-4 py-3 text-slate-500 text-xs">{row.designation}</td>
                  <td className="px-4 py-3 text-right font-medium text-slate-700">{formatINR(row.gross_earnings)}</td>
                  <td className="px-4 py-3 text-right text-red-600">{formatINR(row.total_deductions)}</td>
                  <td className="px-4 py-3 text-right font-bold text-green-700">{formatINR(row.net_pay)}</td>
                  <td className="px-4 py-3 text-center"><StatusBadge status={row.payment_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

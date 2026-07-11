import { useState } from "react";
import { useParams, Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import StatusBadge from "../../components/common/StatusBadge";
import { useDepartment, useDepartmentEmployees } from "../../hooks/useDepartments";
import { formatDate, initials } from "../../lib/utils";

export default function DepartmentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [page, setPage] = useState(1);
  const { data: dept, isLoading } = useDepartment(Number(id));
  const { data: emps } = useDepartmentEmployees(Number(id), page);

  if (isLoading) return <LoadingSpinner />;
  if (!dept) return <div className="p-6 text-muted">Department not found.</div>;

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <Link to="/hr/organization" className="flex items-center gap-2 text-sm text-muted hover:text-ink">
        <ArrowLeft size={16} /> Back to Departments
      </Link>

      <div className="bg-surface rounded-card shadow-sm border border-line p-6">
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-2xl font-bold text-ink">{dept.name}</h2>
            <span className="text-xs font-mono bg-primary-tint text-primary px-2 py-0.5 rounded mt-1 inline-block">{dept.code}</span>
            <p className="text-sm text-muted mt-2">{dept.description}</p>
          </div>
          <div className="text-right">
            <p className="text-3xl font-bold text-primary">{dept.headcount}</p>
            <p className="text-sm text-muted">employees</p>
          </div>
        </div>
        {dept.head && (
          <p className="text-sm text-muted mt-3">Department Head: <span className="font-medium text-ink">{dept.head.first_name} {dept.head.last_name} ({dept.head.emp_code})</span></p>
        )}
      </div>

      <div className="bg-surface rounded-card shadow-sm border border-line">
        <div className="px-5 py-4 border-b">
          <h3 className="font-semibold text-ink">Employees — Page {page}</h3>
        </div>
        <table className="w-full text-sm">
          <thead className="bg-surface-2 border-b">
            <tr>
              <th className="text-left px-4 py-3 font-semibold text-muted">Employee</th>
              <th className="text-left px-4 py-3 font-semibold text-muted">Designation</th>
              <th className="text-left px-4 py-3 font-semibold text-muted">Office</th>
              <th className="text-left px-4 py-3 font-semibold text-muted">Joined</th>
              <th className="text-left px-4 py-3 font-semibold text-muted">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line-2">
            {emps?.data.map(emp => (
              <tr key={emp.id} className="hover:bg-surface-2">
                <td className="px-4 py-3">
                  <Link to={`/hr/employees/${emp.id}`} className="flex items-center gap-3 group">
                    <div className="w-8 h-8 rounded-full bg-blue-100 text-primary flex items-center justify-center text-xs font-bold flex-shrink-0">
                      {initials(emp.first_name, emp.last_name)}
                    </div>
                    <div>
                      <p className="font-medium text-ink group-hover:text-primary">{emp.first_name} {emp.last_name}</p>
                      <p className="text-xs text-faint">{emp.emp_code}</p>
                    </div>
                  </Link>
                </td>
                <td className="px-4 py-3 text-muted">{emp.designation?.title}</td>
                <td className="px-4 py-3 text-muted">{emp.office?.city}</td>
                <td className="px-4 py-3 text-muted">{formatDate(emp.date_joined)}</td>
                <td className="px-4 py-3"><StatusBadge status={emp.employment_status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
        {emps && emps.total > 20 && (
          <div className="px-5 py-3 border-t flex justify-between items-center">
            <span className="text-sm text-muted">Total: {emps.total}</span>
            <div className="flex gap-2">
              <button onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1} className="px-3 py-1.5 border rounded text-sm disabled:opacity-40">Prev</button>
              <button onClick={() => setPage(p => p + 1)} disabled={page * 20 >= emps.total} className="px-3 py-1.5 border rounded text-sm disabled:opacity-40">Next</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

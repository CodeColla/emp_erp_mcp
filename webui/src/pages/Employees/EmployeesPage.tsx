import { useState } from "react";
import { Link } from "react-router-dom";
import { Plus, Search, Eye, Pencil, Trash2 } from "lucide-react";
import PageHeader from "../../components/layout/PageHeader";
import StatusBadge from "../../components/common/StatusBadge";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import EmptyState from "../../components/common/EmptyState";
import { useEmployees, useDeleteEmployee } from "../../hooks/useEmployees";
import { useDepartments } from "../../hooks/useDepartments";
import { formatDate, initials } from "../../lib/utils";

export default function EmployeesPage() {
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [deptFilter, setDeptFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [searchInput, setSearchInput] = useState("");

  const { data, isLoading } = useEmployees({
    page, limit: 20,
    search: search || undefined,
    dept_id: deptFilter ? parseInt(deptFilter) : undefined,
    status: statusFilter || undefined,
  });
  const { data: depts } = useDepartments();
  const deleteMut = useDeleteEmployee();

  const handleSearch = () => { setSearch(searchInput); setPage(1); };

  return (
    <div className="flex flex-col h-full">
      <PageHeader
        title="Employees"
        subtitle={`${data?.total ?? 0} total employees`}
        action={
          <Link to="/hr/employees/new" className="flex items-center gap-2 bg-primary text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-primary-hover transition-colors">
            <Plus size={16} /> Add Employee
          </Link>
        }
      />

      {/* Filters */}
      <div className="bg-surface border-b px-6 py-3 flex flex-wrap gap-3">
        <div className="flex items-center gap-2 border rounded-lg px-3 py-2 w-72">
          <Search size={15} className="text-faint" />
          <input
            className="text-sm outline-none flex-1"
            placeholder="Search name, code, email…"
            value={searchInput}
            onChange={e => setSearchInput(e.target.value)}
            onKeyDown={e => e.key === "Enter" && handleSearch()}
          />
          <button onClick={handleSearch} className="text-xs text-primary font-medium">Go</button>
        </div>
        <select
          className="border rounded-lg px-3 py-2 text-sm outline-none"
          value={deptFilter}
          onChange={e => { setDeptFilter(e.target.value); setPage(1); }}
        >
          <option value="">All Departments</option>
          {depts?.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <select
          className="border rounded-lg px-3 py-2 text-sm outline-none"
          value={statusFilter}
          onChange={e => { setStatusFilter(e.target.value); setPage(1); }}
        >
          <option value="">All Status</option>
          {["Active","On-Leave","Probation","Resigned","Terminated"].map(s => <option key={s}>{s}</option>)}
        </select>
        {(search || deptFilter || statusFilter) && (
          <button onClick={() => { setSearch(""); setSearchInput(""); setDeptFilter(""); setStatusFilter(""); setPage(1); }} className="text-sm text-faint hover:text-muted">
            Clear
          </button>
        )}
      </div>

      {/* Table */}
      <div className="flex-1 overflow-auto">
        {isLoading ? <LoadingSpinner /> : !data?.data.length ? <EmptyState /> : (
          <table className="w-full text-sm">
            <thead className="bg-surface-2 border-b sticky top-0 z-10">
              <tr>
                <th className="text-left px-4 py-3 font-semibold text-muted w-12">#</th>
                <th className="text-left px-4 py-3 font-semibold text-muted">Employee</th>
                <th className="text-left px-4 py-3 font-semibold text-muted">Department</th>
                <th className="text-left px-4 py-3 font-semibold text-muted">Designation</th>
                <th className="text-left px-4 py-3 font-semibold text-muted">Office</th>
                <th className="text-left px-4 py-3 font-semibold text-muted">Joined</th>
                <th className="text-left px-4 py-3 font-semibold text-muted">Status</th>
                <th className="text-center px-4 py-3 font-semibold text-muted">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line-2">
              {data.data.map(emp => (
                <tr key={emp.id} className="hover:bg-surface-2 transition-colors">
                  <td className="px-4 py-3 text-faint text-xs">{emp.emp_code}</td>
                  <td className="px-4 py-3">
                    <Link to={`/hr/employees/${emp.id}`} className="flex items-center gap-3 group">
                      <div className="w-8 h-8 rounded-full bg-blue-100 text-primary flex items-center justify-center text-xs font-bold flex-shrink-0">
                        {initials(emp.first_name, emp.last_name)}
                      </div>
                      <div>
                        <p className="font-medium text-ink group-hover:text-primary">{emp.first_name} {emp.last_name}</p>
                        <p className="text-xs text-faint">{emp.office_email}</p>
                      </div>
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-muted">{emp.department?.name ?? "—"}</td>
                  <td className="px-4 py-3 text-muted">
                    <div>
                      <p>{emp.designation?.title ?? "—"}</p>
                      <p className="text-xs text-faint">{emp.designation?.level_band}</p>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-muted">{emp.office?.city ?? "—"}</td>
                  <td className="px-4 py-3 text-muted">{formatDate(emp.date_joined)}</td>
                  <td className="px-4 py-3"><StatusBadge status={emp.employment_status} /></td>
                  <td className="px-4 py-3">
                    <div className="flex items-center justify-center gap-2">
                      <Link to={`/hr/employees/${emp.id}`} className="p-1.5 rounded hover:bg-primary-tint text-primary">
                        <Eye size={15} />
                      </Link>
                      <button className="p-1.5 rounded hover:bg-yellow-50 text-yellow-600">
                        <Pencil size={15} />
                      </button>
                      <button
                        onClick={() => { if (confirm(`Remove ${emp.first_name} ${emp.last_name}?`)) deleteMut.mutate(emp.id); }}
                        className="p-1.5 rounded hover:bg-red-50 text-red-500"
                      >
                        <Trash2 size={15} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Pagination */}
      {data && data.total > 20 && (
        <div className="bg-surface border-t px-6 py-3 flex items-center justify-between">
          <p className="text-sm text-muted">
            Showing {((page - 1) * 20) + 1}–{Math.min(page * 20, data.total)} of {data.total}
          </p>
          <div className="flex gap-2">
            <button onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1} className="px-3 py-1.5 border rounded text-sm disabled:opacity-40 hover:bg-surface-2">Prev</button>
            <button onClick={() => setPage(p => p + 1)} disabled={page * 20 >= data.total} className="px-3 py-1.5 border rounded text-sm disabled:opacity-40 hover:bg-surface-2">Next</button>
          </div>
        </div>
      )}
    </div>
  );
}

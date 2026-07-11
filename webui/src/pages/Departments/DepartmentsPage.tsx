import { Link } from "react-router-dom";
import { Plus, Users, Eye, Pencil, Trash2 } from "lucide-react";
import PageHeader from "../../components/layout/PageHeader";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import EmptyState from "../../components/common/EmptyState";
import { useDepartments, useDeleteDepartment } from "../../hooks/useDepartments";

export default function DepartmentsPage() {
  const { data: depts, isLoading } = useDepartments();
  const deleteMut = useDeleteDepartment();

  return (
    <div className="flex flex-col h-full">
      <PageHeader
        title="Departments"
        subtitle={`${depts?.length ?? 0} departments`}
        action={
          <button className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700">
            <Plus size={16} /> Add Department
          </button>
        }
      />
      <div className="flex-1 overflow-auto p-6">
        {isLoading ? <LoadingSpinner /> : !depts?.length ? <EmptyState /> : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {depts.map(dept => (
              <div key={dept.id} className="bg-white rounded-xl shadow-sm border border-slate-100 p-5 hover:shadow-md transition-shadow">
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="font-semibold text-slate-800">{dept.name}</h3>
                    <span className="text-xs bg-blue-50 text-blue-600 font-mono px-2 py-0.5 rounded mt-1 inline-block">{dept.code}</span>
                  </div>
                  <div className="flex gap-1">
                    <Link to={`/hr/organization/${dept.id}`} className="p-1.5 rounded hover:bg-blue-50 text-blue-600"><Eye size={14} /></Link>
                    <button className="p-1.5 rounded hover:bg-yellow-50 text-yellow-600"><Pencil size={14} /></button>
                    <button onClick={() => { if (confirm(`Delete ${dept.name}?`)) deleteMut.mutate(dept.id); }} className="p-1.5 rounded hover:bg-red-50 text-red-500"><Trash2 size={14} /></button>
                  </div>
                </div>
                <p className="text-sm text-slate-500 mt-2 line-clamp-2">{dept.description}</p>
                <div className="mt-3 pt-3 border-t border-slate-50 flex items-center justify-between">
                  <div className="flex items-center gap-1.5 text-slate-600">
                    <Users size={14} />
                    <span className="text-sm font-semibold">{dept.headcount ?? 0}</span>
                    <span className="text-xs text-slate-400">employees</span>
                  </div>
                  {dept.head && (
                    <p className="text-xs text-slate-400">Head: <span className="text-slate-600">{dept.head.first_name} {dept.head.last_name}</span></p>
                  )}
                </div>
                <Link to={`/hr/organization/${dept.id}`} className="mt-3 block text-center text-xs text-blue-600 hover:text-blue-700 font-medium">
                  View employees →
                </Link>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

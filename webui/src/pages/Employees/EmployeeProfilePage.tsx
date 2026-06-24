import { useParams, Link } from "react-router-dom";
import { ArrowLeft, Mail, MapPin, Briefcase, User } from "lucide-react";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import StatusBadge from "../../components/common/StatusBadge";
import { useEmployee } from "../../hooks/useEmployees";
import { formatDate, initials } from "../../lib/utils";

export default function EmployeeProfilePage() {
  const { id } = useParams<{ id: string }>();
  const { data: emp, isLoading } = useEmployee(Number(id));

  if (isLoading) return <LoadingSpinner />;
  if (!emp) return <div className="p-6 text-slate-500">Employee not found.</div>;

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <Link to="/employees" className="flex items-center gap-2 text-sm text-slate-500 hover:text-slate-700">
        <ArrowLeft size={16} /> Back to Employees
      </Link>

      {/* Header card */}
      <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-6 flex items-start gap-6">
        <div className="w-20 h-20 rounded-2xl bg-gradient-to-br from-blue-500 to-blue-700 text-white flex items-center justify-center text-2xl font-bold flex-shrink-0">
          {initials(emp.first_name, emp.last_name)}
        </div>
        <div className="flex-1">
          <div className="flex items-center gap-3 flex-wrap">
            <h2 className="text-2xl font-bold text-slate-800">{emp.first_name} {emp.last_name}</h2>
            <StatusBadge status={emp.employment_status} />
            <span className="text-xs bg-slate-100 text-slate-600 px-2 py-0.5 rounded">{emp.emp_code}</span>
          </div>
          <p className="text-slate-600 mt-1">{emp.designation?.title} &mdash; {emp.designation?.level_band}</p>
          <p className="text-sm text-slate-500">{emp.department?.name} &bull; {emp.office?.city}, {emp.office?.country}</p>
          {emp.manager && (
            <p className="text-sm text-slate-400 mt-1">Reports to: <span className="text-slate-600">{emp.manager.first_name} {emp.manager.last_name}</span></p>
          )}
        </div>
      </div>

      {/* Detail grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Contact */}
        <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5">
          <h3 className="font-semibold text-slate-700 mb-4 flex items-center gap-2"><Mail size={16} className="text-blue-500" /> Contact</h3>
          <dl className="space-y-2 text-sm">
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Office Email</dt><dd className="text-slate-700 font-medium">{emp.office_email}</dd></div>
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Personal Email</dt><dd className="text-slate-700">{emp.personal_email ?? "—"}</dd></div>
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Phone</dt><dd className="text-slate-700">{emp.phone_personal ?? "—"}</dd></div>
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Emergency</dt><dd className="text-slate-700">{emp.emergency_contact_name ?? "—"} ({emp.emergency_contact_rel ?? "—"})</dd></div>
          </dl>
        </div>

        {/* Personal */}
        <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5">
          <h3 className="font-semibold text-slate-700 mb-4 flex items-center gap-2"><User size={16} className="text-purple-500" /> Personal</h3>
          <dl className="space-y-2 text-sm">
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Date of Birth</dt><dd className="text-slate-700">{formatDate(emp.date_of_birth)}</dd></div>
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Gender</dt><dd className="text-slate-700">{emp.gender}</dd></div>
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Blood Group</dt><dd className="text-slate-700">{emp.blood_group ?? "—"}</dd></div>
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Marital Status</dt><dd className="text-slate-700">{emp.marital_status ?? "—"}</dd></div>
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Nationality</dt><dd className="text-slate-700">{emp.nationality}</dd></div>
          </dl>
        </div>

        {/* Employment */}
        <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5">
          <h3 className="font-semibold text-slate-700 mb-4 flex items-center gap-2"><Briefcase size={16} className="text-green-500" /> Employment</h3>
          <dl className="space-y-2 text-sm">
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Type</dt><dd className="text-slate-700">{emp.employment_type}</dd></div>
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Joined</dt><dd className="text-slate-700">{formatDate(emp.date_joined)}</dd></div>
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Confirmed</dt><dd className="text-slate-700">{formatDate(emp.confirmation_date)}</dd></div>
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Probation End</dt><dd className="text-slate-700">{formatDate(emp.probation_end_date)}</dd></div>
          </dl>
        </div>

        {/* Location */}
        <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5">
          <h3 className="font-semibold text-slate-700 mb-4 flex items-center gap-2"><MapPin size={16} className="text-red-500" /> Location</h3>
          <dl className="space-y-2 text-sm">
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Office</dt><dd className="text-slate-700">{emp.office?.name}</dd></div>
            <div className="flex gap-2"><dt className="text-slate-400 w-32">City</dt><dd className="text-slate-700">{emp.city ?? "—"}</dd></div>
            <div className="flex gap-2"><dt className="text-slate-400 w-32">State</dt><dd className="text-slate-700">{emp.state ?? "—"}</dd></div>
            <div className="flex gap-2"><dt className="text-slate-400 w-32">Address</dt><dd className="text-slate-700 truncate">{emp.present_address ?? "—"}</dd></div>
          </dl>
        </div>
      </div>
    </div>
  );
}

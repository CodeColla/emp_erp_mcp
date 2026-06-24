import {
  Users, Building2, UsersRound, MapPin, UserPlus, Cake,
} from "lucide-react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell,
} from "recharts";
import KPICard from "../components/common/KPICard";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import {
  useDashboardStats, useHeadcountByDept, useGenderRatio,
  useNewJoiners, useUpcomingBirthdays, useAttendanceToday,
} from "../hooks/useDashboard";
import { formatDate } from "../lib/utils";

const COLORS = ["#3b82f6", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#ec4899", "#14b8a6"];

export default function Dashboard() {
  const { data: stats, isLoading: sl } = useDashboardStats();
  const { data: headcountDept } = useHeadcountByDept();
  const { data: genderRatio } = useGenderRatio();
  const { data: newJoiners } = useNewJoiners();
  const { data: birthdays } = useUpcomingBirthdays();
  const { data: attToday } = useAttendanceToday();

  if (sl) return <LoadingSpinner />;

  return (
    <div className="p-6 space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-800">Dashboard</h2>
        <p className="text-sm text-slate-500 mt-1">TechCorp ERP — Overview</p>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <KPICard title="Total Employees" value={stats?.total_employees ?? 0} icon={<Users size={20} />} color="bg-blue-500" />
        <KPICard title="Active Employees" value={stats?.active_employees ?? 0} icon={<Users size={20} />} color="bg-green-500" />
        <KPICard title="Departments" value={stats?.total_departments ?? 0} icon={<Building2 size={20} />} color="bg-purple-500" />
        <KPICard title="Teams" value={stats?.total_teams ?? 0} icon={<UsersRound size={20} />} color="bg-orange-500" />
        <KPICard title="Offices" value={stats?.total_offices ?? 0} icon={<MapPin size={20} />} color="bg-teal-500" />
        <KPICard title="New Joiners" value={stats?.new_joiners_this_month ?? 0} icon={<UserPlus size={20} />} color="bg-pink-500" sub="This month" />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Headcount by Dept */}
        <div className="lg:col-span-2 bg-white rounded-xl shadow-sm border border-slate-100 p-5">
          <h3 className="font-semibold text-slate-700 mb-4">Headcount by Department</h3>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={headcountDept} layout="vertical" margin={{ left: 130, right: 16 }}>
              <XAxis type="number" tick={{ fontSize: 11 }} />
              <YAxis dataKey="name" type="category" tick={{ fontSize: 11 }} width={130} />
              <Tooltip formatter={(v) => [Number(v).toLocaleString(), "Employees"]} />
              <Bar dataKey="count" fill="#3b82f6" radius={[0, 4, 4, 0] as [number,number,number,number]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Gender Ratio */}
        <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5">
          <h3 className="font-semibold text-slate-700 mb-4">Gender Ratio</h3>
          <ResponsiveContainer width="100%" height={280}>
            <PieChart>
              <Pie data={genderRatio} dataKey="count" nameKey="gender" cx="50%" cy="50%" outerRadius={90} label={({ name, percent }) => `${name ?? ""} ${((percent as number ?? 0) * 100).toFixed(0)}%`}>
                {genderRatio?.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Bottom row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* New Joiners */}
        <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5">
          <h3 className="font-semibold text-slate-700 mb-3 flex items-center gap-2">
            <UserPlus size={16} className="text-blue-500" /> New Joiners This Month
          </h3>
          <div className="space-y-2 max-h-52 overflow-y-auto">
            {!newJoiners?.length && <p className="text-sm text-slate-400">No new joiners this month.</p>}
            {newJoiners?.map(e => (
              <div key={e.id} className="flex items-center gap-3 py-1.5 border-b border-slate-50 last:border-0">
                <div className="w-8 h-8 rounded-full bg-blue-100 text-blue-700 flex items-center justify-center text-xs font-bold flex-shrink-0">
                  {e.first_name[0]}{e.last_name[0]}
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-medium text-slate-700 truncate">{e.first_name} {e.last_name}</p>
                  <p className="text-xs text-slate-400 truncate">{e.designation_title}</p>
                </div>
                <span className="text-xs text-slate-400 ml-auto flex-shrink-0">{formatDate(e.date_joined)}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Upcoming Birthdays */}
        <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5">
          <h3 className="font-semibold text-slate-700 mb-3 flex items-center gap-2">
            <Cake size={16} className="text-pink-500" /> Upcoming Birthdays (7 days)
          </h3>
          <div className="space-y-2 max-h-52 overflow-y-auto">
            {!birthdays?.length && <p className="text-sm text-slate-400">No upcoming birthdays.</p>}
            {birthdays?.map(b => (
              <div key={b.id} className="flex items-center gap-3 py-1.5 border-b border-slate-50 last:border-0">
                <div className="w-8 h-8 rounded-full bg-pink-100 text-pink-600 flex items-center justify-center text-xs font-bold flex-shrink-0">
                  {b.first_name[0]}{b.last_name[0]}
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-medium text-slate-700 truncate">{b.first_name} {b.last_name}</p>
                  <p className="text-xs text-slate-400 truncate">{b.department_name}</p>
                </div>
                <span className="text-xs text-slate-400 ml-auto flex-shrink-0">
                  {new Date(b.date_of_birth).toLocaleDateString("en-IN", { day: "2-digit", month: "short" })}
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* Attendance Today */}
        <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5">
          <h3 className="font-semibold text-slate-700 mb-3">Attendance Today</h3>
          {!attToday?.length && <p className="text-sm text-slate-400">No records for today yet.</p>}
          <div className="space-y-2">
            {attToday?.map(a => (
              <div key={a.status} className="flex items-center justify-between">
                <StatusBadge status={a.status} />
                <span className="font-semibold text-slate-700">{a.count.toLocaleString()}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

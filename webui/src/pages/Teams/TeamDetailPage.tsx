import { useParams, Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { useTeam } from "../../hooks/useTeams";
import { initials } from "../../lib/utils";

export default function TeamDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: team, isLoading } = useTeam(Number(id));

  if (isLoading) return <LoadingSpinner />;
  if (!team) return <div className="p-6 text-slate-500">Team not found.</div>;

  const activeMembers = team.members?.filter(m => !m.left_date) ?? [];

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <Link to="/teams" className="flex items-center gap-2 text-sm text-slate-500 hover:text-slate-700">
        <ArrowLeft size={16} /> Back to Teams
      </Link>

      <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-6">
        <h2 className="text-2xl font-bold text-slate-800">{team.name}</h2>
        <div className="flex items-center gap-3 mt-1">
          <span className="text-xs font-mono text-slate-400">{team.code}</span>
          <span className="text-xs bg-blue-50 text-blue-700 px-2 py-0.5 rounded-full">{team.product_type}</span>
          <span className="text-sm text-slate-500">&bull; {team.department?.name}</span>
        </div>
        <p className="text-sm text-slate-500 mt-2">{team.description}</p>
        {team.team_lead && (
          <p className="text-sm text-slate-500 mt-2">Team Lead: <span className="font-medium text-slate-700">{team.team_lead.first_name} {team.team_lead.last_name}</span></p>
        )}
      </div>

      <div className="bg-white rounded-xl shadow-sm border border-slate-100">
        <div className="px-5 py-4 border-b flex items-center justify-between">
          <h3 className="font-semibold text-slate-700">Members ({activeMembers.length})</h3>
        </div>
        <div className="divide-y divide-slate-100">
          {activeMembers.map(m => (
            <div key={m.id} className="px-5 py-3 flex items-center gap-4">
              <div className="w-9 h-9 rounded-full bg-blue-100 text-blue-700 flex items-center justify-center text-sm font-bold flex-shrink-0">
                {m.employee ? initials(m.employee.first_name, m.employee.last_name) : "?"}
              </div>
              <div className="flex-1 min-w-0">
                {m.employee ? (
                  <Link to={`/employees/${m.employee_id}`} className="font-medium text-slate-700 hover:text-blue-600">
                    {m.employee.first_name} {m.employee.last_name}
                  </Link>
                ) : (
                  <p className="font-medium text-slate-700">Employee #{m.employee_id}</p>
                )}
                <p className="text-xs text-slate-400">{m.employee?.office_email}</p>
              </div>
              <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${m.role === "Lead" ? "bg-yellow-50 text-yellow-700" : "bg-slate-50 text-slate-600"}`}>
                {m.role}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

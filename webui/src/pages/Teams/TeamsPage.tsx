import { Link } from "react-router-dom";
import { Plus, Users, Eye, Pencil, Trash2 } from "lucide-react";
import PageHeader from "../../components/layout/PageHeader";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import EmptyState from "../../components/common/EmptyState";
import { useTeams, useDeleteTeam } from "../../hooks/useTeams";

const TYPE_COLORS: Record<string, string> = {
  Software: "bg-blue-50 text-blue-700",
  Hardware: "bg-orange-50 text-orange-700",
  "Cross-Functional": "bg-green-50 text-green-700",
};

export default function TeamsPage() {
  const { data: teams, isLoading } = useTeams();
  const deleteMut = useDeleteTeam();

  return (
    <div className="flex flex-col h-full">
      <PageHeader
        title="Teams"
        subtitle={`${teams?.length ?? 0} teams`}
        action={
          <button className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700">
            <Plus size={16} /> Add Team
          </button>
        }
      />
      <div className="flex-1 overflow-auto p-6">
        {isLoading ? <LoadingSpinner /> : !teams?.length ? <EmptyState /> : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {teams.map(team => (
              <div key={team.id} className="bg-white rounded-xl shadow-sm border border-slate-100 p-5 hover:shadow-md transition-shadow">
                <div className="flex items-start justify-between">
                  <div className="flex-1 min-w-0">
                    <h3 className="font-semibold text-slate-800 truncate">{team.name}</h3>
                    <div className="flex items-center gap-2 mt-1">
                      <span className="text-xs font-mono text-slate-400">{team.code}</span>
                      <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${TYPE_COLORS[team.product_type] ?? "bg-gray-50 text-gray-600"}`}>
                        {team.product_type}
                      </span>
                    </div>
                  </div>
                  <div className="flex gap-1 flex-shrink-0 ml-2">
                    <Link to={`/teams/${team.id}`} className="p-1.5 rounded hover:bg-blue-50 text-blue-600"><Eye size={14} /></Link>
                    <button className="p-1.5 rounded hover:bg-yellow-50 text-yellow-600"><Pencil size={14} /></button>
                    <button onClick={() => { if (confirm(`Delete team ${team.name}?`)) deleteMut.mutate(team.id); }} className="p-1.5 rounded hover:bg-red-50 text-red-500"><Trash2 size={14} /></button>
                  </div>
                </div>
                <p className="text-sm text-slate-500 mt-2 line-clamp-2">{team.description}</p>
                <div className="mt-3 pt-3 border-t border-slate-50 space-y-1">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-1.5 text-slate-600">
                      <Users size={14} />
                      <span className="text-sm font-semibold">{team.member_count ?? 0}</span>
                      <span className="text-xs text-slate-400">members</span>
                    </div>
                    <span className="text-xs text-slate-400">{team.department?.name}</span>
                  </div>
                  {team.team_lead && (
                    <p className="text-xs text-slate-400">Lead: <span className="text-slate-600">{team.team_lead.first_name} {team.team_lead.last_name}</span></p>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

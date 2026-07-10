import { useState } from "react";
import PageHeader from "../../components/layout/PageHeader";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import EmptyState from "../../components/common/EmptyState";
import { useAuditLogs } from "../../hooks/useAudit";
import { cn } from "../../lib/utils";

const ACTIONS = ["", "login", "login_failed", "create", "update", "delete", "read_sensitive"];

const ACTION_STYLES: Record<string, string> = {
  login: "bg-green-100 text-green-700",
  login_failed: "bg-red-100 text-red-700",
  create: "bg-blue-100 text-blue-700",
  update: "bg-amber-100 text-amber-700",
  delete: "bg-red-100 text-red-700",
  read_sensitive: "bg-purple-100 text-purple-700",
};

function DiffCell({ data }: { data: Record<string, unknown> | null }) {
  if (!data) return <span className="text-slate-300">—</span>;
  return (
    <code className="text-xs text-slate-500 break-all">
      {JSON.stringify(data)}
    </code>
  );
}

export default function AuditLogPage() {
  const [action, setAction] = useState("");
  const [entityType, setEntityType] = useState("");
  const { data: logs, isLoading } = useAuditLogs({
    action: action || undefined,
    entity_type: entityType || undefined,
  });

  return (
    <div>
      <PageHeader
        title="Audit Log"
        subtitle="Every change and every sensitive read — who did what, and when"
      />
      <div className="p-6 max-w-6xl mx-auto space-y-4">
        <div className="flex gap-3 flex-wrap">
          <select
            value={action}
            onChange={(e) => setAction(e.target.value)}
            className="px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
          >
            {ACTIONS.map((a) => (
              <option key={a} value={a}>{a === "" ? "All actions" : a}</option>
            ))}
          </select>
          <input
            value={entityType}
            onChange={(e) => setEntityType(e.target.value)}
            placeholder="Filter by entity, e.g. document"
            className="px-3 py-2 border border-slate-300 rounded-lg text-sm w-64"
          />
        </div>

        {isLoading ? (
          <LoadingSpinner />
        ) : !logs?.length ? (
          <EmptyState message="No audit entries match these filters." />
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-slate-100 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="bg-slate-50 text-left text-xs text-slate-500 uppercase tracking-wider">
                    <th className="px-4 py-3">When</th>
                    <th className="px-4 py-3">Actor</th>
                    <th className="px-4 py-3">Action</th>
                    <th className="px-4 py-3">Entity</th>
                    <th className="px-4 py-3">Details</th>
                    <th className="px-4 py-3">IP</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {logs.map((l) => (
                    <tr key={l.id} className="hover:bg-slate-50 align-top">
                      <td className="px-4 py-3 text-slate-500 whitespace-nowrap">
                        {new Date(l.created_at).toLocaleString("en-IN")}
                      </td>
                      <td className="px-4 py-3 text-slate-700">{l.actor_email ?? "—"}</td>
                      <td className="px-4 py-3">
                        <span className={cn(
                          "inline-flex px-2 py-0.5 rounded-full text-xs font-medium",
                          ACTION_STYLES[l.action] ?? "bg-slate-100 text-slate-600"
                        )}>
                          {l.action}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-slate-600 whitespace-nowrap">
                        {l.entity_type}{l.entity_id ? ` #${l.entity_id}` : ""}
                      </td>
                      <td className="px-4 py-3 max-w-[320px]"><DiffCell data={l.after ?? l.before} /></td>
                      <td className="px-4 py-3 text-slate-400 text-xs">{l.ip_address ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

import { Check, CircleDashed, FileUp, SkipForward } from "lucide-react";
import LoadingSpinner from "../common/LoadingSpinner";
import EmptyState from "../common/EmptyState";
import { useChecklist, useTaskAction } from "../../hooks/useOnboarding";
import { DOC_TYPE_LABELS } from "../../hooks/useDocuments";
import { useAuth } from "../../lib/auth";
import { cn, formatDate } from "../../lib/utils";

/** Task list for one employee's onboarding — used by “My Onboarding” and the
 * HR profile tab. Buttons follow the API's RBAC: HR can complete/skip any
 * pending task; an employee only their own employee-assigned ones. */
export default function ChecklistView({ empId }: { empId: number }) {
  const { user } = useAuth();
  const { data: checklist, isLoading } = useChecklist(empId);
  const act = useTaskAction();

  if (isLoading) return <LoadingSpinner />;
  if (!checklist) {
    return <EmptyState message="No onboarding checklist for this employee." />;
  }

  const isHR = user?.role === "hr" || user?.role === "admin";
  const isSelf = user?.employee_id === empId;
  const done = checklist.tasks.filter((t) => t.status !== "Pending").length;
  const today = new Date().toISOString().slice(0, 10);

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5">
        <div className="flex items-center justify-between">
          <p className="font-semibold text-slate-700">
            {checklist.completed_at ? "Onboarding complete 🎉" : "Onboarding in progress"}
          </p>
          <span className="text-sm text-slate-500">{done}/{checklist.tasks.length} tasks</span>
        </div>
        <div className="mt-3 h-2 bg-slate-100 rounded-full overflow-hidden">
          <div
            className="h-full bg-blue-500 rounded-full transition-all"
            style={{ width: `${checklist.tasks.length ? (done / checklist.tasks.length) * 100 : 0}%` }}
          />
        </div>
      </div>

      <ul className="space-y-2">
        {checklist.tasks.map((t) => {
          const overdue = t.status === "Pending" && t.due_date != null && t.due_date < today;
          const canAct =
            t.status === "Pending" && (isHR || (isSelf && t.assignee_role === "employee"));
          return (
            <li
              key={t.id}
              className={cn(
                "bg-white rounded-xl border p-4 flex items-center gap-3",
                t.status === "Pending" ? "border-slate-200" : "border-slate-100 opacity-70"
              )}
            >
              {t.status === "Done" ? (
                <span className="w-6 h-6 rounded-full bg-green-100 text-green-600 flex items-center justify-center flex-shrink-0"><Check size={14} /></span>
              ) : t.status === "Skipped" ? (
                <span className="w-6 h-6 rounded-full bg-slate-100 text-slate-400 flex items-center justify-center flex-shrink-0"><SkipForward size={13} /></span>
              ) : (
                <span className="w-6 h-6 rounded-full bg-blue-50 text-blue-400 flex items-center justify-center flex-shrink-0"><CircleDashed size={14} /></span>
              )}
              <div className="flex-1 min-w-0">
                <p className={cn("text-sm font-medium", t.status === "Pending" ? "text-slate-700" : "text-slate-400 line-through")}>
                  {t.title}
                </p>
                <p className="text-xs text-slate-400 flex items-center gap-2 mt-0.5">
                  {t.required_doc_type && (
                    <span className="flex items-center gap-1 text-blue-500">
                      <FileUp size={11} /> auto-completes on {DOC_TYPE_LABELS[t.required_doc_type]} upload
                    </span>
                  )}
                  <span>assignee: {t.assignee_role}</span>
                  {t.due_date && (
                    <span className={cn(overdue && "text-amber-600 font-medium")}>
                      due {formatDate(t.due_date)}{overdue && " — overdue"}
                    </span>
                  )}
                </p>
              </div>
              {canAct && (
                <div className="flex gap-1">
                  <button
                    onClick={() => act.mutate({ taskId: t.id, action: "complete" })}
                    className="px-3 py-1.5 text-xs font-medium bg-green-50 text-green-700 hover:bg-green-100 rounded-lg"
                  >
                    Mark done
                  </button>
                  {isHR && (
                    <button
                      onClick={() => act.mutate({ taskId: t.id, action: "skip" })}
                      className="px-3 py-1.5 text-xs font-medium bg-slate-50 text-slate-500 hover:bg-slate-100 rounded-lg"
                    >
                      Skip
                    </button>
                  )}
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

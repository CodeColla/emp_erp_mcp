import { useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Plus, Star, Trash2 } from "lucide-react";
import PageHeader from "../../components/layout/PageHeader";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import EmptyState from "../../components/common/EmptyState";
import {
  useCreateTemplate, useOnboardingOverview, useTemplates, type TemplateDraft,
} from "../../hooks/useOnboarding";
import { DOC_TYPES, DOC_TYPE_LABELS } from "../../hooks/useDocuments";
import { formatDate } from "../../lib/utils";

const EMPTY_ITEM = {
  title: "", description: null, required_doc_type: null,
  assignee_role: "employee" as const, due_days: 7, sort_order: 0,
};

function TemplateBuilder({ onClose }: { onClose: () => void }) {
  const create = useCreateTemplate();
  const [draft, setDraft] = useState<TemplateDraft>({
    name: "", is_default: true, items: [{ ...EMPTY_ITEM }],
  });
  const [error, setError] = useState("");

  const setItem = (idx: number, patch: Partial<(typeof draft.items)[0]>) =>
    setDraft((d) => ({
      ...d,
      items: d.items.map((it, i) => (i === idx ? { ...it, ...patch } : it)),
    }));

  const submit = async () => {
    setError("");
    if (!draft.name.trim() || draft.items.some((i) => !i.title.trim())) {
      setError("Template name and every task title are required.");
      return;
    }
    try {
      await create.mutateAsync({
        ...draft,
        items: draft.items.map((it, i) => ({ ...it, sort_order: i + 1 })),
      });
      onClose();
    } catch (e: unknown) {
      const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(typeof detail === "string" ? detail : "Failed to create template.");
    }
  };

  return (
    <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5 space-y-4">
      <h3 className="font-semibold text-slate-700">New checklist template</h3>
      <div className="flex gap-4 items-end flex-wrap">
        <div className="flex-1 min-w-[220px]">
          <label className="block text-xs font-medium text-slate-500 mb-1">Template name</label>
          <input
            value={draft.name}
            onChange={(e) => setDraft((d) => ({ ...d, name: e.target.value }))}
            placeholder="e.g. Standard Joining Kit"
            className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
          />
        </div>
        <label className="flex items-center gap-2 text-sm text-slate-600 pb-2">
          <input
            type="checkbox"
            checked={draft.is_default}
            onChange={(e) => setDraft((d) => ({ ...d, is_default: e.target.checked }))}
          />
          Default for new joiners
        </label>
      </div>

      <div className="space-y-2">
        {draft.items.map((item, idx) => (
          <div key={idx} className="grid grid-cols-1 md:grid-cols-[1fr_180px_130px_90px_40px] gap-2 items-center">
            <input
              value={item.title}
              onChange={(e) => setItem(idx, { title: e.target.value })}
              placeholder={`Task ${idx + 1} — e.g. Collect PAN card`}
              className="px-3 py-2 border border-slate-300 rounded-lg text-sm"
            />
            <select
              value={item.required_doc_type ?? ""}
              onChange={(e) => setItem(idx, { required_doc_type: e.target.value || null })}
              className="px-2 py-2 border border-slate-300 rounded-lg text-sm bg-white"
            >
              <option value="">No document link</option>
              {DOC_TYPES.map((t) => (
                <option key={t} value={t}>Auto-done: {DOC_TYPE_LABELS[t]}</option>
              ))}
            </select>
            <select
              value={item.assignee_role}
              onChange={(e) => setItem(idx, { assignee_role: e.target.value as "employee" | "hr" })}
              className="px-2 py-2 border border-slate-300 rounded-lg text-sm bg-white"
            >
              <option value="employee">Employee</option>
              <option value="hr">HR</option>
            </select>
            <input
              type="number"
              min={1}
              value={item.due_days}
              onChange={(e) => setItem(idx, { due_days: Number(e.target.value) })}
              title="Due (days after joining)"
              className="px-2 py-2 border border-slate-300 rounded-lg text-sm"
            />
            <button
              onClick={() => setDraft((d) => ({ ...d, items: d.items.filter((_, i) => i !== idx) }))}
              disabled={draft.items.length === 1}
              className="p-2 rounded-lg text-slate-400 hover:bg-red-50 hover:text-red-600 disabled:opacity-30"
            >
              <Trash2 size={15} />
            </button>
          </div>
        ))}
      </div>

      <button
        onClick={() => setDraft((d) => ({ ...d, items: [...d.items, { ...EMPTY_ITEM }] }))}
        className="flex items-center gap-1 text-sm text-blue-600 hover:text-blue-800"
      >
        <Plus size={14} /> Add task
      </button>

      {error && <p className="text-sm text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{error}</p>}

      <div className="flex justify-end gap-2">
        <button onClick={onClose} className="px-4 py-2 text-sm text-slate-600 hover:bg-slate-100 rounded-lg">
          Cancel
        </button>
        <button
          onClick={submit}
          disabled={create.isPending}
          className="px-4 py-2 text-sm bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white rounded-lg"
        >
          Create template
        </button>
      </div>
    </div>
  );
}

export default function OnboardingPage() {
  const { data: overview, isLoading } = useOnboardingOverview();
  const { data: templates } = useTemplates();
  const [building, setBuilding] = useState(false);

  return (
    <div>
      <PageHeader
        title="Onboarding"
        subtitle="Open checklists for new joiners, and reusable templates"
        action={
          <button
            onClick={() => setBuilding(true)}
            className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium px-4 py-2 rounded-lg"
          >
            <Plus size={16} /> New template
          </button>
        }
      />
      <div className="p-6 max-w-6xl mx-auto space-y-6">
        {/* How this works */}
        <div className="bg-blue-50 border border-blue-100 rounded-xl p-5 text-sm text-slate-700">
          <p className="font-semibold text-slate-800 mb-2">How onboarding works</p>
          <ol className="list-decimal list-inside space-y-1">
            <li>
              <span className="font-medium">Create a template</span> — a reusable checklist of joining
              tasks (collect Aadhaar, sign contract, provision laptop…). You usually need just one,
              marked <span className="font-medium">Default</span>.
            </li>
            <li>
              <span className="font-medium">Add an employee</span> — the default template automatically
              creates that person&apos;s own checklist. Nothing to do manually.
            </li>
            <li>
              <span className="font-medium">Watch it complete itself</span> — tasks linked to a document
              type are ticked off the moment the employee uploads that document; HR tasks are ticked
              here or on the employee&apos;s profile. Cards below show each new joiner&apos;s progress.
            </li>
          </ol>
        </div>

        {building && <TemplateBuilder onClose={() => setBuilding(false)} />}

        {/* Open checklists board */}
        <div>
          <h3 className="font-semibold text-slate-700 mb-3">In progress</h3>
          {isLoading ? (
            <LoadingSpinner />
          ) : !overview?.length ? (
            <EmptyState message="No onboarding in progress — new joiners appear here automatically." />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {overview.map((cl) => {
                const pct = cl.total_tasks ? Math.round((cl.done_tasks / cl.total_tasks) * 100) : 0;
                return (
                  <Link
                    key={cl.checklist_id}
                    to={`/hr/employees/${cl.employee_id}?tab=onboarding`}
                    className="bg-white rounded-xl shadow-sm border border-slate-100 p-5 hover:shadow-md transition-shadow block"
                  >
                    <div className="flex items-center justify-between">
                      <p className="font-semibold text-slate-800">{cl.employee_name}</p>
                      <span className="text-xs text-slate-400">{cl.emp_code}</span>
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">Started {formatDate(cl.created_at)}</p>
                    <div className="mt-3 h-2 bg-slate-100 rounded-full overflow-hidden">
                      <div className="h-full bg-blue-500 rounded-full transition-all" style={{ width: `${pct}%` }} />
                    </div>
                    <div className="flex items-center justify-between mt-2 text-xs">
                      <span className="text-slate-500">{cl.done_tasks}/{cl.total_tasks} tasks</span>
                      {cl.overdue_tasks > 0 && (
                        <span className="flex items-center gap-1 text-amber-600 font-medium">
                          <AlertTriangle size={12} /> {cl.overdue_tasks} overdue
                        </span>
                      )}
                    </div>
                  </Link>
                );
              })}
            </div>
          )}
        </div>

        {/* Templates */}
        <div>
          <h3 className="font-semibold text-slate-700 mb-3">Templates</h3>
          {!templates?.length ? (
            <EmptyState message="No templates yet — create one so new joiners get a checklist automatically." />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {templates.map((t) => (
                <div key={t.id} className="bg-white rounded-xl shadow-sm border border-slate-100 p-5">
                  <div className="flex items-center gap-2">
                    <p className="font-semibold text-slate-800">{t.name}</p>
                    {t.is_default && (
                      <span className="flex items-center gap-1 text-xs bg-amber-100 text-amber-700 px-2 py-0.5 rounded-full">
                        <Star size={11} /> Default
                      </span>
                    )}
                  </div>
                  <ul className="mt-3 space-y-1 text-sm text-slate-600">
                    {t.items.map((it) => (
                      <li key={it.id} className="flex items-center gap-2">
                        <span className="w-1.5 h-1.5 rounded-full bg-slate-300 flex-shrink-0" />
                        {it.title}
                        {it.required_doc_type && (
                          <span className="text-xs text-blue-500">
                            (auto: {DOC_TYPE_LABELS[it.required_doc_type]})
                          </span>
                        )}
                        <span className="ml-auto text-xs text-slate-400">{it.assignee_role}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

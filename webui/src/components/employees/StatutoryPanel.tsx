import { useState, type FormEvent } from "react";
import { Eye, EyeOff, Loader2, ShieldCheck } from "lucide-react";
import LoadingSpinner from "../common/LoadingSpinner";
import { useStatutoryProfile, useUpsertStatutory } from "../../hooks/useStatutory";
import { useAuth } from "../../lib/auth";

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex gap-2 text-sm">
      <dt className="text-slate-400 w-40">{label}</dt>
      <dd className="text-slate-700 font-mono">{value}</dd>
    </div>
  );
}

/** Statutory identifiers (Aadhaar/PAN/bank…) — masked by default; full reveal
 * is payroll-role-gated and audit-logged server-side. HR can edit. */
export default function StatutoryPanel({ empId }: { empId: number }) {
  const { user } = useAuth();
  const [reveal, setReveal] = useState(false);
  const { data: profile, isLoading } = useStatutoryProfile(empId, reveal);
  const upsert = useUpsertStatutory(empId);
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  const isHR = user?.role === "hr" || user?.role === "admin";

  if (isLoading) return <LoadingSpinner />;

  const masked = (last4: string | null | undefined, full?: string | null) =>
    full ?? (last4 ? `•••• ${last4}` : "—");

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    const payload = Object.fromEntries(
      Object.entries(form).filter(([, v]) => v.trim() !== "")
    );
    if (!Object.keys(payload).length) {
      setEditing(false);
      return;
    }
    try {
      await upsert.mutateAsync(payload);
      setEditing(false);
      setForm({});
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
      setError(
        Array.isArray(detail)
          ? detail.map((d: { msg?: string }) => d.msg).join("; ")
          : typeof detail === "string" ? detail : "Save failed."
      );
    }
  };

  const FIELDS: Array<[key: string, label: string, placeholder: string]> = [
    ["aadhaar_number", "Aadhaar number", "12 digits"],
    ["pan_number", "PAN", "AAAAA9999A"],
    ["uan_number", "UAN", "12 digits"],
    ["pf_number", "PF number", ""],
    ["esi_number", "ESI number", ""],
    ["bank_account_number", "Bank account", ""],
    ["bank_ifsc", "IFSC", "AAAA0XXXXXX"],
    ["name_as_per_bank", "Name as per bank", ""],
  ];

  return (
    <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold text-slate-700 flex items-center gap-2">
          <ShieldCheck size={16} className="text-emerald-500" /> Statutory identifiers
        </h3>
        <div className="flex gap-2">
          <button
            onClick={() => setReveal((r) => !r)}
            className="flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-700 px-3 py-1.5 rounded-lg hover:bg-slate-100"
            title="Reveals are audit-logged"
          >
            {reveal ? <EyeOff size={13} /> : <Eye size={13} />}
            {reveal ? "Hide" : "Reveal (logged)"}
          </button>
          {isHR && (
            <button
              onClick={() => setEditing((e) => !e)}
              className="text-xs font-medium text-blue-600 hover:text-blue-800 px-3 py-1.5 rounded-lg hover:bg-blue-50"
            >
              {editing ? "Cancel" : "Edit"}
            </button>
          )}
        </div>
      </div>

      {!editing ? (
        !profile ? (
          <p className="text-sm text-slate-400">No statutory details recorded yet.</p>
        ) : (
          <dl className="space-y-2">
            <Row label="Aadhaar" value={masked(profile.aadhaar_last4, profile.aadhaar_number)} />
            <Row label="PAN" value={masked(profile.pan_last4, profile.pan_number)} />
            <Row label="UAN" value={profile.uan_number ?? (profile.has_uan ? "•••• (on file)" : "—")} />
            <Row label="PF number" value={profile.pf_number ?? (profile.has_pf ? "•••• (on file)" : "—")} />
            <Row label="ESI number" value={profile.esi_number ?? (profile.has_esi ? "•••• (on file)" : "—")} />
            <Row label="Bank account" value={masked(profile.bank_account_last4, profile.bank_account_number)} />
            <Row label="IFSC" value={profile.bank_ifsc ?? "—"} />
            <Row label="Name as per bank" value={profile.name_as_per_bank ?? "—"} />
          </dl>
        )
      ) : (
        <form onSubmit={submit} className="space-y-3">
          <p className="text-xs text-slate-400">
            Leave a field blank to keep its current value. Numbers are encrypted at rest.
          </p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {FIELDS.map(([key, label, ph]) => (
              <div key={key}>
                <label className="block text-xs font-medium text-slate-500 mb-1">{label}</label>
                <input
                  value={form[key] ?? ""}
                  onChange={(e) => setForm((f) => ({ ...f, [key]: e.target.value }))}
                  placeholder={ph}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm font-mono"
                />
              </div>
            ))}
          </div>
          {error && <p className="text-sm text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{error}</p>}
          <button
            type="submit"
            disabled={upsert.isPending}
            className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-sm font-medium px-4 py-2 rounded-lg"
          >
            {upsert.isPending && <Loader2 size={14} className="animate-spin" />}
            Save
          </button>
        </form>
      )}
    </div>
  );
}

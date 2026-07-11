import { useState } from "react";
import { ChevronLeft, ChevronRight, Plus } from "lucide-react";
import PageHeader from "../../components/layout/PageHeader";
import { PageBody } from "../../components/ui/Misc";
import Badge, { type Tone } from "../../components/ui/Badge";
import Button from "../../components/ui/Button";
import Drawer from "../../components/ui/Drawer";
import { Modal } from "../../components/ui/Modal";
import { Select } from "../../components/ui/FilterBar";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { useToast } from "../../components/ui/Toast";
import { useCreateTicket, useTickets, useTransitionTicket } from "../../hooks/useFacilities";
import { useOffices } from "../../hooks/useDashboard";
import { formatDate } from "../../lib/utils";
import type { MaintenanceTicket } from "../../types";

const COLUMNS = ["New", "Assigned", "In Progress", "Resolved", "Closed"];
const PRIORITY_TONE: Record<string, Tone> = { Urgent: "danger", High: "warning", Medium: "info", Low: "neutral" };
const CATEGORIES = ["Electrical", "Plumbing", "HVAC", "IT", "Furniture", "Security", "Housekeeping"];

export default function MaintenancePage() {
  const { data: tickets, isLoading } = useTickets();
  const { data: offices } = useOffices();
  const transition = useTransitionTicket();
  const create = useCreateTicket();
  const toast = useToast();
  const [drawerId, setDrawerId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({ title: "", category: "Electrical", priority: "Medium", office_id: 0 });

  const move = async (t: MaintenanceTicket, dir: 1 | -1) => {
    const idx = COLUMNS.indexOf(t.status);
    const next = COLUMNS[idx + dir];
    if (!next) return;
    await transition.mutateAsync({ id: t.id, status: next });
    toast(`${t.ticket_code} → ${next}`);
  };

  const submitCreate = async () => {
    const office_id = form.office_id || offices?.[0]?.id;
    if (!form.title.trim() || !office_id) return;
    await create.mutateAsync({ ...form, office_id });
    setCreating(false);
    setForm({ title: "", category: "Electrical", priority: "Medium", office_id: 0 });
    toast("Ticket raised");
  };

  const drawerTicket = tickets?.find((t) => t.id === drawerId) ?? null;

  return (
    <div>
      <PageHeader
        title="Maintenance"
        subtitle="Track requests across offices"
        action={<Button icon={<Plus size={16} />} onClick={() => setCreating(true)}>Raise ticket</Button>}
      />
      <PageBody className="max-w-none">
        {isLoading ? <LoadingSpinner /> : (
          <div className="grid grid-cols-1 md:grid-cols-3 xl:grid-cols-5 gap-3">
            {COLUMNS.map((col) => {
              const items = (tickets ?? []).filter((t) => t.status === col);
              return (
                <div key={col} className="bg-surface-2 rounded-card p-2.5 min-h-[120px]">
                  <div className="flex items-center justify-between px-1 pb-2">
                    <span className="text-[12px] font-semibold text-muted">{col}</span>
                    <span className="text-[11px] tnum text-faint bg-surface rounded-full px-1.5">{items.length}</span>
                  </div>
                  <div className="space-y-2">
                    {items.map((t) => {
                      const idx = COLUMNS.indexOf(t.status);
                      return (
                        <div key={t.id} className="bg-surface border border-line rounded-lg p-3 cursor-pointer hover:border-primary/40" onClick={() => setDrawerId(t.id)}>
                          <div className="flex items-center justify-between">
                            <span className="text-[11px] tnum text-faint">{t.ticket_code}</span>
                            <Badge tone={PRIORITY_TONE[t.priority]}>{t.priority}</Badge>
                          </div>
                          <p className="text-[13px] text-ink mt-1 leading-snug">{t.title}</p>
                          <p className="text-[11px] text-faint mt-1">{t.office_name}</p>
                          <div className="flex justify-between mt-2" onClick={(e) => e.stopPropagation()}>
                            <button disabled={idx === 0} onClick={() => move(t, -1)} className="p-1 rounded text-faint hover:text-ink disabled:opacity-30"><ChevronLeft size={15} /></button>
                            <button disabled={idx === COLUMNS.length - 1} onClick={() => move(t, 1)} className="p-1 rounded text-faint hover:text-ink disabled:opacity-30"><ChevronRight size={15} /></button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </PageBody>

      {drawerTicket && (
        <Drawer title={<span className="flex items-center gap-2">{drawerTicket.ticket_code} <Badge status={drawerTicket.status} /></span>} onClose={() => setDrawerId(null)}>
          <div className="space-y-4">
            <div>
              <p className="text-[15px] font-semibold text-ink">{drawerTicket.title}</p>
              <div className="flex gap-2 mt-2"><Badge tone={PRIORITY_TONE[drawerTicket.priority]}>{drawerTicket.priority}</Badge><Badge tone="neutral">{drawerTicket.category}</Badge></div>
            </div>
            <dl className="space-y-2 text-[13px]">
              <div className="flex justify-between"><dt className="text-muted">Office</dt><dd className="text-ink">{drawerTicket.office_name}</dd></div>
              <div className="flex justify-between"><dt className="text-muted">Vendor</dt><dd className="text-ink">{drawerTicket.vendor_name ?? "—"}</dd></div>
              <div className="flex justify-between"><dt className="text-muted">Due</dt><dd className="text-ink tnum">{formatDate(drawerTicket.due_date)}</dd></div>
              <div className="flex justify-between"><dt className="text-muted">Raised</dt><dd className="text-ink tnum">{formatDate(drawerTicket.created_at)}</dd></div>
            </dl>
            <div className="flex gap-2 pt-2 border-t border-line">
              {COLUMNS.indexOf(drawerTicket.status) > 0 && <Button variant="subtle" size="sm" onClick={() => move(drawerTicket, -1)}>← Back</Button>}
              {COLUMNS.indexOf(drawerTicket.status) < COLUMNS.length - 1 && <Button size="sm" onClick={() => move(drawerTicket, 1)}>Move to {COLUMNS[COLUMNS.indexOf(drawerTicket.status) + 1]} →</Button>}
            </div>
          </div>
        </Drawer>
      )}

      {creating && (
        <Modal title="Raise maintenance ticket" onClose={() => setCreating(false)}>
          <div className="space-y-3">
            <div>
              <label className="block text-xs font-medium text-muted mb-1">Title</label>
              <input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="e.g. AC not cooling in Bay 3" className="w-full px-3 py-2 border border-line rounded-lg text-sm bg-surface" />
            </div>
            <div className="grid grid-cols-3 gap-2">
              <Select value={form.category} onChange={(v) => setForm({ ...form, category: v })} options={CATEGORIES.map((c) => ({ value: c, label: c }))} />
              <Select value={form.priority} onChange={(v) => setForm({ ...form, priority: v })} options={["Low", "Medium", "High", "Urgent"].map((p) => ({ value: p, label: p }))} />
              <Select value={String(form.office_id || offices?.[0]?.id || "")} onChange={(v) => setForm({ ...form, office_id: Number(v) })} options={(offices ?? []).map((o) => ({ value: String(o.id), label: o.name }))} />
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setCreating(false)}>Cancel</Button>
              <Button loading={create.isPending} onClick={submitCreate}>Raise ticket</Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}

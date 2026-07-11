import { useState } from "react";
import { Plus } from "lucide-react";
import { AxiosError } from "axios";
import PageHeader from "../../components/layout/PageHeader";
import { PageBody } from "../../components/ui/Misc";
import DataTable, { type Column } from "../../components/ui/DataTable";
import Badge from "../../components/ui/Badge";
import Button from "../../components/ui/Button";
import { Modal } from "../../components/ui/Modal";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { useToast } from "../../components/ui/Toast";
import { useMembers, useAddMember, useUpdateMember, ASSIGNABLE_ROLES, ROLE_LABEL, type Member } from "../../hooks/useOrgAdmin";
import { useOffices } from "../../hooks/useDashboard";
import { formatDate, cn } from "../../lib/utils";

function AddMemberModal({ onClose }: { onClose: () => void }) {
  const add = useAddMember();
  const { data: offices } = useOffices();
  const toast = useToast();
  const [form, setForm] = useState({ email: "", password: "", roles: ["hr"] as string[], is_org_wide: true, scope_office_ids: [] as number[] });
  const [error, setError] = useState("");

  const toggleRole = (r: string) =>
    setForm((f) => ({ ...f, roles: f.roles.includes(r) ? f.roles.filter((x) => x !== r) : [...f.roles, r] }));
  const toggleOffice = (id: number) =>
    setForm((f) => ({ ...f, scope_office_ids: f.scope_office_ids.includes(id) ? f.scope_office_ids.filter((x) => x !== id) : [...f.scope_office_ids, id] }));

  const submit = async () => {
    setError("");
    if (!form.email || form.password.length < 8 || form.roles.length === 0) {
      setError("Email, a password of 8+ characters, and at least one role are required.");
      return;
    }
    try {
      await add.mutateAsync(form);
      toast("Member added");
      onClose();
    } catch (e) {
      const d = (e as AxiosError<{ detail?: string }>).response?.data?.detail;
      setError(typeof d === "string" ? d : "Could not add member.");
    }
  };

  const chip = (active: boolean) => cn("px-2.5 py-1 rounded-full text-[12px] font-medium border transition-colors",
    active ? "bg-primary-tint text-primary border-primary/30" : "bg-surface text-muted border-line hover:border-primary/30");

  return (
    <Modal title="Add member" onClose={onClose} width="max-w-lg">
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-muted mb-1">Email</label>
            <input value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full px-3 py-2 border border-line rounded-lg text-sm bg-surface" placeholder="person@company.in" />
          </div>
          <div>
            <label className="block text-xs font-medium text-muted mb-1">Temp password</label>
            <input type="text" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="w-full px-3 py-2 border border-line rounded-lg text-sm bg-surface tnum" placeholder="min 8 chars" />
          </div>
        </div>
        <div>
          <label className="block text-xs font-medium text-muted mb-1.5">Roles</label>
          <div className="flex flex-wrap gap-1.5">
            {ASSIGNABLE_ROLES.map((r) => (
              <button key={r} onClick={() => toggleRole(r)} className={chip(form.roles.includes(r))}>{ROLE_LABEL[r]}</button>
            ))}
          </div>
        </div>
        <div>
          <label className="block text-xs font-medium text-muted mb-1.5">Data scope</label>
          <div className="flex gap-2 mb-2">
            <button onClick={() => setForm({ ...form, is_org_wide: true })} className={chip(form.is_org_wide)}>Entire organization</button>
            <button onClick={() => setForm({ ...form, is_org_wide: false })} className={chip(!form.is_org_wide)}>Specific offices</button>
          </div>
          {!form.is_org_wide && (
            <div className="flex flex-wrap gap-1.5">
              {(offices ?? []).map((o) => (
                <button key={o.id} onClick={() => toggleOffice(o.id)} className={chip(form.scope_office_ids.includes(o.id))}>{o.name}</button>
              ))}
            </div>
          )}
        </div>
        {error && <p className="text-sm text-danger-fg bg-danger-bg rounded-lg px-3 py-2">{error}</p>}
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button loading={add.isPending} onClick={submit}>Add member</Button>
        </div>
      </div>
    </Modal>
  );
}

export default function UsersRolesPage() {
  const { data: members, isLoading } = useMembers();
  const update = useUpdateMember();
  const toast = useToast();
  const [adding, setAdding] = useState(false);

  const columns: Column<Member>[] = [
    { key: "email", header: "User", render: (m) => <span className="font-medium text-ink">{m.email}</span> },
    { key: "roles", header: "Roles", render: (m) => <span className="flex flex-wrap gap-1">{m.roles.map((r) => <Badge key={r} tone={r === "super_admin" ? "accent" : "info"}>{ROLE_LABEL[r] ?? r}</Badge>)}</span> },
    { key: "scope", header: "Scope", render: (m) => m.is_org_wide ? <span className="text-muted text-[12px]">Entire org</span> : <Badge tone="warning">{`${m.scope_office_ids.length} office(s)`}</Badge> },
    { key: "last", header: "Last login", mono: true, align: "right", render: (m) => formatDate(m.last_login) },
    { key: "status", header: "Status", render: (m) => <Badge status={m.is_active ? "Active" : "Disabled"} /> },
    {
      key: "act", header: "", align: "right", render: (m) => (
        <Button size="sm" variant="subtle"
          onClick={() => { update.mutate({ userId: m.user_id, is_active: !m.is_active }); toast(m.is_active ? "Member disabled" : "Member enabled"); }}>
          {m.is_active ? "Disable" : "Enable"}
        </Button>
      ),
    },
  ];

  return (
    <div>
      <PageHeader title="Users & Roles" subtitle="People with access to this organization"
        action={<Button icon={<Plus size={16} />} onClick={() => setAdding(true)}>Add member</Button>} />
      <PageBody>
        {isLoading ? <LoadingSpinner /> : <DataTable columns={columns} rows={members ?? []} rowKey={(m) => m.user_id} />}
      </PageBody>
      {adding && <AddMemberModal onClose={() => setAdding(false)} />}
    </div>
  );
}

import { useState } from "react";
import { Link } from "react-router-dom";
import { CalendarClock, CalendarDays, Check, Plus, Trash2, Users, X } from "lucide-react";
import { AxiosError } from "axios";
import PageHeader from "../../components/layout/PageHeader";
import { PageBody, Progress } from "../../components/ui/Misc";
import { Card } from "../../components/ui/Card";
import KpiCard from "../../components/ui/KpiCard";
import DataTable, { type Column } from "../../components/ui/DataTable";
import { FilterBar, Select } from "../../components/ui/FilterBar";
import Badge from "../../components/ui/Badge";
import Button from "../../components/ui/Button";
import Tabs from "../../components/ui/Tabs";
import { Modal, ConfirmDialog } from "../../components/ui/Modal";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import EmptyState from "../../components/common/EmptyState";
import { useToast } from "../../components/ui/Toast";
import {
  LEAVE_TONE, useDecideLeave, useHolidayActions, useHolidays, useLeaveApplications,
  useLeaveApprovals, useLeaveBalances, useLeaveTypes,
} from "../../hooks/useLeaves";
import { useOffices } from "../../hooks/useDashboard";
import { formatDate } from "../../lib/utils";
import type { Holiday, LeaveApplication } from "../../types";

const TABS = [
  { id: "approvals", label: "Approvals" },
  { id: "applications", label: "All applications" },
  { id: "balances", label: "Balances" },
  { id: "holidays", label: "Holiday calendar" },
];

function periodOf(a: LeaveApplication) {
  return a.start_date === a.end_date
    ? `${formatDate(a.start_date)}${a.is_half_day ? " (half)" : ""}`
    : `${formatDate(a.start_date)} – ${formatDate(a.end_date)}`;
}

/* ── Approvals ────────────────────────────────────────────────────────────── */

function ApprovalsTab() {
  const { data: queue, isLoading } = useLeaveApprovals();
  const { approve, reject } = useDecideLeave();
  const toast = useToast();
  const [rejecting, setRejecting] = useState<LeaveApplication | null>(null);
  const [reason, setReason] = useState("");

  if (isLoading) return <LoadingSpinner />;
  if (!queue?.length) {
    return <EmptyState message="Queue is clear — no leave requests waiting for approval." />;
  }

  return (
    <>
      <div className="space-y-2">
        {queue.map((a) => (
          <Card key={a.id} className="p-4 flex items-center gap-4 flex-wrap">
            <div className="flex-1 min-w-[220px]">
              <p className="text-[13px]">
                <Link to={`/hr/employees/${a.employee_id}`} className="font-medium text-primary hover:underline">
                  {a.employee_name ?? `Employee ${a.employee_id}`}
                </Link>
                <span className="text-faint text-[11px] ml-2 tnum">{a.emp_code}</span>
              </p>
              <p className="text-[12px] text-muted mt-0.5">
                {a.leave_type?.name} · <span className="tnum">{periodOf(a)}</span> ·{" "}
                <span className="tnum">{a.num_days}d</span>
                {a.reason ? ` · ${a.reason}` : ""}
              </p>
            </div>
            <Badge tone={LEAVE_TONE[a.status]}>{a.status}</Badge>
            <div className="flex gap-2">
              <Button size="sm" variant="danger" icon={<X size={14} />}
                onClick={() => { setRejecting(a); setReason(""); }}>Reject</Button>
              <Button size="sm" icon={<Check size={14} />}
                onClick={async () => {
                  await approve.mutateAsync(a.id);
                  toast(`Leave approved · ${a.employee_name ?? ""} · balance updated`);
                }}>Approve</Button>
            </div>
          </Card>
        ))}
      </div>

      {rejecting && (
        <Modal title="Reject leave request" onClose={() => setRejecting(null)}>
          <div className="space-y-3">
            <p className="text-[13px] text-muted">
              {rejecting.employee_name} · {periodOf(rejecting)} · {rejecting.num_days} day(s).
              The employee sees this reason, and the reserved days are returned to their balance.
            </p>
            <textarea autoFocus rows={3} value={reason} onChange={(e) => setReason(e.target.value)}
              placeholder="e.g. team coverage that week"
              className="w-full px-3 py-2 border border-line rounded-lg text-sm bg-surface text-ink" />
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setRejecting(null)}>Cancel</Button>
              <Button variant="danger" disabled={!reason.trim()} loading={reject.isPending}
                onClick={async () => {
                  await reject.mutateAsync({ id: rejecting.id, rejection_reason: reason.trim() });
                  toast("Leave request rejected");
                  setRejecting(null);
                }}>Reject</Button>
            </div>
          </div>
        </Modal>
      )}
    </>
  );
}

/* ── All applications ─────────────────────────────────────────────────────── */

function ApplicationsTab() {
  const year = new Date().getFullYear();
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const { data, isLoading } = useLeaveApplications({ status: status || undefined, year, page, limit: 20 });

  const columns: Column<LeaveApplication>[] = [
    {
      key: "emp", header: "Employee", render: (a) => (
        <>
          <Link to={`/hr/employees/${a.employee_id}`} className="font-medium text-primary hover:underline">
            {a.employee_name ?? `#${a.employee_id}`}
          </Link>
          <span className="text-faint text-[11px] ml-2 tnum">{a.emp_code}</span>
        </>
      ),
    },
    { key: "type", header: "Type", render: (a) => a.leave_type?.name ?? "—" },
    { key: "period", header: "Period", mono: true, render: periodOf },
    { key: "days", header: "Days", align: "right", mono: true, render: (a) => a.num_days },
    { key: "reason", header: "Reason", render: (a) => <span className="text-muted">{a.reason ?? "—"}</span> },
    { key: "status", header: "Status", render: (a) => <Badge tone={LEAVE_TONE[a.status]}>{a.status}</Badge> },
    { key: "applied", header: "Applied", align: "right", mono: true, render: (a) => formatDate(a.created_at) },
  ];

  const total = data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / 20));

  return (
    <div className="space-y-4">
      <FilterBar count={`${total} request(s)`}>
        <Select value={status} onChange={(v) => { setStatus(v); setPage(1); }} placeholder="All statuses"
          options={["Pending", "Approved", "Rejected", "Cancelled"].map((s) => ({ value: s, label: s }))} />
      </FilterBar>
      {isLoading ? <LoadingSpinner /> : (
        <>
          <DataTable columns={columns} rows={data?.data ?? []} rowKey={(a) => a.id} />
          {pages > 1 && (
            <div className="flex items-center justify-end gap-2 text-[13px]">
              <Button size="sm" variant="subtle" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
              <span className="text-muted tnum">Page {page} of {pages}</span>
              <Button size="sm" variant="subtle" disabled={page >= pages} onClick={() => setPage((p) => p + 1)}>Next</Button>
            </div>
          )}
        </>
      )}
    </div>
  );
}

/* ── Balances ─────────────────────────────────────────────────────────────── */

function BalancesTab() {
  const year = new Date().getFullYear();
  const { data: types } = useLeaveTypes();
  const [typeId, setTypeId] = useState("");
  const { data: balances, isLoading } = useLeaveBalances({ year });

  const rows = (balances ?? []).filter((b) => !typeId || b.leave_type_id === Number(typeId));

  const columns: Column<(typeof rows)[number]>[] = [
    { key: "emp", header: "Employee", render: (b) => (
      <Link to={`/hr/employees/${b.employee_id}`} className="text-primary hover:underline">
        #{b.employee_id}
      </Link>
    ) },
    { key: "type", header: "Leave type", render: (b) => b.leave_type?.name ?? `Type ${b.leave_type_id}` },
    { key: "alloc", header: "Allocated", align: "right", mono: true, render: (b) => b.allocated },
    { key: "used", header: "Used", align: "right", mono: true, render: (b) => b.used },
    { key: "pending", header: "Pending", align: "right", mono: true,
      render: (b) => b.pending > 0 ? <span className="text-warning-fg">{b.pending}</span> : b.pending },
    { key: "avail", header: "Available", align: "right", mono: true,
      render: (b) => <span className="font-semibold">{b.balance}</span> },
    { key: "bar", header: "", width: "140px", render: (b) => (
      <Progress value={b.allocated ? (b.used / b.allocated) * 100 : 0} />
    ) },
  ];

  return (
    <div className="space-y-4">
      <FilterBar count={`${rows.length} row(s)`}>
        <Select value={typeId} onChange={setTypeId} placeholder="All leave types"
          options={(types ?? []).map((t) => ({ value: String(t.id), label: t.name }))} />
      </FilterBar>
      {isLoading ? <LoadingSpinner /> : (
        <DataTable columns={columns} rows={rows.slice(0, 200)} rowKey={(b) => b.id}
          empty="No balances for this year yet." />
      )}
    </div>
  );
}

/* ── Holidays ─────────────────────────────────────────────────────────────── */

function HolidaysTab() {
  const year = new Date().getFullYear();
  const { data: holidays, isLoading } = useHolidays({ year });
  const { data: offices } = useOffices();
  const { create, remove } = useHolidayActions();
  const toast = useToast();
  const [adding, setAdding] = useState(false);
  const [deleting, setDeleting] = useState<Holiday | null>(null);
  const [form, setForm] = useState({ holiday_date: "", name: "", office_id: "", is_optional: false });
  const [error, setError] = useState("");

  const columns: Column<Holiday>[] = [
    { key: "date", header: "Date", mono: true, width: "130px", render: (h) => formatDate(h.holiday_date) },
    { key: "name", header: "Holiday", render: (h) => <span className="text-ink font-medium">{h.name}</span> },
    { key: "scope", header: "Applies to", render: (h) => (
      <span className="text-muted">{h.office_name ?? "All offices"}</span>
    ) },
    { key: "kind", header: "", render: (h) => h.is_optional ? <Badge tone="neutral">Optional</Badge> : null },
    { key: "act", header: "", align: "right", render: (h) => (
      <button onClick={() => setDeleting(h)} title="Delete"
        className="p-2 rounded-lg text-faint hover:bg-danger-bg hover:text-danger-fg transition-colors">
        <Trash2 size={15} />
      </button>
    ) },
  ];

  const submit = async () => {
    setError("");
    try {
      await create.mutateAsync({
        holiday_date: form.holiday_date, name: form.name.trim(),
        office_id: form.office_id ? Number(form.office_id) : null,
        is_optional: form.is_optional,
      });
      toast("Holiday added");
      setAdding(false);
      setForm({ holiday_date: "", name: "", office_id: "", is_optional: false });
    } catch (e) {
      const d = (e as AxiosError<{ detail?: string }>).response?.data?.detail;
      setError(typeof d === "string" ? d : "Could not add the holiday.");
    }
  };

  const input = "w-full px-3 py-2 border border-line rounded-lg text-sm bg-surface text-ink";

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-[12px] text-muted">
          Holidays reduce the leave days deducted from an employee. Office-specific
          entries apply only to that location — which is why a Bengaluru employee and
          a Pune employee can spend different leave for the same dates.
        </p>
        <Button size="sm" icon={<Plus size={15} />} onClick={() => setAdding(true)}>Add holiday</Button>
      </div>
      {isLoading ? <LoadingSpinner /> : (
        <DataTable columns={columns} rows={holidays ?? []} rowKey={(h) => h.id}
          empty="No holidays configured for this year." />
      )}

      {adding && (
        <Modal title="Add holiday" onClose={() => setAdding(false)}>
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-muted mb-1">Date</label>
                <input type="date" className={input} value={form.holiday_date}
                  onChange={(e) => setForm({ ...form, holiday_date: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-medium text-muted mb-1">Applies to</label>
                <Select value={form.office_id} onChange={(v) => setForm({ ...form, office_id: v })}
                  placeholder="All offices"
                  options={(offices ?? []).map((o) => ({ value: String(o.id), label: o.name }))} />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-muted mb-1">Name</label>
              <input className={input} value={form.name} placeholder="e.g. Kannada Rajyotsava"
                onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <label className="flex items-center gap-2 text-[13px] text-muted">
              <input type="checkbox" checked={form.is_optional}
                onChange={(e) => setForm({ ...form, is_optional: e.target.checked })} />
              Optional / restricted holiday (listed, but still a working day)
            </label>
            {error && <p className="text-sm text-danger-fg bg-danger-bg rounded-lg px-3 py-2">{error}</p>}
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setAdding(false)}>Cancel</Button>
              <Button loading={create.isPending} disabled={!form.holiday_date || form.name.trim().length < 2}
                onClick={submit}>Add holiday</Button>
            </div>
          </div>
        </Modal>
      )}

      {deleting && (
        <ConfirmDialog
          title="Delete holiday" tone="danger" confirmLabel="Delete"
          loading={remove.isPending}
          message={`“${deleting.name}” on ${formatDate(deleting.holiday_date)} will no longer be a holiday. Leave requests already approved keep the days they were granted.`}
          onConfirm={async () => { await remove.mutateAsync(deleting.id); toast("Holiday deleted"); setDeleting(null); }}
          onClose={() => setDeleting(null)}
        />
      )}
    </div>
  );
}

/* ── Page ─────────────────────────────────────────────────────────────────── */

export default function LeavePage() {
  const [tab, setTab] = useState("approvals");
  const year = new Date().getFullYear();
  const { data: queue } = useLeaveApprovals();
  const { data: holidays } = useHolidays({ year });
  const { data: onLeave } = useLeaveApplications({ status: "Approved", year, limit: 200 });

  const today = new Date().toISOString().slice(0, 10);
  const onLeaveToday = (onLeave?.data ?? []).filter((a) => a.start_date <= today && a.end_date >= today).length;
  const nextHoliday = (holidays ?? []).find((h) => h.holiday_date >= today && !h.is_optional);

  return (
    <div>
      <PageHeader
        title="Leave"
        subtitle="Applications & approvals · balances · holiday calendar by office / state"
      />
      <PageBody className="space-y-6">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <KpiCard label="Pending approvals" value={queue?.length ?? 0}
            deltaTone={queue?.length ? "warning" : "neutral"}
            delta={queue?.length ? "awaiting your decision" : "all clear"}
            icon={<CalendarClock size={16} />} />
          <KpiCard label="On leave today" value={onLeaveToday} icon={<Users size={16} />} />
          <KpiCard label="Holidays this year" value={holidays?.length ?? 0} icon={<CalendarDays size={16} />} />
          <KpiCard label="Next holiday"
            value={nextHoliday ? formatDate(nextHoliday.holiday_date) : "—"}
            delta={nextHoliday?.name} icon={<CalendarDays size={16} />} />
        </div>

        <Tabs tabs={TABS} active={tab} onChange={setTab} />
        {tab === "approvals" && <ApprovalsTab />}
        {tab === "applications" && <ApplicationsTab />}
        {tab === "balances" && <BalancesTab />}
        {tab === "holidays" && <HolidaysTab />}
      </PageBody>
    </div>
  );
}

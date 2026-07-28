import { useEffect, useState } from "react";
import { CalendarDays, Plus } from "lucide-react";
import { AxiosError } from "axios";
import PageHeader from "../../components/layout/PageHeader";
import { PageBody, Progress } from "../../components/ui/Misc";
import { Card, CardHeader } from "../../components/ui/Card";
import DataTable, { type Column } from "../../components/ui/DataTable";
import Badge from "../../components/ui/Badge";
import Button from "../../components/ui/Button";
import { Modal, ConfirmDialog } from "../../components/ui/Modal";
import { Select } from "../../components/ui/FilterBar";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import EmptyState from "../../components/common/EmptyState";
import { useToast } from "../../components/ui/Toast";
import {
  LEAVE_TONE, useApplyLeave, useDecideLeave, useHolidays, useLeaveApplications,
  useLeaveBalances, useLeaveTypes, usePreviewLeave,
} from "../../hooks/useLeaves";
import { useAuth } from "../../lib/auth";
import { formatDate } from "../../lib/utils";
import type { LeaveApplication, LeavePreview } from "../../types";

function ApplyModal({ onClose }: { onClose: () => void }) {
  const { data: types } = useLeaveTypes();
  const apply = useApplyLeave();
  const preview = usePreviewLeave();
  const toast = useToast();
  const [form, setForm] = useState({ leave_type_id: 0, start_date: "", end_date: "", reason: "", is_half_day: false });
  const [quote, setQuote] = useState<LeavePreview | null>(null);
  const [error, setError] = useState("");

  const selected = types?.find((t) => t.id === form.leave_type_id);

  // Ask the server what this range actually costs — never compute it here.
  useEffect(() => {
    if (!form.leave_type_id || !form.start_date || !form.end_date) { setQuote(null); return; }
    let cancelled = false;
    preview.mutateAsync({
      leave_type_id: form.leave_type_id, start_date: form.start_date,
      end_date: form.end_date, is_half_day: form.is_half_day,
    }).then((q) => { if (!cancelled) setQuote(q); })
      .catch(() => { if (!cancelled) setQuote(null); });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [form.leave_type_id, form.start_date, form.end_date, form.is_half_day]);

  const submit = async () => {
    setError("");
    try {
      await apply.mutateAsync({
        leave_type_id: form.leave_type_id, start_date: form.start_date,
        end_date: form.end_date, reason: form.reason || undefined,
        is_half_day: form.is_half_day,
      });
      toast("Leave request submitted for approval");
      onClose();
    } catch (e) {
      const d = (e as AxiosError<{ detail?: string }>).response?.data?.detail;
      setError(typeof d === "string" ? d : "Could not submit the request.");
    }
  };

  const input = "w-full px-3 py-2 border border-line rounded-lg text-sm bg-surface text-ink";
  const ready = form.leave_type_id && form.start_date && form.end_date
    && quote && quote.num_days > 0 && quote.sufficient;

  return (
    <Modal title="Apply for leave" onClose={onClose} width="max-w-lg">
      <div className="space-y-3">
        <div>
          <label className="block text-xs font-medium text-muted mb-1">Leave type</label>
          <Select
            value={String(form.leave_type_id || "")}
            onChange={(v) => setForm({ ...form, leave_type_id: Number(v), is_half_day: false })}
            placeholder="Select a leave type"
            options={(types ?? []).map((t) => ({
              value: String(t.id),
              label: t.is_paid ? t.name : `${t.name} (unpaid)`,
            }))}
          />
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-muted mb-1">From</label>
            <input type="date" className={input} value={form.start_date}
              onChange={(e) => setForm({
                ...form, start_date: e.target.value,
                end_date: form.is_half_day ? e.target.value : (form.end_date || e.target.value),
              })} />
          </div>
          <div>
            <label className="block text-xs font-medium text-muted mb-1">To</label>
            <input type="date" className={input} value={form.end_date} disabled={form.is_half_day}
              min={form.start_date}
              onChange={(e) => setForm({ ...form, end_date: e.target.value })} />
          </div>
        </div>
        {selected?.half_day_allowed && (
          <label className="flex items-center gap-2 text-[13px] text-muted">
            <input type="checkbox" checked={form.is_half_day}
              onChange={(e) => setForm({
                ...form, is_half_day: e.target.checked,
                end_date: e.target.checked ? form.start_date : form.end_date,
              })} />
            Half day (single date)
          </label>
        )}
        <div>
          <label className="block text-xs font-medium text-muted mb-1">Reason</label>
          <textarea rows={2} className={input} value={form.reason}
            onChange={(e) => setForm({ ...form, reason: e.target.value })}
            placeholder="Optional" />
        </div>

        {/* Server's authoritative quote */}
        {quote && (
          <div className="bg-surface-2 border border-line rounded-lg px-3 py-2.5 text-[13px] space-y-1">
            <div className="flex justify-between">
              <span className="text-muted">Leave days deducted</span>
              <span className="text-ink font-semibold tnum">{quote.num_days}</span>
            </div>
            {quote.weekend_days_excluded > 0 && (
              <p className="text-[12px] text-faint">
                {quote.weekend_days_excluded} weekend day(s) in this range are not counted.
              </p>
            )}
            {quote.holidays.length > 0 && (
              <p className="text-[12px] text-faint">
                Holidays excluded: {quote.holidays.map((h) => formatDate(h)).join(", ")}
              </p>
            )}
            {quote.balance_after != null && (
              <div className="flex justify-between">
                <span className="text-muted">Balance after</span>
                <span className="tnum text-ink">{quote.balance_after}</span>
              </div>
            )}
            {!quote.is_paid && <p className="text-[12px] text-warning-fg">Unpaid — this will reduce your pay.</p>}
            {quote.message && <p className="text-[12px] text-danger-fg">{quote.message}</p>}
          </div>
        )}

        {error && <p className="text-sm text-danger-fg bg-danger-bg rounded-lg px-3 py-2">{error}</p>}
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button loading={apply.isPending} disabled={!ready} onClick={submit}>Submit request</Button>
        </div>
      </div>
    </Modal>
  );
}

export default function MyLeavePage() {
  const { user } = useAuth();
  const year = new Date().getFullYear();
  const empId = user?.employee_id ?? null;
  const { data: balances, isLoading: balLoading } = useLeaveBalances({ year });
  const { data: apps, isLoading: appsLoading } = useLeaveApplications({ employee_id: empId ?? undefined, limit: 50 });
  const { data: holidays } = useHolidays({ year });
  const { cancel } = useDecideLeave();
  const toast = useToast();
  const [applying, setApplying] = useState(false);
  const [cancelling, setCancelling] = useState<LeaveApplication | null>(null);

  if (!empId) {
    return (
      <div>
        <PageHeader title="My Leave" />
        <EmptyState message="Your login isn't linked to an employee record — ask HR to link it." />
      </div>
    );
  }

  const upcoming = (holidays ?? [])
    .filter((h) => h.holiday_date >= new Date().toISOString().slice(0, 10))
    .slice(0, 5);

  const columns: Column<LeaveApplication>[] = [
    { key: "type", header: "Type", render: (a) => a.leave_type?.name ?? "—" },
    {
      key: "period", header: "Period", mono: true,
      render: (a) => a.start_date === a.end_date
        ? `${formatDate(a.start_date)}${a.is_half_day ? " (half)" : ""}`
        : `${formatDate(a.start_date)} – ${formatDate(a.end_date)}`,
    },
    { key: "days", header: "Days", align: "right", mono: true, render: (a) => a.num_days },
    {
      key: "status", header: "Status", render: (a) => (
        <>
          <Badge tone={LEAVE_TONE[a.status]}>{a.status}</Badge>
          {a.status === "Rejected" && a.rejection_reason && (
            <p className="text-[11px] text-danger-fg mt-1">{a.rejection_reason}</p>
          )}
        </>
      ),
    },
    { key: "applied", header: "Applied", align: "right", mono: true, render: (a) => formatDate(a.created_at) },
    {
      key: "act", header: "", align: "right", render: (a) =>
        ["Pending", "Approved"].includes(a.status)
          ? <Button size="sm" variant="subtle" onClick={() => setCancelling(a)}>Cancel</Button>
          : null,
    },
  ];

  return (
    <div>
      <PageHeader
        title="My Leave"
        subtitle="Your balance, requests and history"
        action={<Button icon={<Plus size={16} />} onClick={() => setApplying(true)}>Apply for leave</Button>}
      />
      <PageBody className="space-y-6">
        {/* Balances */}
        {balLoading ? <LoadingSpinner /> : (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {(balances ?? []).filter((b) => (b.leave_type?.is_paid ?? true)).map((b) => {
              const pct = b.allocated ? (b.used / b.allocated) * 100 : 0;
              return (
                <Card key={b.id} className="p-4">
                  <p className="text-[12px] text-muted">{b.leave_type?.name ?? `Type ${b.leave_type_id}`}</p>
                  <p className="text-[24px] font-semibold text-ink tnum leading-none mt-1">{b.balance}</p>
                  <p className="text-[11px] text-faint mt-0.5">of {b.allocated} available</p>
                  <Progress value={pct} className="mt-2" />
                  {b.pending > 0 && (
                    <p className="text-[11px] text-warning-fg mt-1.5 tnum">{b.pending} day(s) pending approval</p>
                  )}
                </Card>
              );
            })}
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-[1.7fr_1fr] gap-6">
          <div>
            <h3 className="text-[14px] font-semibold text-ink mb-3">My requests</h3>
            {appsLoading ? <LoadingSpinner /> : (
              <DataTable columns={columns} rows={apps?.data ?? []} rowKey={(a) => a.id}
                empty="No leave requests yet — use “Apply for leave” to raise one." />
            )}
          </div>
          <Card>
            <CardHeader title="Upcoming holidays" />
            <div className="p-5">
              {upcoming.length === 0 ? (
                <p className="text-[13px] text-muted">No holidays left this year.</p>
              ) : (
                <ul className="divide-y divide-line-2">
                  {upcoming.map((h) => (
                    <li key={h.id} className="flex items-center gap-3 py-2.5 text-[13px]">
                      <CalendarDays size={14} className="text-faint flex-shrink-0" />
                      <span className="tnum text-muted w-[86px]">{formatDate(h.holiday_date)}</span>
                      <span className="text-ink flex-1">{h.name}</span>
                      {h.is_optional && <Badge tone="neutral">Optional</Badge>}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </Card>
        </div>
      </PageBody>

      {applying && <ApplyModal onClose={() => setApplying(false)} />}
      {cancelling && (
        <ConfirmDialog
          title="Cancel leave request"
          tone="danger"
          confirmLabel="Cancel request"
          loading={cancel.isPending}
          message={cancelling.status === "Approved"
            ? `This approved leave will be withdrawn and ${cancelling.num_days} day(s) returned to your balance.`
            : "This pending request will be withdrawn and the reserved days released."}
          onConfirm={async () => {
            await cancel.mutateAsync({ id: cancelling.id });
            toast("Leave request cancelled");
            setCancelling(null);
          }}
          onClose={() => setCancelling(null)}
        />
      )}
    </div>
  );
}

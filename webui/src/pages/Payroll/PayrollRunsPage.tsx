import { useState } from "react";
import { useNavigate } from "react-router-dom";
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
import { useCreateRun, usePayrollRuns } from "../../hooks/usePayroll";
import { formatINRCompact, MONTHS } from "../../lib/utils";
import type { PayrollRun } from "../../types";

export default function PayrollRunsPage() {
  const { data: runs, isLoading } = usePayrollRuns();
  const create = useCreateRun();
  const navigate = useNavigate();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const now = new Date();
  const [month, setMonth] = useState(now.getMonth() + 1);
  const [year, setYear] = useState(now.getFullYear());
  const [error, setError] = useState("");

  const columns: Column<PayrollRun>[] = [
    { key: "period", header: "Period", render: (r) => <span className="font-medium text-ink">{MONTHS[r.payroll_month]} {r.payroll_year}</span> },
    { key: "status", header: "Status", render: (r) => <Badge status={r.status} /> },
    { key: "emps", header: "Employees", align: "right", mono: true, render: (r) => r.employee_count },
    { key: "gross", header: "Gross", align: "right", mono: true, render: (r) => formatINRCompact(r.total_gross) },
    { key: "ded", header: "Deductions", align: "right", mono: true, render: (r) => formatINRCompact(r.total_deductions) },
    { key: "net", header: "Net", align: "right", mono: true, render: (r) => formatINRCompact(r.total_net) },
  ];

  const submit = async () => {
    setError("");
    try {
      const run = await create.mutateAsync({ month, year });
      setOpen(false);
      toast("Draft payroll run created");
      navigate(`/pay/runs/${run.id}`);
    } catch (e) {
      const d = (e as AxiosError<{ detail?: string }>).response?.data?.detail;
      setError(typeof d === "string" ? d : "Could not create run.");
    }
  };

  return (
    <div>
      <PageHeader
        title="Payroll Runs"
        subtitle="Monthly cycles — Draft → Review → Finalized → Paid"
        action={<Button icon={<Plus size={16} />} onClick={() => setOpen(true)}>New run</Button>}
      />
      <PageBody>
        {isLoading ? <LoadingSpinner /> : (
          <DataTable columns={columns} rows={runs ?? []} rowKey={(r) => r.id} onRowClick={(r) => navigate(`/pay/runs/${r.id}`)} empty="No payroll runs yet." />
        )}
      </PageBody>

      {open && (
        <Modal title="New payroll run" onClose={() => setOpen(false)}>
          <div className="space-y-4">
            <p className="text-[13px] text-muted">Generates a draft run for the period, prorating pay by recorded attendance.</p>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-muted mb-1">Month</label>
                <select value={month} onChange={(e) => setMonth(Number(e.target.value))} className="w-full px-3 py-2 border border-line rounded-lg text-sm bg-surface">
                  {MONTHS.slice(1).map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-muted mb-1">Year</label>
                <input type="number" value={year} onChange={(e) => setYear(Number(e.target.value))} className="w-full px-3 py-2 border border-line rounded-lg text-sm bg-surface tnum" />
              </div>
            </div>
            {error && <p className="text-[13px] text-danger-fg bg-danger-bg rounded-lg px-3 py-2">{error}</p>}
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
              <Button loading={create.isPending} onClick={submit}>Create draft</Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}

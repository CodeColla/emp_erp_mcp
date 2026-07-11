import { useState } from "react";
import { Receipt } from "lucide-react";
import PageHeader from "../../components/layout/PageHeader";
import { PageBody } from "../../components/ui/Misc";
import DataTable, { type Column } from "../../components/ui/DataTable";
import Badge from "../../components/ui/Badge";
import Button from "../../components/ui/Button";
import { Modal } from "../../components/ui/Modal";
import { Select } from "../../components/ui/FilterBar";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import EmptyState from "../../components/common/EmptyState";
import { usePayrollRun, usePayrollRuns } from "../../hooks/usePayroll";
import { formatINRCompact, MONTHS } from "../../lib/utils";
import type { PayrollRunRow } from "../../types";

/** Payslips are the per-employee rows of a finalized/paid run; the payslip
 * itself is a printable modal (browser print → PDF). */
export default function PayslipsPage() {
  const { data: runs } = usePayrollRuns();
  const issued = (runs ?? []).filter((r) => r.status === "Finalized" || r.status === "Paid");
  const [runId, setRunId] = useState<number | null>(null);
  const activeRunId = runId ?? issued[0]?.id ?? null;
  const { data: run, isLoading } = usePayrollRun(activeRunId);
  const [slip, setSlip] = useState<PayrollRunRow | null>(null);
  const runMeta = issued.find((r) => r.id === activeRunId);

  const columns: Column<PayrollRunRow>[] = [
    { key: "emp", header: "Employee", render: (r) => <><span className="font-medium text-ink">{r.employee_name}</span> <span className="text-faint text-[11px] ml-1">{r.emp_code}</span></> },
    { key: "gross", header: "Gross", align: "right", mono: true, render: (r) => formatINRCompact(r.gross_earnings) },
    { key: "net", header: "Net pay", align: "right", mono: true, render: (r) => formatINRCompact(r.net_pay) },
    { key: "status", header: "Payment", render: (r) => <Badge status={r.payment_status} /> },
    { key: "act", header: "", align: "right", render: (r) => <Button size="sm" variant="subtle" icon={<Receipt size={13} />} onClick={() => setSlip(r)}>Payslip</Button> },
  ];

  return (
    <div>
      <PageHeader title="Payslips" subtitle="Issued for finalized and paid runs" />
      <PageBody className="space-y-4">
        {issued.length === 0 ? (
          <EmptyState message="No payslips yet — finalize a payroll run to issue them." />
        ) : (
          <>
            <div className="flex items-center gap-2">
              <span className="text-[13px] text-muted">Run:</span>
              <Select
                value={String(activeRunId ?? "")}
                onChange={(v) => setRunId(Number(v))}
                options={issued.map((r) => ({ value: String(r.id), label: `${MONTHS[r.payroll_month]} ${r.payroll_year} (${r.status})` }))}
              />
            </div>
            {isLoading || !run ? <LoadingSpinner /> : <DataTable columns={columns} rows={run.rows} rowKey={(r) => r.employee_id} />}
          </>
        )}
      </PageBody>

      {slip && runMeta && (
        <Modal title="Payslip" onClose={() => setSlip(null)} width="max-w-lg">
          <div className="space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <div>
                <p className="text-[15px] font-semibold text-ink">{slip.employee_name}</p>
                <p className="text-[12px] text-faint">{slip.emp_code}</p>
              </div>
              <div className="text-right">
                <p className="text-[13px] font-medium text-ink">{MONTHS[runMeta.payroll_month]} {runMeta.payroll_year}</p>
                <Badge status={slip.payment_status} />
              </div>
            </div>
            <dl className="space-y-2 text-[13px]">
              <div className="flex justify-between"><dt className="text-muted">Days worked</dt><dd className="tnum text-ink">{slip.days_worked}</dd></div>
              <div className="flex justify-between"><dt className="text-muted">Loss of pay (days)</dt><dd className="tnum text-ink">{slip.days_absent}</dd></div>
              <div className="flex justify-between border-t border-line pt-2"><dt className="text-muted">Gross earnings</dt><dd className="tnum text-ink">{formatINRCompact(slip.gross_earnings)}</dd></div>
              <div className="flex justify-between"><dt className="text-muted">Deductions</dt><dd className="tnum text-danger-fg">− {formatINRCompact(slip.total_deductions)}</dd></div>
              <div className="flex justify-between border-t border-line pt-2 text-[15px] font-semibold"><dt className="text-ink">Net pay</dt><dd className="tnum text-ink">{formatINRCompact(slip.net_pay)}</dd></div>
            </dl>
            <div className="flex justify-end">
              <Button variant="subtle" onClick={() => window.print()}>Print / Save PDF</Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}

import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Lock } from "lucide-react";
import PageHeader from "../../components/layout/PageHeader";
import { PageBody } from "../../components/ui/Misc";
import DataTable, { type Column } from "../../components/ui/DataTable";
import Button from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/Modal";
import { Card } from "../../components/ui/Card";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { useToast } from "../../components/ui/Toast";
import { useAdvanceRun, usePayrollRun } from "../../hooks/usePayroll";
import { cn, formatINRCompact, MONTHS } from "../../lib/utils";
import type { PayrollRunRow } from "../../types";

const FLOW = ["Draft", "Review", "Finalized", "Paid"] as const;
const NEXT_LABEL: Record<string, string> = {
  Draft: "Send to review", Review: "Finalize run", Finalized: "Mark as paid",
};

export default function PayrollRunDetailPage() {
  const { id } = useParams<{ id: string }>();
  const runId = Number(id);
  const { data: run, isLoading } = usePayrollRun(runId);
  const advance = useAdvanceRun();
  const toast = useToast();
  const [confirm, setConfirm] = useState(false);

  if (isLoading || !run) return <LoadingSpinner />;

  const stepIdx = FLOW.indexOf(run.status as typeof FLOW[number]);
  const nextLabel = NEXT_LABEL[run.status];
  const finalizing = run.status === "Review";

  const doAdvance = async () => {
    await advance.mutateAsync(runId);
    setConfirm(false);
    toast("Run advanced");
  };

  const columns: Column<PayrollRunRow>[] = [
    { key: "emp", header: "Employee", render: (r) => <><span className="font-medium text-ink">{r.employee_name}</span> <span className="text-faint text-[11px] ml-1">{r.emp_code}</span></> },
    { key: "worked", header: "Worked", align: "right", mono: true, render: (r) => r.days_worked },
    { key: "lop", header: "LOP", align: "right", mono: true, render: (r) => r.days_absent > 0 ? <span className="text-warning-fg">{r.days_absent}</span> : "0" },
    { key: "gross", header: "Gross", align: "right", mono: true, render: (r) => formatINRCompact(r.gross_earnings) },
    { key: "ded", header: "Deductions", align: "right", mono: true, render: (r) => formatINRCompact(r.total_deductions) },
    { key: "net", header: "Net pay", align: "right", mono: true, render: (r) => <span className="font-semibold">{formatINRCompact(r.net_pay)}</span> },
  ];

  return (
    <div>
      <PageHeader
        title={`Payroll — ${MONTHS[run.payroll_month]} ${run.payroll_year}`}
        subtitle={`${run.employee_count} employees · net ${formatINRCompact(run.total_net)}`}
        action={nextLabel && (
          <Button
            icon={finalizing ? <Lock size={15} /> : undefined}
            variant={finalizing ? "danger" : "primary"}
            onClick={() => setConfirm(true)}
          >
            {nextLabel}
          </Button>
        )}
      />
      <PageBody className="space-y-5">
        <Link to="/pay/runs" className="inline-flex items-center gap-2 text-[13px] text-muted hover:text-ink">
          <ArrowLeft size={15} /> All runs
        </Link>

        {/* Stepper */}
        <Card>
          <div className="p-5 flex items-center gap-2">
            {FLOW.map((s, i) => (
              <div key={s} className="flex items-center gap-2 flex-1 last:flex-none">
                <div className={cn(
                  "flex items-center gap-2 px-3 py-1.5 rounded-full text-[12px] font-medium",
                  i < stepIdx ? "bg-success-bg text-success-fg"
                    : i === stepIdx ? "bg-primary-tint text-primary"
                    : "bg-surface-2 text-faint",
                )}>
                  <span className="tnum">{i + 1}</span> {s}
                </div>
                {i < FLOW.length - 1 && <div className={cn("h-px flex-1", i < stepIdx ? "bg-success-fg/40" : "bg-line")} />}
              </div>
            ))}
          </div>
        </Card>

        {run.status === "Finalized" || run.status === "Paid" ? (
          <p className="text-[12px] text-muted flex items-center gap-1.5"><Lock size={12} /> This run is locked and read-only.</p>
        ) : null}

        <DataTable columns={columns} rows={run.rows} rowKey={(r) => r.employee_id} />
      </PageBody>

      {confirm && (
        <ConfirmDialog
          title={finalizing ? "Finalize this run?" : `${nextLabel}?`}
          tone={finalizing ? "danger" : "primary"}
          confirmLabel={nextLabel}
          message={finalizing
            ? "Finalizing locks the run — amounts can no longer change and payslips are issued. This cannot be undone without an admin."
            : run.status === "Finalized"
              ? "Marking as paid records the payout date on every payslip in this run."
              : "Move this run to the next stage."}
          onConfirm={doAdvance}
          onClose={() => setConfirm(false)}
          loading={advance.isPending}
        />
      )}
    </div>
  );
}

import { useNavigate } from "react-router-dom";
import { Wallet, Users, ShieldCheck, AlertTriangle } from "lucide-react";
import PageHeader from "../../components/layout/PageHeader";
import { PageBody } from "../../components/ui/Misc";
import KpiCard from "../../components/ui/KpiCard";
import { Card, CardHeader } from "../../components/ui/Card";
import Badge from "../../components/ui/Badge";
import Button from "../../components/ui/Button";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { BarChart } from "../../components/ui/Charts";
import { usePayrollRuns } from "../../hooks/usePayroll";
import { formatINRCompact, MONTHS } from "../../lib/utils";

export default function PayrollDashboard() {
  const { data: runs, isLoading } = usePayrollRuns();
  const navigate = useNavigate();
  if (isLoading) return <LoadingSpinner />;

  const latest = runs?.[0];
  const trend = [...(runs ?? [])].reverse().map((r) => ({
    label: `${MONTHS[r.payroll_month]}`,
    value: Math.round(r.total_net),
  }));

  return (
    <div>
      <PageHeader title="Payroll Dashboard" subtitle="Current cycle status and monthly cost" />
      <PageBody className="space-y-6">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <KpiCard label="Latest net payout" value={formatINRCompact(latest?.total_net)} icon={<Wallet size={16} />} />
          <KpiCard label="On payroll" value={latest?.employee_count ?? 0} icon={<Users size={16} />} />
          <KpiCard label="Statutory & deductions" value={formatINRCompact(latest?.total_deductions)} icon={<ShieldCheck size={16} />} />
          <KpiCard label="Open (non-paid) runs" value={(runs ?? []).filter((r) => r.status !== "Paid").length} deltaTone="warning" icon={<AlertTriangle size={16} />} />
        </div>

        {latest && (
          <Card>
            <CardHeader title="Current run" action={<Button size="sm" onClick={() => navigate(`/pay/runs/${latest.id}`)}>Open run</Button>} />
            <div className="p-5 flex items-center gap-6 flex-wrap">
              <div>
                <p className="text-[12px] text-muted">Period</p>
                <p className="text-[15px] font-semibold text-ink">{MONTHS[latest.payroll_month]} {latest.payroll_year}</p>
              </div>
              <Badge status={latest.status} />
              <div className="tnum">
                <p className="text-[12px] text-muted">Gross</p>
                <p className="text-[15px] font-semibold text-ink">{formatINRCompact(latest.total_gross)}</p>
              </div>
              <div className="tnum">
                <p className="text-[12px] text-muted">Net</p>
                <p className="text-[15px] font-semibold text-ink">{formatINRCompact(latest.total_net)}</p>
              </div>
            </div>
          </Card>
        )}

        <Card>
          <CardHeader title="Net payout trend" />
          <div className="p-5">
            {trend.length ? <BarChart data={trend} valueFmt={(v) => formatINRCompact(v)} /> : <p className="text-[13px] text-muted">No runs yet.</p>}
          </div>
        </Card>
      </PageBody>
    </div>
  );
}

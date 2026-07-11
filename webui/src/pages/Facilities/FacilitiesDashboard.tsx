import { Wrench, AlertTriangle, Boxes, CalendarClock } from "lucide-react";
import PageHeader from "../../components/layout/PageHeader";
import { PageBody } from "../../components/ui/Misc";
import KpiCard from "../../components/ui/KpiCard";
import { Card, CardHeader } from "../../components/ui/Card";
import { HBars } from "../../components/ui/Charts";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { useFacilitiesDashboard } from "../../hooks/useFacilities";
import { formatDate } from "../../lib/utils";

const PRIORITY_COLOR: Record<string, string> = {
  Urgent: "var(--danger-fg)", High: "var(--warning-fg)", Medium: "var(--info-fg)", Low: "var(--faint)",
};
const ASSET_COLOR: Record<string, string> = {
  Available: "var(--success-fg)", Assigned: "var(--info-fg)", Repair: "var(--warning-fg)", Retired: "var(--faint)",
};

export default function FacilitiesDashboard() {
  const { data, isLoading } = useFacilitiesDashboard();
  if (isLoading || !data) return <LoadingSpinner />;

  return (
    <div>
      <PageHeader title="Facilities Dashboard" subtitle="Maintenance, assets and AMC renewals at a glance" />
      <PageBody className="space-y-6">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <KpiCard label="Open tickets" value={data.open_tickets} icon={<Wrench size={16} />} />
          <KpiCard label="Overdue" value={data.overdue_tickets} deltaTone={data.overdue_tickets ? "danger" : "neutral"} delta={data.overdue_tickets ? "needs attention" : "on track"} icon={<AlertTriangle size={16} />} />
          <KpiCard label="Assets tracked" value={data.assets_total} icon={<Boxes size={16} />} />
          <KpiCard label="AMCs expiring ≤30d" value={data.amc_expiring.length} deltaTone={data.amc_expiring.length ? "warning" : "neutral"} icon={<CalendarClock size={16} />} />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card>
            <CardHeader title="Open tickets by priority" />
            <div className="p-5">
              <HBars data={data.tickets_by_priority.map((d) => ({ ...d, color: PRIORITY_COLOR[d.label] }))} />
            </div>
          </Card>
          <Card>
            <CardHeader title="Assets by status" />
            <div className="p-5">
              <HBars data={data.assets_by_status.map((d) => ({ ...d, color: ASSET_COLOR[d.label] }))} />
            </div>
          </Card>
        </div>

        <Card>
          <CardHeader title="AMCs expiring soon" />
          <div className="p-5">
            {data.amc_expiring.length === 0 ? (
              <p className="text-[13px] text-muted">No AMCs expiring in the next 30 days.</p>
            ) : (
              <ul className="divide-y divide-line-2">
                {data.amc_expiring.map((a) => (
                  <li key={a.vendor} className="flex items-center justify-between py-2.5 text-[13px]">
                    <span className="text-ink font-medium">{a.vendor}</span>
                    <span className="text-muted">{a.category}</span>
                    <span className="text-warning-fg tnum">{formatDate(a.amc_end)}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Card>
      </PageBody>
    </div>
  );
}

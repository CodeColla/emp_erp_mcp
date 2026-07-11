import PageHeader from "../../components/layout/PageHeader";
import { PageBody } from "../../components/ui/Misc";
import { Card, CardHeader } from "../../components/ui/Card";
import { HBars } from "../../components/ui/Charts";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { useTickets, useVendors } from "../../hooks/useFacilities";
import { formatINRCompact } from "../../lib/utils";

export default function FacilitiesReportsPage() {
  const { data: tickets, isLoading } = useTickets();
  const { data: vendors } = useVendors();
  if (isLoading) return <LoadingSpinner />;

  const byCategory = Object.entries(
    (tickets ?? []).reduce<Record<string, number>>((acc, t) => {
      acc[t.category] = (acc[t.category] ?? 0) + 1;
      return acc;
    }, {}),
  ).map(([label, value]) => ({ label, value }));

  const spendByVendor = Object.entries(
    (tickets ?? []).reduce<Record<string, number>>((acc, t) => {
      if (t.vendor_name && t.cost) acc[t.vendor_name] = (acc[t.vendor_name] ?? 0) + t.cost;
      return acc;
    }, {}),
  ).map(([label, value]) => ({ label, value }));

  const amcCommitted = (vendors ?? []).reduce((s, v) => s + (v.amc_value ?? 0), 0);

  return (
    <div>
      <PageHeader title="Facilities Reports" subtitle="Maintenance load, vendor spend and AMC commitment" />
      <PageBody className="space-y-6">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card>
            <CardHeader title="Tickets by category" />
            <div className="p-5">{byCategory.length ? <HBars data={byCategory} /> : <p className="text-[13px] text-muted">No tickets.</p>}</div>
          </Card>
          <Card>
            <CardHeader title="Maintenance spend by vendor" />
            <div className="p-5">{spendByVendor.length ? <HBars data={spendByVendor.map((d) => ({ ...d, color: "var(--success-fg)" }))} /> : <p className="text-[13px] text-muted">No costed tickets yet.</p>}</div>
          </Card>
        </div>
        <Card className="p-5">
          <p className="text-[12px] text-muted">Total annual AMC commitment</p>
          <p className="text-[24px] font-semibold text-ink tnum mt-1">{formatINRCompact(amcCommitted)}</p>
        </Card>
      </PageBody>
    </div>
  );
}

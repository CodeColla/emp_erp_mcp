import PageHeader from "../../components/layout/PageHeader";
import { PageBody, Progress } from "../../components/ui/Misc";
import { Card } from "../../components/ui/Card";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { usePremises } from "../../hooks/useFacilities";

export default function PremisesPage() {
  const { data, isLoading } = usePremises();
  if (isLoading) return <LoadingSpinner />;

  return (
    <div>
      <PageHeader title="Premises & Seating" subtitle="Office capacity and utilization" />
      <PageBody>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {(data ?? []).map((o) => (
            <Card key={o.office_id} className="p-5">
              <div className="flex items-center justify-between">
                <p className="font-semibold text-ink">{o.name}</p>
                <span className="text-[12px] text-faint">{o.city}</span>
              </div>
              <div className="flex items-baseline gap-1 mt-3">
                <span className="text-[24px] font-semibold text-ink tnum">{o.utilization}%</span>
                <span className="text-[12px] text-muted">utilized</span>
              </div>
              <Progress value={o.utilization} className="mt-2" />
              <p className="text-[12px] text-muted mt-2 tnum">{o.headcount} / {o.capacity} seats occupied</p>
            </Card>
          ))}
        </div>
      </PageBody>
    </div>
  );
}

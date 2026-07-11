import { useState } from "react";
import PageHeader from "../../components/layout/PageHeader";
import { PageBody } from "../../components/ui/Misc";
import DataTable, { type Column } from "../../components/ui/DataTable";
import Badge from "../../components/ui/Badge";
import Button from "../../components/ui/Button";
import { Modal } from "../../components/ui/Modal";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { useToast } from "../../components/ui/Toast";
import { useRenewVendor, useVendors } from "../../hooks/useFacilities";
import { formatINRCompact, formatDate } from "../../lib/utils";
import type { Vendor } from "../../types";

function daysUntil(d: string | null): number | null {
  if (!d) return null;
  return Math.round((new Date(d).getTime() - Date.now()) / 86400000);
}

export default function VendorsPage() {
  const { data: vendors, isLoading } = useVendors();
  const renew = useRenewVendor();
  const toast = useToast();
  const [renewing, setRenewing] = useState<Vendor | null>(null);
  const [newEnd, setNewEnd] = useState("");

  const expiring = (vendors ?? []).filter((v) => {
    const d = daysUntil(v.amc_end);
    return d != null && d <= 30 && d >= 0;
  });

  const columns: Column<Vendor>[] = [
    { key: "name", header: "Vendor", render: (v) => <><span className="font-medium text-ink">{v.name}</span><br /><span className="text-faint text-[11px]">{v.contact_person}</span></> },
    { key: "cat", header: "Category", render: (v) => <Badge tone="neutral">{v.category}</Badge> },
    { key: "contact", header: "Contact", render: (v) => <span className="text-muted text-[12px]">{v.phone}<br />{v.email}</span> },
    { key: "amc", header: "AMC value", align: "right", mono: true, render: (v) => formatINRCompact(v.amc_value) },
    {
      key: "end", header: "AMC ends", align: "right", mono: true, render: (v) => {
        const d = daysUntil(v.amc_end);
        const soon = d != null && d <= 30;
        return <span className={soon ? "text-warning-fg" : "text-ink"}>{formatDate(v.amc_end)}</span>;
      },
    },
    { key: "act", header: "", align: "right", render: (v) => <Button size="sm" variant="subtle" onClick={() => { setRenewing(v); setNewEnd(""); }}>Renew</Button> },
  ];

  return (
    <div>
      <PageHeader title="Vendors & AMCs" subtitle="Supplier directory and contract renewals" />
      <PageBody className="space-y-4">
        {expiring.length > 0 && (
          <div className="bg-warning-bg text-warning-fg text-[13px] rounded-card px-4 py-3">
            {expiring.length} AMC{expiring.length > 1 ? "s" : ""} expiring within 30 days — {expiring.map((v) => v.name).join(", ")}.
          </div>
        )}
        {isLoading ? <LoadingSpinner /> : <DataTable columns={columns} rows={vendors ?? []} rowKey={(v) => v.id} />}
      </PageBody>

      {renewing && (
        <Modal title={`Renew AMC — ${renewing.name}`} onClose={() => setRenewing(null)}>
          <div className="space-y-3">
            <p className="text-[13px] text-muted">Current end date: <span className="tnum text-ink">{formatDate(renewing.amc_end)}</span></p>
            <div>
              <label className="block text-xs font-medium text-muted mb-1">New AMC end date</label>
              <input type="date" value={newEnd} onChange={(e) => setNewEnd(e.target.value)} className="w-full px-3 py-2 border border-line rounded-lg text-sm bg-surface" />
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setRenewing(null)}>Cancel</Button>
              <Button disabled={!newEnd} loading={renew.isPending} onClick={async () => { await renew.mutateAsync({ id: renewing.id, amc_end: newEnd }); toast("AMC renewed"); setRenewing(null); }}>Renew</Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}

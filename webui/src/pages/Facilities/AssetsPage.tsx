import { useMemo, useState } from "react";
import PageHeader from "../../components/layout/PageHeader";
import { PageBody } from "../../components/ui/Misc";
import DataTable, { type Column } from "../../components/ui/DataTable";
import { FilterBar, SearchInput, Select } from "../../components/ui/FilterBar";
import Badge from "../../components/ui/Badge";
import Button from "../../components/ui/Button";
import { Modal } from "../../components/ui/Modal";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { useToast } from "../../components/ui/Toast";
import { useAssets, useAssetActions } from "../../hooks/useFacilities";
import { useEmployees } from "../../hooks/useEmployees";
import { formatDate } from "../../lib/utils";
import type { Asset } from "../../types";

function AssignModal({ asset, onClose }: { asset: Asset; onClose: () => void }) {
  const [q, setQ] = useState("");
  const { data } = useEmployees({ search: q, limit: 8 });
  const { assign } = useAssetActions();
  const toast = useToast();
  return (
    <Modal title={`Assign ${asset.asset_code}`} onClose={onClose}>
      <div className="space-y-3">
        <SearchInput value={q} onChange={setQ} placeholder="Search employee to assign…" />
        <div className="max-h-64 overflow-auto su-sc divide-y divide-line-2 border border-line rounded-lg">
          {(data?.data ?? []).map((e) => (
            <button
              key={e.id}
              onClick={async () => { await assign.mutateAsync({ id: asset.id, employee_id: e.id }); toast(`Assigned to ${e.first_name}`); onClose(); }}
              className="w-full flex items-center justify-between px-3 py-2 text-left hover:bg-surface-2"
            >
              <span className="text-[13px] text-ink">{e.first_name} {e.last_name}</span>
              <span className="text-[11px] text-faint tnum">{e.emp_code}</span>
            </button>
          ))}
          {(data?.data ?? []).length === 0 && <p className="px-3 py-4 text-[13px] text-muted">Type to search employees.</p>}
        </div>
      </div>
    </Modal>
  );
}

export default function AssetsPage() {
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const { data: assets, isLoading } = useAssets({ status: status || undefined, q: q || undefined });
  const { ret } = useAssetActions();
  const toast = useToast();
  const [assignAsset, setAssignAsset] = useState<Asset | null>(null);

  const rows = useMemo(() => assets ?? [], [assets]);

  const columns: Column<Asset>[] = [
    { key: "code", header: "Asset", render: (a) => <><span className="font-medium text-ink tnum">{a.asset_code}</span> <span className="text-faint text-[11px] ml-1">{a.asset_type}</span></> },
    { key: "make", header: "Make / model", render: (a) => <span className="text-muted">{[a.brand, a.model].filter(Boolean).join(" ") || "—"}</span> },
    { key: "serial", header: "Serial", mono: true, render: (a) => a.serial_number ?? "—" },
    { key: "warranty", header: "Warranty till", mono: true, align: "right", render: (a) => formatDate(a.warranty_till) },
    { key: "status", header: "Status", render: (a) => <Badge status={a.status} /> },
    { key: "who", header: "Assigned to", render: (a) => a.assigned_to ?? <span className="text-faint">—</span> },
    {
      key: "act", header: "", align: "right", render: (a) =>
        a.status === "Assigned"
          ? <Button size="sm" variant="subtle" onClick={() => { ret.mutate(a.id); toast(`${a.asset_code} returned to pool`); }}>Return</Button>
          : a.status === "Available"
            ? <Button size="sm" variant="subtle" onClick={() => setAssignAsset(a)}>Assign</Button>
            : null,
    },
  ];

  return (
    <div>
      <PageHeader title="Assets & Inventory" subtitle="Laptops, access cards and equipment" />
      <PageBody className="space-y-4">
        <FilterBar count={`${rows.length} shown`}>
          <SearchInput value={q} onChange={setQ} placeholder="Asset code or serial…" />
          <Select value={status} onChange={setStatus} placeholder="All statuses"
            options={["Available", "Assigned", "Repair", "Retired"].map((s) => ({ value: s, label: s }))} />
        </FilterBar>
        {isLoading ? <LoadingSpinner /> : <DataTable columns={columns} rows={rows} rowKey={(a) => a.id} />}
      </PageBody>
      {assignAsset && <AssignModal asset={assignAsset} onClose={() => setAssignAsset(null)} />}
    </div>
  );
}

import { useMemo, useState } from "react";
import PageHeader from "../../components/layout/PageHeader";
import { PageBody } from "../../components/ui/Misc";
import DataTable, { type Column } from "../../components/ui/DataTable";
import { FilterBar, SearchInput } from "../../components/ui/FilterBar";
import Badge from "../../components/ui/Badge";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { useStatutoryRegister } from "../../hooks/usePayroll";
import type { StatutoryRow } from "../../types";

const mask = (last4: string | null) => (last4 ? `•••• ${last4}` : "—");

export default function StatutoryRegisterPage() {
  const { data, isLoading } = useStatutoryRegister();
  const [q, setQ] = useState("");

  const rows = useMemo(() => {
    const term = q.trim().toLowerCase();
    return (data ?? []).filter((r) =>
      !term || r.employee_name.toLowerCase().includes(term) || r.emp_code.toLowerCase().includes(term));
  }, [data, q]);

  const columns: Column<StatutoryRow>[] = [
    { key: "emp", header: "Employee", render: (r) => <><span className="font-medium text-ink">{r.employee_name}</span> <span className="text-faint text-[11px] ml-1">{r.emp_code}</span></> },
    { key: "pan", header: "PAN", mono: true, render: (r) => mask(r.pan_last4) },
    { key: "aadhaar", header: "Aadhaar", mono: true, render: (r) => mask(r.aadhaar_last4) },
    { key: "bank", header: "Bank a/c", mono: true, render: (r) => mask(r.bank_account_last4) },
    { key: "ifsc", header: "IFSC", mono: true, render: (r) => r.bank_ifsc ?? "—" },
    { key: "uan", header: "UAN", render: (r) => r.has_uan ? <Badge tone="success">On file</Badge> : <Badge tone="neutral">Missing</Badge> },
  ];

  return (
    <div>
      <PageHeader title="Statutory Register" subtitle="PF/ESI identifiers — masked by default (full values on the employee profile, audit-logged)" />
      <PageBody className="space-y-4">
        <FilterBar count={`${rows.length} employees`}>
          <SearchInput value={q} onChange={setQ} placeholder="Search employee…" />
        </FilterBar>
        {isLoading ? <LoadingSpinner /> : <DataTable columns={columns} rows={rows} rowKey={(r) => r.employee_id} />}
      </PageBody>
    </div>
  );
}

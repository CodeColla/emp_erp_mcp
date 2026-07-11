import { useMemo, useState } from "react";
import PageHeader from "../../components/layout/PageHeader";
import { PageBody } from "../../components/ui/Misc";
import DataTable, { type Column } from "../../components/ui/DataTable";
import { FilterBar, SearchInput } from "../../components/ui/FilterBar";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { useSalaryStructures } from "../../hooks/usePayroll";
import { formatINRCompact, formatDate } from "../../lib/utils";
import type { SalaryRow } from "../../types";

export default function SalaryStructuresPage() {
  const { data, isLoading } = useSalaryStructures();
  const [q, setQ] = useState("");

  const rows = useMemo(() => {
    const term = q.trim().toLowerCase();
    return (data ?? []).filter((r) =>
      !term || r.employee_name.toLowerCase().includes(term) || r.emp_code.toLowerCase().includes(term));
  }, [data, q]);

  const columns: Column<SalaryRow>[] = [
    { key: "emp", header: "Employee", render: (r) => <><span className="font-medium text-ink">{r.employee_name}</span> <span className="text-faint text-[11px] ml-1">{r.emp_code}</span></> },
    { key: "dept", header: "Department", render: (r) => <span className="text-muted">{r.department ?? "—"}</span> },
    { key: "ctc", header: "Annual CTC", align: "right", mono: true, render: (r) => formatINRCompact(r.ctc_annual) },
    { key: "gross", header: "Gross / mo", align: "right", mono: true, render: (r) => formatINRCompact(r.gross_monthly) },
    { key: "net", header: "Net / mo", align: "right", mono: true, render: (r) => formatINRCompact(r.net_monthly) },
    { key: "eff", header: "Effective", align: "right", mono: true, render: (r) => formatDate(r.effective_from) },
  ];

  return (
    <div>
      <PageHeader title="Salary Structures" subtitle="Current CTC breakup per employee (revision-aware)" />
      <PageBody className="space-y-4">
        <FilterBar count={`${rows.length} employees`}>
          <SearchInput value={q} onChange={setQ} placeholder="Search employee…" />
        </FilterBar>
        {isLoading ? <LoadingSpinner /> : <DataTable columns={columns} rows={rows} rowKey={(r) => r.employee_id} />}
      </PageBody>
    </div>
  );
}

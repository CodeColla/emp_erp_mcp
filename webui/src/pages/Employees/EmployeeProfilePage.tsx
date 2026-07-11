import { Link, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import ProfileOverview from "../../components/employees/ProfileOverview";
import StatutoryPanel from "../../components/employees/StatutoryPanel";
import ChecklistView from "../../components/onboarding/ChecklistView";
import DocumentUpload from "../../components/documents/DocumentUpload";
import DocumentList from "../../components/documents/DocumentList";
import { useEmployee } from "../../hooks/useEmployees";
import { useEmployeeDocuments } from "../../hooks/useDocuments";
import { useAuth, PAYROLL_ROLES } from "../../lib/auth";
import { cn } from "../../lib/utils";

const TABS = [
  { id: "overview", label: "Overview" },
  { id: "documents", label: "Documents" },
  { id: "onboarding", label: "Onboarding" },
  { id: "statutory", label: "Statutory IDs" },
] as const;

export default function EmployeeProfilePage() {
  const { id } = useParams<{ id: string }>();
  const empId = Number(id);
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") ?? "overview";
  const { user } = useAuth();
  const { data: emp, isLoading } = useEmployee(empId);
  const { data: docs } = useEmployeeDocuments(tab === "documents" ? empId : null);

  const canSeeStatutory = !!user && (PAYROLL_ROLES as readonly string[]).includes(user.role);
  const tabs = TABS.filter((t) => t.id !== "statutory" || canSeeStatutory);

  if (isLoading) return <LoadingSpinner />;
  if (!emp) return <div className="p-6 text-slate-500">Employee not found.</div>;

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <Link to="/hr/employees" className="flex items-center gap-2 text-sm text-slate-500 hover:text-slate-700">
        <ArrowLeft size={16} /> Back to Employees
      </Link>

      {/* Tab bar */}
      <div className="flex gap-1 border-b border-slate-200">
        {tabs.map((t) => (
          <button
            key={t.id}
            onClick={() => setParams(t.id === "overview" ? {} : { tab: t.id })}
            className={cn(
              "px-4 py-2.5 text-sm font-medium border-b-2 -mb-px transition-colors",
              tab === t.id
                ? "border-blue-600 text-blue-600"
                : "border-transparent text-slate-500 hover:text-slate-700"
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "overview" && <ProfileOverview emp={emp} />}

      {tab === "documents" && (
        <div className="space-y-6">
          <DocumentUpload empId={empId} />
          <DocumentList docs={docs ?? []} />
        </div>
      )}

      {tab === "onboarding" && <ChecklistView empId={empId} />}

      {tab === "statutory" && canSeeStatutory && <StatutoryPanel empId={empId} />}
    </div>
  );
}

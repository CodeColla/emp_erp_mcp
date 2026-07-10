import PageHeader from "../../components/layout/PageHeader";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import EmptyState from "../../components/common/EmptyState";
import DocumentUpload from "../../components/documents/DocumentUpload";
import DocumentList from "../../components/documents/DocumentList";
import { useEmployeeDocuments } from "../../hooks/useDocuments";
import { useAuth } from "../../lib/auth";

export default function MyDocumentsPage() {
  const { user } = useAuth();
  const empId = user?.employee_id ?? null;
  const { data: docs, isLoading } = useEmployeeDocuments(empId);

  if (!empId) {
    return (
      <div>
        <PageHeader title="My Documents" />
        <EmptyState message="Your login isn't linked to an employee record — ask HR to link it." />
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="My Documents"
        subtitle="Upload your identity and joining documents — HR verifies each one"
      />
      <div className="p-6 max-w-5xl mx-auto space-y-6">
        <DocumentUpload empId={empId} />
        {isLoading ? <LoadingSpinner /> : <DocumentList docs={docs ?? []} />}
      </div>
    </div>
  );
}

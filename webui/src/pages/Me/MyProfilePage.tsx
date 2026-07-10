import PageHeader from "../../components/layout/PageHeader";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import EmptyState from "../../components/common/EmptyState";
import ProfileOverview from "../../components/employees/ProfileOverview";
import { useEmployee } from "../../hooks/useEmployees";
import { useAuth } from "../../lib/auth";

export default function MyProfilePage() {
  const { user } = useAuth();
  const { data: emp, isLoading } = useEmployee(user?.employee_id ?? 0);

  if (!user?.employee_id) {
    return (
      <div>
        <PageHeader title="My Profile" />
        <EmptyState message="Your login isn't linked to an employee record — ask HR to link it." />
      </div>
    );
  }

  return (
    <div>
      <PageHeader title="My Profile" subtitle="Your details as recorded by HR" />
      <div className="p-6 max-w-5xl mx-auto">
        {isLoading ? <LoadingSpinner /> : emp ? <ProfileOverview emp={emp} /> : <EmptyState />}
      </div>
    </div>
  );
}

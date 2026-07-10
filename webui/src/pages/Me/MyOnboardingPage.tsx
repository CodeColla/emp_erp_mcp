import PageHeader from "../../components/layout/PageHeader";
import EmptyState from "../../components/common/EmptyState";
import ChecklistView from "../../components/onboarding/ChecklistView";
import { useAuth } from "../../lib/auth";

export default function MyOnboardingPage() {
  const { user } = useAuth();

  if (!user?.employee_id) {
    return (
      <div>
        <PageHeader title="My Onboarding" />
        <EmptyState message="Your login isn't linked to an employee record — ask HR to link it." />
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="My Onboarding"
        subtitle="Your joining tasks — document tasks complete automatically when you upload"
      />
      <div className="p-6 max-w-4xl mx-auto">
        <ChecklistView empId={user.employee_id} />
      </div>
    </div>
  );
}

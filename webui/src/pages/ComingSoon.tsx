import { Hammer } from "lucide-react";
import PageHeader from "../components/layout/PageHeader";

/** Placeholder for workspace screens whose UI (and, for Facilities, backend)
 * is still being built. Keeps the nav fully navigable with no dead links. */
export default function ComingSoon({ title, note }: { title: string; note?: string }) {
  return (
    <div>
      <PageHeader title={title} />
      <div className="p-6">
        <div className="max-w-xl mx-auto mt-10 bg-surface border border-line rounded-card p-8 text-center">
          <div className="w-12 h-12 rounded-card bg-primary-tint text-primary grid place-content-center mx-auto mb-4">
            <Hammer size={22} />
          </div>
          <h2 className="text-[15px] font-semibold text-ink">{title} is being built</h2>
          <p className="text-[13px] text-muted mt-2">
            {note ?? "This screen is part of the approved redesign and lands in an upcoming build step."}
          </p>
        </div>
      </div>
    </div>
  );
}

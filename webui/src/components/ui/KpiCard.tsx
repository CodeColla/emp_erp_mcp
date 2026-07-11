import type { ReactNode } from "react";
import { cn } from "../../lib/utils";

export default function KpiCard({ label, value, delta, deltaTone = "neutral", icon }: {
  label: string;
  value: ReactNode;
  delta?: string;
  deltaTone?: "success" | "warning" | "danger" | "neutral";
  icon?: ReactNode;
}) {
  const deltaColor = {
    success: "text-success-fg", warning: "text-warning-fg",
    danger: "text-danger-fg", neutral: "text-faint",
  }[deltaTone];
  return (
    <div className="bg-surface border border-line rounded-card p-4">
      <div className="flex items-center justify-between">
        <p className="text-[12px] text-muted">{label}</p>
        {icon && <span className="text-faint">{icon}</span>}
      </div>
      <p className="text-[24px] font-semibold text-ink tnum mt-1 leading-none">{value}</p>
      {delta && <p className={cn("text-[12px] mt-1.5", deltaColor)}>{delta}</p>}
    </div>
  );
}

import React from "react";

interface Props {
  title: string;
  value: number | string;
  icon: React.ReactNode;
  color?: string;
  sub?: string;
}

export default function KPICard({ title, value, icon, color = "bg-primary", sub }: Props) {
  return (
    <div className="bg-surface rounded-card border border-line p-5 flex items-center gap-4">
      <div className={`${color} text-white rounded-xl p-3 flex-shrink-0`}>{icon}</div>
      <div>
        <p className="text-[13px] text-muted font-medium">{title}</p>
        <p className="text-2xl font-semibold text-ink tnum">{typeof value === "number" ? value.toLocaleString("en-IN") : value}</p>
        {sub && <p className="text-xs text-faint mt-0.5">{sub}</p>}
      </div>
    </div>
  );
}

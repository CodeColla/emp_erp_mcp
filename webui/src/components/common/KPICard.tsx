import React from "react";

interface Props {
  title: string;
  value: number | string;
  icon: React.ReactNode;
  color?: string;
  sub?: string;
}

export default function KPICard({ title, value, icon, color = "bg-blue-500", sub }: Props) {
  return (
    <div className="bg-white rounded-xl shadow-sm border border-slate-100 p-5 flex items-center gap-4">
      <div className={`${color} text-white rounded-xl p-3 flex-shrink-0`}>{icon}</div>
      <div>
        <p className="text-sm text-slate-500 font-medium">{title}</p>
        <p className="text-2xl font-bold text-slate-800">{typeof value === "number" ? value.toLocaleString("en-IN") : value}</p>
        {sub && <p className="text-xs text-slate-400 mt-0.5">{sub}</p>}
      </div>
    </div>
  );
}

import { cn } from "../../lib/utils";

export type Tone = "success" | "warning" | "danger" | "info" | "accent" | "neutral";

const TONES: Record<Tone, string> = {
  success: "bg-success-bg text-success-fg",
  warning: "bg-warning-bg text-warning-fg",
  danger: "bg-danger-bg text-danger-fg",
  info: "bg-info-bg text-info-fg",
  accent: "bg-accent-bg text-accent-fg",
  neutral: "bg-surface-2 text-muted",
};

// Map domain statuses → semantic tone (design's badge palette).
const STATUS_TONE: Record<string, Tone> = {
  Active: "success", Verified: "success", Paid: "success", Present: "success", Resolved: "success", Closed: "success", Available: "success", Finalized: "success",
  "On-Leave": "warning", Pending: "warning", Review: "warning", Probation: "info", Draft: "neutral", New: "info", Assigned: "info", Onboarding: "info", WFH: "info",
  Rejected: "danger", Terminated: "danger", Absent: "danger", Overdue: "danger", "SLA-breach": "danger", Urgent: "danger", High: "danger",
  "In Progress": "info", Medium: "info", Low: "neutral", "Half-Day": "warning", Assigned_asset: "info",
};

export function toneFor(status: string): Tone {
  return STATUS_TONE[status] ?? "neutral";
}

export default function Badge({ children, tone, status }: { children?: string; tone?: Tone; status?: string }) {
  const label = children ?? status ?? "";
  const t = tone ?? (status ? toneFor(status) : "neutral");
  return (
    <span className={cn("inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold", TONES[t])}>
      {label}
    </span>
  );
}

import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDate(d?: string | null) {
  if (!d) return "—";
  return new Date(d).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

export function formatINR(amount?: number | null) {
  if (amount == null) return "—";
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(amount);
}

export function initials(first?: string, last?: string) {
  return `${first?.[0] ?? ""}${last?.[0] ?? ""}`.toUpperCase();
}

export function statusColor(status: string): string {
  const map: Record<string, string> = {
    Active: "bg-green-100 text-green-800",
    "On-Leave": "bg-yellow-100 text-yellow-800",
    Resigned: "bg-red-100 text-red-800",
    Terminated: "bg-red-200 text-red-900",
    Probation: "bg-blue-100 text-blue-800",
    Pending: "bg-yellow-100 text-yellow-800",
    Approved: "bg-green-100 text-green-800",
    Rejected: "bg-red-100 text-red-800",
    Paid: "bg-green-100 text-green-800",
    Present: "bg-green-100 text-green-800",
    Absent: "bg-red-100 text-red-800",
    WFH: "bg-blue-100 text-blue-800",
    "Half-Day": "bg-orange-100 text-orange-800",
  };
  return map[status] ?? "bg-gray-100 text-gray-700";
}

/** Compact INR: ₹1.6 Cr / ₹71.4 L / ₹45,000 — for KPIs and dense tables. */
export function formatINRCompact(amount?: number | null): string {
  if (amount == null) return "—";
  const abs = Math.abs(amount);
  if (abs >= 1_00_00_000) return `₹${(amount / 1_00_00_000).toFixed(2)} Cr`;
  if (abs >= 1_00_000) return `₹${(amount / 1_00_000).toFixed(1)} L`;
  return `₹${Math.round(amount).toLocaleString("en-IN")}`;
}

export const MONTHS = [
  "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];

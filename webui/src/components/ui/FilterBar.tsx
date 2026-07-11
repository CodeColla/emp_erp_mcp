import type { ReactNode } from "react";
import { Search } from "lucide-react";

export function FilterBar({ children, count }: { children: ReactNode; count?: ReactNode }) {
  return (
    <div className="flex items-center gap-2 flex-wrap bg-surface border border-line rounded-card px-3 py-2.5">
      {children}
      {count != null && <span className="ml-auto text-[12px] text-faint tnum">{count}</span>}
    </div>
  );
}

export function SearchInput({ value, onChange, placeholder = "Search…" }: {
  value: string; onChange: (v: string) => void; placeholder?: string;
}) {
  return (
    <div className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg border border-line bg-surface-2 min-w-[200px]">
      <Search size={14} className="text-faint" />
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="bg-transparent text-[13px] text-ink placeholder:text-faint outline-none w-full"
      />
    </div>
  );
}

export function Select({ value, onChange, options, placeholder }: {
  value: string; onChange: (v: string) => void;
  options: { value: string; label: string }[]; placeholder?: string;
}) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="px-2.5 py-1.5 rounded-lg border border-line bg-surface text-[13px] text-ink"
    >
      {placeholder && <option value="">{placeholder}</option>}
      {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
    </select>
  );
}

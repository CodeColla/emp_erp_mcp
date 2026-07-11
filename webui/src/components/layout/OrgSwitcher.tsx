import { useEffect, useRef, useState } from "react";
import { Building2, Check, ChevronDown } from "lucide-react";
import { useAuth } from "../../lib/auth";

/** Tenant switcher — a user in multiple organizations (e.g. a group company)
 * flips the active org here; the whole app reloads into that org's data. */
export default function OrgSwitcher() {
  const { user, switchOrg } = useAuth();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    return () => document.removeEventListener("mousedown", onDown);
  }, []);

  if (!user) return null;
  const orgs = user.organizations ?? [];

  // Single-org users get a static label (no switching needed).
  if (orgs.length <= 1) {
    return (
      <div className="flex items-center gap-1.5 text-[13px] text-muted">
        <Building2 size={14} className="text-faint" />
        <span className="font-medium text-ink truncate max-w-[180px]">{user.org_name ?? "—"}</span>
      </div>
    );
  }

  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg hover:bg-surface-2 transition-colors"
      >
        <Building2 size={14} className="text-faint" />
        <span className="text-[13px] font-medium text-ink truncate max-w-[180px]">{user.org_name}</span>
        <ChevronDown size={13} className="text-faint" />
      </button>
      {open && (
        <div className="absolute left-0 mt-2 w-72 bg-surface border border-line rounded-card shadow-pop z-50 p-1.5">
          <p className="px-2.5 py-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-faint">
            Organizations
          </p>
          {orgs.map((o) => (
            <button
              key={o.id}
              onClick={() => { setOpen(false); if (o.id !== user.org_id) switchOrg(o.id); }}
              className="w-full flex items-center gap-2.5 px-2.5 py-2 rounded-lg hover:bg-surface-2 text-left"
            >
              <Building2 size={15} className="text-faint flex-shrink-0" />
              <span className="flex-1 min-w-0">
                <span className="block text-[13px] font-medium text-ink truncate">{o.name}</span>
                <span className="block text-[11px] text-faint">{o.roles.join(" · ")}</span>
              </span>
              {o.id === user.org_id && <Check size={15} className="text-primary" />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

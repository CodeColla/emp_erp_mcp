import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Check, ChevronsUpDown } from "lucide-react";
import { useAuth } from "../../lib/auth";
import { availableWorkspaces, getWorkspace, type WorkspaceId } from "../../lib/workspaces";

export default function WorkspaceSwitcher({ activeId }: { activeId: WorkspaceId }) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  const options = availableWorkspaces(user);
  const active = getWorkspace(activeId);

  useEffect(() => {
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    return () => document.removeEventListener("mousedown", onDown);
  }, []);

  // No switcher when the user has only one workspace.
  if (options.length <= 1) {
    return (
      <div className="flex items-center gap-2 px-2 py-1">
        <span className="w-2 h-2 rounded-full" style={{ background: active.accent }} />
        <span className="text-[13px] font-semibold text-ink">{active.label}</span>
      </div>
    );
  }

  return (
    <div className="relative" ref={ref}>
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg border border-line hover:bg-surface-2 transition-colors"
      >
        <span className="w-2 h-2 rounded-full" style={{ background: active.accent }} />
        <span className="text-[13px] font-semibold text-ink">{active.label}</span>
        <ChevronsUpDown size={14} className="text-faint" />
      </button>

      {open && (
        <div className="absolute left-0 mt-2 w-72 bg-surface border border-line rounded-card shadow-pop z-50 p-1.5">
          <p className="px-2.5 py-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-faint">
            Switch workspace
          </p>
          {options.map((w) => (
            <button
              key={w.id}
              onClick={() => { setOpen(false); navigate(w.home); }}
              className="w-full flex items-center gap-3 px-2.5 py-2 rounded-lg hover:bg-surface-2 text-left transition-colors"
            >
              <span className="w-2.5 h-2.5 rounded-full mt-1 flex-shrink-0" style={{ background: w.accent }} />
              <span className="flex-1 min-w-0">
                <span className="block text-[13px] font-medium text-ink">{w.label}</span>
                <span className="block text-[12px] text-faint truncate">{w.description}</span>
              </span>
              {w.id === activeId && <Check size={15} className="text-primary" />}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

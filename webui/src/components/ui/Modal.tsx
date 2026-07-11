import { useEffect, type ReactNode } from "react";
import { AlertTriangle, X } from "lucide-react";
import Button from "./Button";

export function Modal({ title, onClose, children, width = "max-w-md" }: {
  title: string; onClose: () => void; children: ReactNode; width?: string;
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4" onClick={onClose}>
      <div
        className={`bg-surface border border-line rounded-modal shadow-modal w-full ${width}`}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-line">
          <h3 className="text-[14px] font-semibold text-ink">{title}</h3>
          <button onClick={onClose} className="p-1.5 rounded-lg text-faint hover:bg-surface-2 hover:text-ink">
            <X size={16} />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}

export function ConfirmDialog({
  title, message, confirmLabel = "Confirm", tone = "primary", onConfirm, onClose, loading,
}: {
  title: string; message: ReactNode; confirmLabel?: string;
  tone?: "primary" | "danger"; onConfirm: () => void; onClose: () => void; loading?: boolean;
}) {
  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4" onClick={onClose}>
      <div className="bg-surface border border-line rounded-modal shadow-modal w-full max-w-md p-5" onClick={(e) => e.stopPropagation()}>
        <div className="flex gap-3">
          <div className={`w-9 h-9 rounded-lg grid place-content-center flex-shrink-0 ${tone === "danger" ? "bg-danger-bg text-danger-fg" : "bg-primary-tint text-primary"}`}>
            <AlertTriangle size={18} />
          </div>
          <div className="flex-1">
            <h3 className="text-[14px] font-semibold text-ink">{title}</h3>
            <div className="text-[13px] text-muted mt-1">{message}</div>
          </div>
        </div>
        <div className="flex justify-end gap-2 mt-5">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button variant={tone === "danger" ? "danger" : "primary"} loading={loading} onClick={onConfirm}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}

import { useEffect, type ReactNode } from "react";
import { X } from "lucide-react";

export default function Drawer({ title, onClose, children, width = 400 }: {
  title: ReactNode; onClose: () => void; children: ReactNode; width?: number;
}) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="fixed inset-0 bg-black/40 z-50 flex justify-end" onClick={onClose}>
      <div
        className="bg-surface border-l border-line h-full flex flex-col animate-[slidein_.18s_ease]"
        style={{ width }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-line">
          <div className="text-[14px] font-semibold text-ink">{title}</div>
          <button onClick={onClose} className="p-1.5 rounded-lg text-faint hover:bg-surface-2 hover:text-ink">
            <X size={16} />
          </button>
        </div>
        <div className="flex-1 overflow-auto su-sc p-5">{children}</div>
      </div>
    </div>
  );
}

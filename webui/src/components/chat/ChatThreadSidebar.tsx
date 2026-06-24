import { useState } from "react";
import { Plus, Trash2, Pencil, MessageSquare, Check, X } from "lucide-react";
import { useChatThreads, useDeleteThread, useRenameThread } from "../../hooks/useChat";
import type { ChatThreadSummary } from "../../types";

function relativeTime(iso: string): string {
  const d = new Date(iso + (iso.endsWith("Z") ? "" : "Z"));
  const diff = (Date.now() - d.getTime()) / 1000;
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  if (diff < 604800) return `${Math.floor(diff / 86400)}d ago`;
  return d.toLocaleDateString();
}

interface Props {
  activeId: number | null;
  onSelect: (id: number | null) => void;
  onNewChat: () => void;
}

export default function ChatThreadSidebar({ activeId, onSelect, onNewChat }: Props) {
  const { data: threads = [], isLoading } = useChatThreads();
  const del = useDeleteThread();
  const rename = useRenameThread();

  const [editingId, setEditingId] = useState<number | null>(null);
  const [editValue, setEditValue] = useState("");

  const startEdit = (t: ChatThreadSummary) => {
    setEditingId(t.id);
    setEditValue(t.title);
  };

  const commitEdit = () => {
    if (editingId && editValue.trim()) {
      rename.mutate({ id: editingId, title: editValue.trim() });
    }
    setEditingId(null);
  };

  const handleDelete = (id: number) => {
    del.mutate(id, {
      onSuccess: () => {
        if (activeId === id) onSelect(null);
      },
    });
  };

  return (
    <div className="w-64 bg-slate-900 text-slate-100 flex flex-col h-full flex-shrink-0">
      <div className="p-3 flex-shrink-0">
        <button
          onClick={onNewChat}
          className="w-full flex items-center gap-2 bg-white/10 hover:bg-white/20 transition-colors rounded-lg px-3 py-2.5 text-sm font-medium"
        >
          <Plus size={16} /> New Chat
        </button>
      </div>

      <div className="px-3 pb-2 text-[11px] uppercase tracking-wider text-slate-500 font-semibold flex-shrink-0">
        Conversations
      </div>

      <div className="flex-1 overflow-y-auto px-2 pb-3 space-y-0.5">
        {isLoading && (
          <div className="text-slate-500 text-xs px-3 py-2">Loading…</div>
        )}
        {!isLoading && threads.length === 0 && (
          <div className="text-slate-500 text-xs px-3 py-2 leading-relaxed">
            No conversations yet. Start one with “New Chat”.
          </div>
        )}

        {threads.map((t) => {
          const active = t.id === activeId;
          const editing = t.id === editingId;
          return (
            <div
              key={t.id}
              onClick={() => !editing && onSelect(t.id)}
              className={`group flex items-center gap-2 rounded-lg px-2.5 py-2 cursor-pointer transition-colors ${
                active ? "bg-white/15" : "hover:bg-white/5"
              }`}
            >
              <MessageSquare size={14} className="text-slate-400 flex-shrink-0" />

              {editing ? (
                <div className="flex items-center gap-1 flex-1 min-w-0">
                  <input
                    autoFocus
                    value={editValue}
                    onChange={(e) => setEditValue(e.target.value)}
                    onClick={(e) => e.stopPropagation()}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") commitEdit();
                      if (e.key === "Escape") setEditingId(null);
                    }}
                    className="flex-1 min-w-0 bg-slate-800 text-xs rounded px-1.5 py-1 outline-none ring-1 ring-blue-400"
                  />
                  <button onClick={(e) => { e.stopPropagation(); commitEdit(); }} className="text-green-400 hover:text-green-300">
                    <Check size={14} />
                  </button>
                  <button onClick={(e) => { e.stopPropagation(); setEditingId(null); }} className="text-slate-400 hover:text-slate-200">
                    <X size={14} />
                  </button>
                </div>
              ) : (
                <>
                  <div className="flex-1 min-w-0">
                    <div className="text-sm truncate">{t.title}</div>
                    <div className="text-[10px] text-slate-500">{relativeTime(t.updated_at)}</div>
                  </div>
                  <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity flex-shrink-0">
                    <button
                      onClick={(e) => { e.stopPropagation(); startEdit(t); }}
                      className="text-slate-400 hover:text-white p-0.5"
                      title="Rename"
                    >
                      <Pencil size={13} />
                    </button>
                    <button
                      onClick={(e) => { e.stopPropagation(); handleDelete(t.id); }}
                      className="text-slate-400 hover:text-red-400 p-0.5"
                      title="Delete"
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                </>
              )}
            </div>
          );
        })}
      </div>

      <div className="p-3 border-t border-white/10 text-[10px] text-slate-500 flex-shrink-0">
        Powered by Gemini 2.5 Flash
      </div>
    </div>
  );
}

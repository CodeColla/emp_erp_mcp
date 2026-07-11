import { useEffect, useState } from "react";
import { Download, Loader2, X } from "lucide-react";
import api from "../../lib/api";
import { downloadDocument, DOC_TYPE_LABELS } from "../../hooks/useDocuments";
import type { EmployeeDocument } from "../../types";

/** Full-screen modal that renders the document inline (PDF via iframe,
 * images via img) using a short-lived presigned URL. */
export default function DocumentPreview({
  doc, onClose,
}: {
  doc: EmployeeDocument;
  onClose: () => void;
}) {
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    api
      .get(`/documents/${doc.id}/download`, { params: { disposition: "inline" } })
      .then((r) => { if (!cancelled) setUrl(r.data.url); })
      .catch(() => { if (!cancelled) setError("Could not load the file."); });
    return () => { cancelled = true; };
  }, [doc.id]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const isImage = doc.mime_type?.startsWith("image/");

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4" onClick={onClose}>
      <div
        className="bg-white rounded-xl shadow-2xl w-full max-w-4xl h-[85vh] flex flex-col overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-4 py-3 border-b border-slate-100">
          <div className="min-w-0">
            <p className="font-semibold text-slate-800 truncate">
              {DOC_TYPE_LABELS[doc.doc_type] ?? doc.doc_type}
              <span className="text-slate-400 font-normal ml-2 text-sm">{doc.original_filename}</span>
            </p>
          </div>
          <div className="flex items-center gap-1">
            <button
              onClick={() => downloadDocument(doc.id)}
              title="Download"
              className="p-2 rounded-lg text-slate-400 hover:bg-blue-50 hover:text-blue-600"
            >
              <Download size={17} />
            </button>
            <button
              onClick={onClose}
              title="Close (Esc)"
              className="p-2 rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            >
              <X size={18} />
            </button>
          </div>
        </div>
        <div className="flex-1 bg-slate-100 flex items-center justify-center overflow-auto">
          {error ? (
            <p className="text-sm text-red-600">{error}</p>
          ) : !url ? (
            <Loader2 size={28} className="animate-spin text-slate-400" />
          ) : isImage ? (
            <img src={url} alt={doc.original_filename ?? "document"} className="max-w-full max-h-full object-contain" />
          ) : (
            <iframe src={url} title="Document preview" className="w-full h-full border-0" />
          )}
        </div>
      </div>
    </div>
  );
}

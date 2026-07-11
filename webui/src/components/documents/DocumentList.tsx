import { useState } from "react";
import { Download, Eye, Trash2 } from "lucide-react";
import StatusBadge from "../common/StatusBadge";
import EmptyState from "../common/EmptyState";
import DocumentPreview from "./DocumentPreview";
import { DOC_TYPE_LABELS, downloadDocument, useDeleteDocument } from "../../hooks/useDocuments";
import { formatDate } from "../../lib/utils";
import { useAuth } from "../../lib/auth";
import type { EmployeeDocument } from "../../types";

function sizeLabel(bytes: number | null) {
  if (bytes == null) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export default function DocumentList({ docs }: { docs: EmployeeDocument[] }) {
  const { user } = useAuth();
  const del = useDeleteDocument();
  const [previewDoc, setPreviewDoc] = useState<EmployeeDocument | null>(null);
  const isHR = user?.role === "hr" || user?.role === "admin";

  if (!docs.length) {
    return <EmptyState message="No documents yet — uploads will appear here." />;
  }

  return (
    <div className="bg-white rounded-xl shadow-sm border border-slate-100 overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-slate-50 text-left text-xs text-slate-500 uppercase tracking-wider">
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">File</th>
              <th className="px-4 py-3">Size</th>
              <th className="px-4 py-3">Uploaded</th>
              <th className="px-4 py-3">Expiry</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {docs.map((d) => {
              const canDelete = isHR || (user?.employee_id === d.employee_id && d.status === "Pending");
              return (
                <tr key={d.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-medium text-slate-700">
                    {DOC_TYPE_LABELS[d.doc_type] ?? d.doc_type}
                  </td>
                  <td className="px-4 py-3 text-slate-600 max-w-[200px] truncate">{d.original_filename ?? "—"}</td>
                  <td className="px-4 py-3 text-slate-500">{sizeLabel(d.size_bytes)}</td>
                  <td className="px-4 py-3 text-slate-500">{formatDate(d.uploaded_at)}</td>
                  <td className="px-4 py-3 text-slate-500">{formatDate(d.expiry_date)}</td>
                  <td className="px-4 py-3">
                    <StatusBadge status={d.status} />
                    {d.status === "Rejected" && d.rejection_reason && (
                      <p className="text-xs text-red-500 mt-1">{d.rejection_reason}</p>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-1">
                      {d.has_file && (
                        <button
                          onClick={() => setPreviewDoc(d)}
                          title="Preview"
                          className="p-2 rounded-lg text-slate-400 hover:bg-blue-50 hover:text-blue-600 transition-colors"
                        >
                          <Eye size={15} />
                        </button>
                      )}
                      {d.has_file && (
                        <button
                          onClick={() => downloadDocument(d.id)}
                          title="Download"
                          className="p-2 rounded-lg text-slate-400 hover:bg-blue-50 hover:text-blue-600 transition-colors"
                        >
                          <Download size={15} />
                        </button>
                      )}
                      {canDelete && (
                        <button
                          onClick={() => del.mutate(d.id)}
                          title="Delete"
                          className="p-2 rounded-lg text-slate-400 hover:bg-red-50 hover:text-red-600 transition-colors"
                        >
                          <Trash2 size={15} />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {previewDoc && <DocumentPreview doc={previewDoc} onClose={() => setPreviewDoc(null)} />}
    </div>
  );
}

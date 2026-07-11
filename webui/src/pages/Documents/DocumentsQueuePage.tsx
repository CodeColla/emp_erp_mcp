import { useState } from "react";
import { Link } from "react-router-dom";
import { Check, Eye, X } from "lucide-react";
import PageHeader from "../../components/layout/PageHeader";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import EmptyState from "../../components/common/EmptyState";
import DocumentPreview from "../../components/documents/DocumentPreview";
import {
  DOC_TYPE_LABELS, useDocumentQueue,
  useRejectDocument, useVerifyDocument,
} from "../../hooks/useDocuments";
import { formatDate } from "../../lib/utils";
import type { EmployeeDocument } from "../../types";

export default function DocumentsQueuePage() {
  const { data: queue, isLoading } = useDocumentQueue();
  const verify = useVerifyDocument();
  const reject = useRejectDocument();
  const [rejectingId, setRejectingId] = useState<number | null>(null);
  const [reason, setReason] = useState("");
  const [previewDoc, setPreviewDoc] = useState<EmployeeDocument | null>(null);

  const submitReject = async () => {
    if (rejectingId == null || !reason.trim()) return;
    await reject.mutateAsync({ docId: rejectingId, reason: reason.trim() });
    setRejectingId(null);
    setReason("");
  };

  return (
    <div>
      <PageHeader
        title="Document Verification"
        subtitle="Documents uploaded by employees, awaiting HR review"
      />
      <div className="p-6 max-w-6xl mx-auto">
        {isLoading ? (
          <LoadingSpinner />
        ) : !queue?.length ? (
          <EmptyState message="Queue is clear — no documents waiting for verification." />
        ) : (
          <div className="bg-white rounded-xl shadow-sm border border-slate-100 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="bg-slate-50 text-left text-xs text-slate-500 uppercase tracking-wider">
                    <th className="px-4 py-3">Employee</th>
                    <th className="px-4 py-3">Type</th>
                    <th className="px-4 py-3">File</th>
                    <th className="px-4 py-3">Uploaded</th>
                    <th className="px-4 py-3 text-right">Review</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {queue.map((d) => (
                    <tr key={d.id} className="hover:bg-slate-50">
                      <td className="px-4 py-3">
                        <Link to={`/hr/employees/${d.employee_id}`} className="font-medium text-blue-600 hover:underline">
                          {d.employee_name}
                        </Link>
                        <span className="text-xs text-slate-400 ml-2">{d.emp_code}</span>
                      </td>
                      <td className="px-4 py-3 text-slate-700">{DOC_TYPE_LABELS[d.doc_type] ?? d.doc_type}</td>
                      <td className="px-4 py-3 text-slate-600 max-w-[220px] truncate">{d.original_filename}</td>
                      <td className="px-4 py-3 text-slate-500">{formatDate(d.uploaded_at)}</td>
                      <td className="px-4 py-3">
                        <div className="flex justify-end gap-1">
                          <button
                            onClick={() => setPreviewDoc(d)}
                            title="Preview document"
                            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-blue-50 text-blue-700 hover:bg-blue-100 rounded-lg transition-colors"
                          >
                            <Eye size={14} /> Preview
                          </button>
                          <button
                            onClick={() => verify.mutate(d.id)}
                            title="Verify"
                            className="p-2 rounded-lg text-green-500 hover:bg-green-50 hover:text-green-700 transition-colors"
                          >
                            <Check size={16} />
                          </button>
                          <button
                            onClick={() => { setRejectingId(d.id); setReason(""); }}
                            title="Reject"
                            className="p-2 rounded-lg text-red-400 hover:bg-red-50 hover:text-red-600 transition-colors"
                          >
                            <X size={16} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>

      {previewDoc && <DocumentPreview doc={previewDoc} onClose={() => setPreviewDoc(null)} />}

      {/* Reject reason dialog */}
      {rejectingId != null && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl shadow-2xl p-6 w-full max-w-md space-y-4">
            <h3 className="font-semibold text-slate-800">Reject document</h3>
            <p className="text-sm text-slate-500">
              The employee will see this reason and can re-upload a corrected document.
            </p>
            <textarea
              autoFocus
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="e.g. Scan is blurry / wrong document"
              rows={3}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
            />
            <div className="flex justify-end gap-2">
              <button
                onClick={() => setRejectingId(null)}
                className="px-4 py-2 text-sm text-slate-600 hover:bg-slate-100 rounded-lg"
              >
                Cancel
              </button>
              <button
                onClick={submitReject}
                disabled={!reason.trim() || reject.isPending}
                className="px-4 py-2 text-sm bg-red-600 hover:bg-red-700 disabled:opacity-50 text-white rounded-lg"
              >
                Reject
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

import { useRef, useState, type FormEvent } from "react";
import { Loader2, Upload } from "lucide-react";
import { AxiosError } from "axios";
import { DOC_TYPES, DOC_TYPE_LABELS, useUploadDocument } from "../../hooks/useDocuments";

export default function DocumentUpload({ empId }: { empId: number }) {
  const upload = useUploadDocument(empId);
  const fileRef = useRef<HTMLInputElement>(null);
  const [docType, setDocType] = useState<string>("aadhaar");
  const [expiry, setExpiry] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    const file = fileRef.current?.files?.[0];
    if (!file) {
      setError("Choose a file first.");
      return;
    }
    try {
      await upload.mutateAsync({ file, doc_type: docType, expiry_date: expiry || undefined });
      setSuccess(`${file.name} uploaded — awaiting HR verification.`);
      if (fileRef.current) fileRef.current.value = "";
      setExpiry("");
    } catch (err) {
      const detail = (err as AxiosError<{ detail?: string }>).response?.data?.detail;
      setError(typeof detail === "string" ? detail : "Upload failed — try again.");
    }
  };

  return (
    <form onSubmit={onSubmit} className="bg-white rounded-xl shadow-sm border border-slate-100 p-5 space-y-4">
      <h3 className="font-semibold text-slate-700 flex items-center gap-2">
        <Upload size={16} className="text-blue-500" /> Upload document
      </h3>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">Document type</label>
          <select
            value={docType}
            onChange={(e) => setDocType(e.target.value)}
            className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
          >
            {DOC_TYPES.map((t) => (
              <option key={t} value={t}>{DOC_TYPE_LABELS[t]}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">File (PDF, JPG or PNG — max 10 MB)</label>
          <input
            ref={fileRef}
            type="file"
            accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
            className="w-full text-sm text-slate-600 file:mr-3 file:px-3 file:py-2 file:rounded-lg file:border-0 file:bg-blue-50 file:text-blue-700 file:text-sm file:font-medium hover:file:bg-blue-100"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">Expiry date (optional)</label>
          <input
            type="date"
            value={expiry}
            onChange={(e) => setExpiry(e.target.value)}
            className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
          />
        </div>
      </div>
      {error && <p className="text-sm text-red-600 bg-red-50 border border-red-200 rounded-lg px-3 py-2">{error}</p>}
      {success && <p className="text-sm text-green-700 bg-green-50 border border-green-200 rounded-lg px-3 py-2">{success}</p>}
      <button
        type="submit"
        disabled={upload.isPending}
        className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-sm font-medium px-4 py-2 rounded-lg transition-colors"
      >
        {upload.isPending && <Loader2 size={14} className="animate-spin" />}
        Upload
      </button>
    </form>
  );
}

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "../lib/api";
import type { EmployeeDocument } from "../types";

export const DOC_TYPES = [
  "aadhaar", "pan", "passport", "photo", "resume", "education_certificate",
  "experience_letter", "offer_letter", "signed_contract", "bank_proof", "other",
] as const;

export const DOC_TYPE_LABELS: Record<string, string> = {
  aadhaar: "Aadhaar Card",
  pan: "PAN Card",
  passport: "Passport",
  photo: "Photograph",
  resume: "Resume",
  education_certificate: "Education Certificate",
  experience_letter: "Experience Letter",
  offer_letter: "Offer Letter",
  signed_contract: "Signed Contract",
  bank_proof: "Bank Proof",
  other: "Other",
};

export const useEmployeeDocuments = (empId: number | null) =>
  useQuery<EmployeeDocument[]>({
    queryKey: ["documents", "employee", empId],
    queryFn: () => api.get(`/documents/employee/${empId}`).then((r) => r.data),
    enabled: !!empId,
  });

export const useDocumentQueue = (enabled = true) =>
  useQuery<EmployeeDocument[]>({
    queryKey: ["documents", "queue"],
    queryFn: () => api.get("/documents/queue").then((r) => r.data),
    enabled,
    refetchInterval: 60_000,
  });

export const useUploadDocument = (empId: number) => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (params: { file: File; doc_type: string; expiry_date?: string }) => {
      const form = new FormData();
      form.append("file", params.file);
      form.append("doc_type", params.doc_type);
      if (params.expiry_date) form.append("expiry_date", params.expiry_date);
      return api
        .post(`/documents/${empId}/upload`, form, {
          headers: { "Content-Type": "multipart/form-data" },
        })
        .then((r) => r.data as EmployeeDocument);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["documents"] });
      qc.invalidateQueries({ queryKey: ["onboarding"] }); // uploads auto-complete tasks
    },
  });
};

export const useVerifyDocument = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (docId: number) =>
      api.patch(`/documents/${docId}/verify`).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["documents"] }),
  });
};

export const useRejectDocument = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ docId, reason }: { docId: number; reason: string }) =>
      api.patch(`/documents/${docId}/reject`, { reason }).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["documents"] }),
  });
};

export const useDeleteDocument = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (docId: number) => api.delete(`/documents/${docId}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["documents"] }),
  });
};

/** Fetches a short-lived presigned URL and opens it (browser downloads the file). */
export async function downloadDocument(docId: number) {
  const { data } = await api.get(`/documents/${docId}/download`);
  window.open(data.url, "_blank");
}

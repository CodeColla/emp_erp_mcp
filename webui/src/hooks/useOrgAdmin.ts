import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "../lib/api";

export interface Member {
  user_id: number;
  email: string;
  roles: string[];
  is_org_wide: boolean;
  scope_office_ids: number[];
  is_active: boolean;
  last_login: string | null;
}

export interface OrgProfile {
  id: number;
  name: string;
  legal_name: string | null;
  gstin: string | null;
  pan: string | null;
  cin: string | null;
  address: string | null;
  city: string | null;
  state: string | null;
  pincode: string | null;
}

export const useMembers = () =>
  useQuery<Member[]>({ queryKey: ["org", "members"], queryFn: () => api.get("/org/members").then((r) => r.data) });

export const useAddMember = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (p: { email: string; password: string; roles: string[]; is_org_wide: boolean; scope_office_ids: number[] }) =>
      api.post("/org/members", p).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["org", "members"] }),
  });
};

export const useUpdateMember = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ userId, ...patch }: { userId: number } & Partial<Member>) =>
      api.patch(`/org/members/${userId}`, patch).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["org", "members"] }),
  });
};

export const useOrgProfile = () =>
  useQuery<OrgProfile>({ queryKey: ["org", "profile"], queryFn: () => api.get("/org/profile").then((r) => r.data) });

export const useUpdateOrgProfile = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (p: Partial<OrgProfile>) => api.put("/org/profile", p).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["org"] }),
  });
};

export const ASSIGNABLE_ROLES = ["super_admin", "hr", "payroll_admin", "facilities", "employee"] as const;
export const ROLE_LABEL: Record<string, string> = {
  super_admin: "Super Admin", hr: "HR", payroll_admin: "Payroll", facilities: "Facilities", employee: "Employee",
};

export interface OrgSettings {
  currency: string;
  timezone: string;
  fiscal_year_start_month: number;
  mask_pii_by_default: boolean;
  require_2fa: boolean;
  audit_retention_years: number;
  doc_expiry_alert_days: number;
}

export const useOrgSettings = () =>
  useQuery<OrgSettings>({ queryKey: ["org", "settings"], queryFn: () => api.get("/org/settings").then((r) => r.data) });

export const useUpdateOrgSettings = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (p: Partial<OrgSettings>) => api.put("/org/settings", p).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["org", "settings"] }),
  });
};

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "../lib/api";
import type { Tone } from "../components/ui/Badge";
import type {
  Holiday, LeaveApplication, LeaveBalance, LeavePreview, LeaveType, Paginated,
} from "../types";

/** The shared STATUS_TONE map has no Approved/Cancelled entries, so leave
 * screens pass an explicit tone. */
export const LEAVE_TONE: Record<string, Tone> = {
  Pending: "warning", Approved: "success", Rejected: "danger", Cancelled: "neutral",
};

export const useLeaveTypes = () =>
  useQuery<LeaveType[]>({
    queryKey: ["leaves", "types"],
    queryFn: () => api.get("/leaves/types").then((r) => r.data),
  });

export const useLeaveBalances = (params: { employee_id?: number; year?: number } = {}) =>
  useQuery<LeaveBalance[]>({
    queryKey: ["leaves", "balances", params],
    queryFn: () => api.get("/leaves/balances", { params }).then((r) => r.data),
  });

export interface ApplicationFilters {
  employee_id?: number; status?: string; year?: number; dept_id?: number;
  page?: number; limit?: number;
}

export const useLeaveApplications = (filters: ApplicationFilters = {}) =>
  useQuery<Paginated<LeaveApplication>>({
    queryKey: ["leaves", "applications", filters],
    queryFn: () =>
      api.get("/leaves/applications", { params: { page: 1, limit: 20, ...filters } })
        .then((r) => r.data),
  });

/** The caller's approval inbox — only requests they are authorised to decide. */
export const useLeaveApprovals = (enabled = true) =>
  useQuery<LeaveApplication[]>({
    queryKey: ["leaves", "approvals"],
    queryFn: () => api.get("/leaves/approvals").then((r) => r.data),
    enabled,
    refetchInterval: 60_000,
  });

export const useHolidays = (params: { year?: number; office_id?: number } = {}) =>
  useQuery<Holiday[]>({
    queryKey: ["leaves", "holidays", params],
    queryFn: () => api.get("/leaves/holidays", { params }).then((r) => r.data),
  });

const invalidateLeaves = (qc: ReturnType<typeof useQueryClient>) =>
  qc.invalidateQueries({ queryKey: ["leaves"] });

export interface ApplyPayload {
  leave_type_id: number;
  start_date: string;
  end_date: string;
  reason?: string;
  is_half_day?: boolean;
  employee_id?: number;
}

export const useApplyLeave = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (p: ApplyPayload) =>
      api.post("/leaves/applications", p).then((r) => r.data as LeaveApplication),
    onSuccess: () => invalidateLeaves(qc),
  });
};

/** Server-authoritative day count for the apply form — the client never
 * computes what will be deducted. */
export const usePreviewLeave = () =>
  useMutation({
    mutationFn: (p: ApplyPayload) =>
      api.post("/leaves/preview", p).then((r) => r.data as LeavePreview),
  });

export const useDecideLeave = () => {
  const qc = useQueryClient();
  return {
    approve: useMutation({
      mutationFn: (id: number) =>
        api.patch(`/leaves/applications/${id}/approve`, {}).then((r) => r.data),
      onSuccess: () => invalidateLeaves(qc),
    }),
    reject: useMutation({
      mutationFn: ({ id, rejection_reason }: { id: number; rejection_reason: string }) =>
        api.patch(`/leaves/applications/${id}/reject`, { rejection_reason }).then((r) => r.data),
      onSuccess: () => invalidateLeaves(qc),
    }),
    cancel: useMutation({
      mutationFn: ({ id, cancellation_reason }: { id: number; cancellation_reason?: string }) =>
        api.patch(`/leaves/applications/${id}/cancel`, { cancellation_reason }).then((r) => r.data),
      onSuccess: () => invalidateLeaves(qc),
    }),
  };
};

export const useHolidayActions = () => {
  const qc = useQueryClient();
  const done = () => qc.invalidateQueries({ queryKey: ["leaves", "holidays"] });
  return {
    create: useMutation({
      mutationFn: (p: { holiday_date: string; name: string; office_id?: number | null; is_optional?: boolean }) =>
        api.post("/leaves/holidays", p).then((r) => r.data as Holiday),
      onSuccess: done,
    }),
    remove: useMutation({
      mutationFn: (id: number) => api.delete(`/leaves/holidays/${id}`),
      onSuccess: done,
    }),
  };
};

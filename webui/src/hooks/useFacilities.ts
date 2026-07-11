import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "../lib/api";
import type { Asset, FacilitiesDashboard, MaintenanceTicket, Premise, Vendor } from "../types";

export const useFacilitiesDashboard = () =>
  useQuery<FacilitiesDashboard>({
    queryKey: ["facilities", "dashboard"],
    queryFn: () => api.get("/facilities/dashboard").then((r) => r.data),
  });

export const useAssets = (params: { status?: string; asset_type?: string; q?: string } = {}) =>
  useQuery<Asset[]>({
    queryKey: ["facilities", "assets", params],
    queryFn: () => api.get("/facilities/assets", { params }).then((r) => r.data),
  });

export const useAssetActions = () => {
  const qc = useQueryClient();
  const invalidate = () => qc.invalidateQueries({ queryKey: ["facilities"] });
  return {
    assign: useMutation({
      mutationFn: ({ id, employee_id }: { id: number; employee_id: number }) =>
        api.post(`/facilities/assets/${id}/assign`, { employee_id }).then((r) => r.data),
      onSuccess: invalidate,
    }),
    ret: useMutation({
      mutationFn: (id: number) => api.post(`/facilities/assets/${id}/return`).then((r) => r.data),
      onSuccess: invalidate,
    }),
  };
};

export const useVendors = () =>
  useQuery<Vendor[]>({
    queryKey: ["facilities", "vendors"],
    queryFn: () => api.get("/facilities/vendors").then((r) => r.data),
  });

export const useRenewVendor = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, amc_end }: { id: number; amc_end: string }) =>
      api.post(`/facilities/vendors/${id}/renew`, { amc_end }).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["facilities", "vendors"] }),
  });
};

export const useTickets = () =>
  useQuery<MaintenanceTicket[]>({
    queryKey: ["facilities", "maintenance"],
    queryFn: () => api.get("/facilities/maintenance").then((r) => r.data),
  });

export const useCreateTicket = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (p: { title: string; category: string; priority: string; office_id: number }) =>
      api.post("/facilities/maintenance", p).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["facilities"] }),
  });
};

export const useTransitionTicket = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, status, vendor_id, cost }: { id: number; status: string; vendor_id?: number; cost?: number }) =>
      api.post(`/facilities/maintenance/${id}/transition`, { status, vendor_id, cost }).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["facilities"] }),
  });
};

export const usePremises = () =>
  useQuery<Premise[]>({
    queryKey: ["facilities", "premises"],
    queryFn: () => api.get("/facilities/premises").then((r) => r.data),
  });

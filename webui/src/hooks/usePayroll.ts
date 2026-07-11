import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import api from "../lib/api";
import type { PayrollRun, PayrollRunDetail, SalaryRow, StatutoryRow } from "../types";

export const usePayrollRuns = () =>
  useQuery<PayrollRun[]>({
    queryKey: ["payroll", "runs"],
    queryFn: () => api.get("/payroll/runs").then((r) => r.data),
  });

export const usePayrollRun = (id: number | null) =>
  useQuery<PayrollRunDetail>({
    queryKey: ["payroll", "run", id],
    queryFn: () => api.get(`/payroll/runs/${id}`).then((r) => r.data),
    enabled: !!id,
  });

export const useCreateRun = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (p: { month: number; year: number }) =>
      api.post("/payroll/runs", p).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["payroll"] }),
  });
};

export const useAdvanceRun = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.post(`/payroll/runs/${id}/advance`).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["payroll"] }),
  });
};

export const useSalaryStructures = () =>
  useQuery<SalaryRow[]>({
    queryKey: ["payroll", "salary"],
    queryFn: () => api.get("/payroll/salary-structures").then((r) => r.data),
  });

export const useStatutoryRegister = () =>
  useQuery<StatutoryRow[]>({
    queryKey: ["payroll", "statutory"],
    queryFn: () => api.get("/payroll/statutory-register").then((r) => r.data),
  });

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AxiosError } from "axios";
import api from "../lib/api";
import type { StatutoryProfile } from "../types";

export const useStatutoryProfile = (empId: number | null, reveal = false) =>
  useQuery<StatutoryProfile | null>({
    queryKey: ["statutory", empId, reveal],
    queryFn: () =>
      api
        .get(`/statutory/${empId}`, { params: reveal ? { reveal: true } : {} })
        .then((r) => r.data)
        .catch((e: AxiosError) => {
          if (e.response?.status === 404) return null; // profile not created yet
          throw e;
        }),
    enabled: !!empId,
  });

export const useUpsertStatutory = (empId: number) => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Partial<StatutoryProfile>) =>
      api.put(`/statutory/${empId}`, payload).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["statutory", empId] }),
  });
};

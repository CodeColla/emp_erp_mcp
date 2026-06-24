import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import api from "../lib/api";
import type { Team } from "../types";

export const useTeams = (dept_id?: number) =>
  useQuery<Team[]>({
    queryKey: ["teams", dept_id],
    queryFn: () => api.get("/teams/", { params: dept_id ? { dept_id } : {} }).then(r => r.data),
  });

export const useTeam = (id: number) =>
  useQuery<Team>({
    queryKey: ["teams", id],
    queryFn: () => api.get(`/teams/${id}`).then(r => r.data),
    enabled: !!id,
  });

export const useCreateTeam = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: Partial<Team>) => api.post("/teams/", data).then(r => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["teams"] }),
  });
};

export const useUpdateTeam = (id: number) => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: Partial<Team>) => api.put(`/teams/${id}`, data).then(r => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["teams"] }),
  });
};

export const useDeleteTeam = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.delete(`/teams/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["teams"] }),
  });
};

export const useAddTeamMember = (teamId: number) => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: { employee_id: number; role: string; joined_date: string }) =>
      api.post(`/teams/${teamId}/members`, data).then(r => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["teams", teamId] }),
  });
};

export const useRemoveTeamMember = (teamId: number) => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (empId: number) => api.delete(`/teams/${teamId}/members/${empId}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["teams", teamId] }),
  });
};

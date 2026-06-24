import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import api from "../lib/api";
import type { Department, Employee, Paginated } from "../types";

export const useDepartments = () =>
  useQuery<Department[]>({ queryKey: ["departments"], queryFn: () => api.get("/departments/").then(r => r.data) });

export const useDepartment = (id: number) =>
  useQuery<Department>({
    queryKey: ["departments", id],
    queryFn: () => api.get(`/departments/${id}`).then(r => r.data),
    enabled: !!id,
  });

export const useDepartmentEmployees = (id: number, page = 1, limit = 20) =>
  useQuery<Paginated<Employee>>({
    queryKey: ["departments", id, "employees", page],
    queryFn: () => api.get(`/departments/${id}/employees`, { params: { page, limit } }).then(r => r.data),
    enabled: !!id,
  });

export const useCreateDepartment = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: Partial<Department>) => api.post("/departments/", data).then(r => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["departments"] }),
  });
};

export const useUpdateDepartment = (id: number) => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: Partial<Department>) => api.put(`/departments/${id}`, data).then(r => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["departments"] }),
  });
};

export const useDeleteDepartment = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.delete(`/departments/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["departments"] }),
  });
};

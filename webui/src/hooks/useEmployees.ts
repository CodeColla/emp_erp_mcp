import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import api from "../lib/api";
import type { Employee, Paginated } from "../types";

interface EmployeeFilters {
  page?: number;
  limit?: number;
  dept_id?: number;
  office_id?: number;
  status?: string;
  gender?: string;
  search?: string;
}

export const useEmployees = (filters: EmployeeFilters = {}) =>
  useQuery<Paginated<Employee>>({
    queryKey: ["employees", filters],
    queryFn: () => api.get("/employees/", { params: { page: 1, limit: 20, ...filters } }).then(r => r.data),
  });

export const useEmployee = (id: number) =>
  useQuery<Employee>({
    queryKey: ["employees", id],
    queryFn: () => api.get(`/employees/${id}`).then(r => r.data),
    enabled: !!id,
  });

export const useCreateEmployee = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: Partial<Employee>) => api.post("/employees/", data).then(r => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["employees"] }),
  });
};

export const useUpdateEmployee = (id: number) => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: Partial<Employee>) => api.put(`/employees/${id}`, data).then(r => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["employees"] });
      qc.invalidateQueries({ queryKey: ["employees", id] });
    },
  });
};

export const useDeleteEmployee = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.delete(`/employees/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["employees"] }),
  });
};

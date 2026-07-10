import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AxiosError } from "axios";
import api from "../lib/api";
import type {
  ChecklistSummary, OnboardingChecklist, OnboardingTemplate, OnboardingTemplateItem,
} from "../types";

export const useOnboardingOverview = (enabled = true) =>
  useQuery<ChecklistSummary[]>({
    queryKey: ["onboarding", "overview"],
    queryFn: () => api.get("/onboarding/overview").then((r) => r.data),
    enabled,
  });

export const useChecklist = (empId: number | null) =>
  useQuery<OnboardingChecklist | null>({
    queryKey: ["onboarding", "checklist", empId],
    queryFn: () =>
      api
        .get(`/onboarding/checklists/${empId}`)
        .then((r) => r.data)
        .catch((e: AxiosError) => {
          if (e.response?.status === 404) return null; // no checklist is a normal state
          throw e;
        }),
    enabled: !!empId,
  });

export const useTemplates = (enabled = true) =>
  useQuery<OnboardingTemplate[]>({
    queryKey: ["onboarding", "templates"],
    queryFn: () => api.get("/onboarding/templates").then((r) => r.data),
    enabled,
  });

export interface TemplateDraft {
  name: string;
  description?: string;
  is_default: boolean;
  items: Omit<OnboardingTemplateItem, "id">[];
}

export const useCreateTemplate = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (draft: TemplateDraft) =>
      api.post("/onboarding/templates", draft).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["onboarding", "templates"] }),
  });
};

export const useCreateChecklist = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ empId, templateId }: { empId: number; templateId: number }) =>
      api
        .post(`/onboarding/checklists/${empId}?template_id=${templateId}`)
        .then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["onboarding"] }),
  });
};

export const useTaskAction = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ taskId, action }: { taskId: number; action: "complete" | "skip" }) =>
      api.patch(`/onboarding/tasks/${taskId}/${action}`).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["onboarding"] }),
  });
};

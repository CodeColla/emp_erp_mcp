import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import api from "../lib/api";
import type { ChatThreadSummary, ChatThreadDetail } from "../types";

export const useChatThreads = () =>
  useQuery<ChatThreadSummary[]>({
    queryKey: ["chat", "threads"],
    queryFn: () => api.get("/ai/threads").then((r) => r.data),
  });

export const useChatThread = (id: number | null) =>
  useQuery<ChatThreadDetail>({
    queryKey: ["chat", "threads", id],
    queryFn: () => api.get(`/ai/threads/${id}`).then((r) => r.data),
    enabled: !!id,
  });

export const useCreateThread = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api.post("/ai/threads").then((r) => r.data as ChatThreadSummary),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["chat", "threads"] }),
  });
};

export const useRenameThread = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, title }: { id: number; title: string }) =>
      api.patch(`/ai/threads/${id}`, { title }).then((r) => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["chat", "threads"] }),
  });
};

export const useDeleteThread = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.delete(`/ai/threads/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["chat", "threads"] }),
  });
};

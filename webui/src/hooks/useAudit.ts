import { useQuery } from "@tanstack/react-query";
import api from "../lib/api";
import type { AuditLogEntry } from "../types";

export const useAuditLogs = (filters: { action?: string; entity_type?: string }, enabled = true) =>
  useQuery<AuditLogEntry[]>({
    queryKey: ["audit", filters],
    queryFn: () =>
      api
        .get("/auth/audit-logs", { params: { ...filters, limit: 200 } })
        .then((r) => r.data),
    enabled,
  });

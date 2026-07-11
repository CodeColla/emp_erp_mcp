import { useQuery } from "@tanstack/react-query";
import api from "../lib/api";
import type { DashboardStats, HeadcountItem, GenderRatioItem, NewJoiner, BirthdayItem, AttendanceTodayItem } from "../types";

export const useDashboardStats = () =>
  useQuery<DashboardStats>({ queryKey: ["dashboard", "stats"], queryFn: () => api.get("/dashboard/stats").then(r => r.data) });

export const useHeadcountByDept = () =>
  useQuery<HeadcountItem[]>({ queryKey: ["dashboard", "headcount-dept"], queryFn: () => api.get("/dashboard/headcount-by-dept").then(r => r.data) });

export const useHeadcountByOffice = () =>
  useQuery<HeadcountItem[]>({ queryKey: ["dashboard", "headcount-office"], queryFn: () => api.get("/dashboard/headcount-by-office").then(r => r.data) });

export const useGenderRatio = () =>
  useQuery<GenderRatioItem[]>({ queryKey: ["dashboard", "gender"], queryFn: () => api.get("/dashboard/gender-ratio").then(r => r.data) });

export const useNewJoiners = () =>
  useQuery<NewJoiner[]>({ queryKey: ["dashboard", "new-joiners"], queryFn: () => api.get("/dashboard/new-joiners").then(r => r.data) });

export const useUpcomingBirthdays = () =>
  useQuery<BirthdayItem[]>({ queryKey: ["dashboard", "birthdays"], queryFn: () => api.get("/dashboard/upcoming-birthdays").then(r => r.data) });

export const useAttendanceToday = () =>
  useQuery<AttendanceTodayItem[]>({ queryKey: ["dashboard", "attendance-today"], queryFn: () => api.get("/dashboard/attendance-today").then(r => r.data) });

export const useOffices = () =>
  useQuery<import("../types").Office[]>({
    queryKey: ["offices"],
    queryFn: () => api.get("/offices/").then((r) => r.data),
  });

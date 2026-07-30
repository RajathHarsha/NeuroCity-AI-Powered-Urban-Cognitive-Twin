"use client";
import { useQuery } from "@tanstack/react-query";
import apiClient from "@/lib/api";

export function useLiveIncidents() {
    return useQuery({
        queryKey: ["incidents-live"],
        queryFn: async () => {
            const r = await apiClient.get("/incidents/live");
            return r.data;
        },
        staleTime: 2 * 60 * 1000,
        refetchInterval: 2 * 60 * 1000, // 2-min refresh
        refetchOnMount: true,
    });
}
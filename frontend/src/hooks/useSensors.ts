"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { SensorListResponse } from "@/types";

export function useSensors(zoneId: string | null) {
    return useQuery({
        queryKey: ["sensors", zoneId],
        queryFn: async (): Promise<SensorListResponse> => {
            const response = await api.zones.getSensors(zoneId!);
            return response.data;
        },
        enabled: !!zoneId && typeof window !== "undefined",
        staleTime: 60_000,
        retry: 1,
        throwOnError: false,
    });
}
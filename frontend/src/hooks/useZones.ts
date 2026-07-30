"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Zone, ZoneListResponse, ZoneMetrics, SensorListResponse } from "@/types";

export function useZones(params?: {
    zone_type?: string;
    page?: number;
    page_size?: number;
}) {
    return useQuery({
        queryKey: ["zones", params],
        queryFn: async (): Promise<ZoneListResponse> => {
            const response = await api.zones.list(params);
            return response.data;
        },
        enabled: true,
        staleTime: 5 * 60 * 1000,
        retry: 1,
        throwOnError: false,
    });
}

export function useZone(id: string | null) {
    return useQuery({
        queryKey: ["zone", id],
        queryFn: async (): Promise<Zone> => {
            const response = await api.zones.get(id!);
            return response.data;
        },
        enabled: !!id,
        staleTime: 5 * 60 * 1000,
        throwOnError: false,
    });
}

export function useZoneMetrics(zoneId: string | null) {
    return useQuery({
        queryKey: ["zone-metrics", zoneId],
        queryFn: async (): Promise<ZoneMetrics> => {
            const response = await api.zones.getMetrics(zoneId!);
            return response.data;
        },
        enabled: !!zoneId,
        refetchInterval: 30_000,
        staleTime: 25_000,
        retry: 1,
        throwOnError: false,
    });
}

export function useZoneSensors(zoneId: string | null) {
    return useQuery({
        queryKey: ["zone-sensors", zoneId],
        queryFn: async (): Promise<SensorListResponse> => {
            const response = await api.zones.getSensors(zoneId!);
            return response.data;
        },
        enabled: !!zoneId,
        staleTime: 60_000,
        retry: 1,
        throwOnError: false,
    });
}
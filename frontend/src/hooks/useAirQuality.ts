"use client";
import { useQuery } from "@tanstack/react-query";
import apiClient from "@/lib/api";

export interface AirQualityStation {
    name: string;
    lat: number;
    lon: number;
    pm25: number;
    pm10: number;
    level: string;
    color: string;
}

export interface AirQualityData {
    fetched_at: string;
    source: string;
    city: string;
    coordinates: { lat: number; lon: number };
    city_average_pm25: number;
    dominant_level: { label: string; color: string };
    worst_zone: { name: string; pm25: number };
    best_zone: { name: string; pm25: number };
    stations: AirQualityStation[];
}

export interface AirQualityEnvelope {
    success: boolean;
    data: AirQualityData;
    error: string | null;
    timestamp: string;
}

/**
 * Live PM2.5 across Bengaluru zones from GET /air-quality/live.
 * Polls every 30 seconds. The endpoint is cached server-side (5 min)
 * and always returns data (simulated fallback), so this never errors out.
 */
export function useAirQuality() {
    return useQuery({
        queryKey: ["air-quality", "live"],
        queryFn: async (): Promise<AirQualityEnvelope> => {
            const r = await apiClient.get("/air-quality/live");
            return r.data;
        },
        staleTime: 25_000,
        refetchInterval: 30_000, // live: refresh every 30s
        refetchOnMount: true,
        retry: 1,
        throwOnError: false,
    });
}

/** True when the reading is fresh (< 2 minutes old). Drives the "Live" badge. */
export function isFresh(fetchedAt?: string | null): boolean {
    if (!fetchedAt) return false;
    return Date.now() - new Date(fetchedAt).getTime() < 2 * 60 * 1000;
}
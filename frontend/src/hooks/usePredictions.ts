"use client";

import { useQuery, useMutation } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { ModelInfo, PredictionResponse } from "@/types";

export function useModelInfo() {
    return useQuery({
        queryKey: ["model-info"],
        queryFn: async (): Promise<ModelInfo> => {
            const response = await api.predictions.modelInfo();
            return response.data;
        },
        enabled: typeof window !== "undefined",
        staleTime: 10 * 60 * 1000,
        retry: 1,
        throwOnError: false,
    });
}

export interface ForecastFactor {
    name: string;
    weight: number;
}
export interface ForecastPoint {
    step: number;
    hour: number;
    label: string;
    flow: number;
    congestion_level: string;
}
export interface ForecastData {
    zone_id: string;
    zone_name: string;
    predicted_flow: number;
    unit: string;
    confidence: string;
    congestion_level: string;
    model_used: string;
    baseline_mean: number;
    factors: ForecastFactor[];
    forecast: ForecastPoint[];
}
export interface ForecastEnvelope {
    success: boolean;
    data: ForecastData;
    error: string | null;
    timestamp: string;
}

export function useForecast() {
    return useMutation({
        mutationFn: async (data: {
            zone_id?: string;
            zone_name?: string;
            current_flow?: number;
            weather?: string;
            horizon_hours?: number;
        }): Promise<ForecastEnvelope> => {
            const response = await api.predictions.forecast(data);
            return response.data;
        },
    });
}

export function usePredictTraffic() {
    return useMutation({
        mutationFn: async (data: {
            zone_id: string;
            features: Record<string, number>;
            horizon_minutes: number;
        }): Promise<PredictionResponse> => {
            const response = await api.predictions.predict(data);
            return response.data;
        },
    });
}

export function useBatchPredictions(
    zoneIds: string[],
    features: Record<string, number>,
    horizonMinutes: number,
    enabled: boolean = true
) {
    return useQuery({
        queryKey: ["batch-predictions", zoneIds, horizonMinutes],
        queryFn: async () => {
            const response = await api.predictions.predictBatch({
                zone_ids: zoneIds,
                features,
                horizon_minutes: horizonMinutes,
            });
            return response.data;
        },
        enabled: enabled && zoneIds.length > 0 && typeof window !== "undefined",
        refetchInterval: 60_000,
        staleTime: 55_000,
        retry: 1,
        throwOnError: false,
    });
}

// Alias for backward compatibility with pages that import usePredictions
export { usePredictTraffic as usePredictions };
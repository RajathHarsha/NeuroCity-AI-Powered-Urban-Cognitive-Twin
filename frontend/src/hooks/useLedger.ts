"use client";

import { useQuery } from "@tanstack/react-query";
import apiClient from "@/lib/api";

export interface LiveAccuracy {
    window_hours: number;
    n_scored: number;
    n_pending: number;
    /** Null when nothing has matured -- never zero. */
    mae: number | null;
    median_absolute_error: number | null;
    p90_absolute_error?: number | null;
    skill_vs_persistence: number | null;
    beats_persistence: boolean | null;
    by_engine?: Record<string, { n: number; mae: number }>;
    storage: string;
    note?: string;
    caveat?: string;
}

export interface LiveAccuracyEnvelope {
    live: LiveAccuracy;
    offline_reference: {
        test_mae: number | null;
        test_r2: number | null;
        engine: string;
        corpus: {
            dataset: string;
            location: string;
            period: string;
            n_rows: number;
            is_local_to_serving_city: boolean;
            caveat: string;
        };
    };
    why_these_differ: string;
}

export interface ErrorBucket {
    hour_start: string;
    label: string;
    n: number;
    mae: number | null;
}

export interface LedgerEntry {
    prediction_id: string;
    corridor_id: string;
    corridor_name: string;
    metric: string;
    horizon_minutes: number;
    predicted_at: string;
    target_at: string;
    predicted_value: number;
    engine: string;
    actual_value: number | null;
    absolute_error: number | null;
    scored_at: string | null;
    status: "scored" | "pending";
}

/** Observed accuracy over a recent window. */
export function useLiveAccuracy(hours = 24) {
    return useQuery({
        queryKey: ["ledger", "live-accuracy", hours],
        queryFn: async (): Promise<LiveAccuracyEnvelope> => {
            const res = await apiClient.get("/ledger/live-accuracy", {
                params: { hours },
            });
            return res.data;
        },
        enabled: typeof window !== "undefined",
        refetchInterval: 60_000,
        staleTime: 55_000,
        retry: 1,
        throwOnError: false,
    });
}

export function useErrorTimeline(buckets = 24) {
    return useQuery({
        queryKey: ["ledger", "timeline", buckets],
        queryFn: async (): Promise<{ buckets: ErrorBucket[]; storage: string }> => {
            const res = await apiClient.get("/ledger/timeline", {
                params: { buckets },
            });
            return res.data;
        },
        enabled: typeof window !== "undefined",
        refetchInterval: 60_000,
        retry: 1,
        throwOnError: false,
    });
}

export function useRecentPredictions(limit = 25) {
    return useQuery({
        queryKey: ["ledger", "recent", limit],
        queryFn: async (): Promise<{ entries: LedgerEntry[]; count: number }> => {
            const res = await apiClient.get("/ledger/recent", {
                params: { limit },
            });
            return res.data;
        },
        enabled: typeof window !== "undefined",
        refetchInterval: 30_000,
        retry: 1,
        throwOnError: false,
    });
}

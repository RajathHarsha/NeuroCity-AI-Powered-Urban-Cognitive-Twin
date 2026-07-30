"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { AlertListResponse } from "@/types";

export function useAlerts(params?: {
    severity?: string;
    zone_id?: string;
    is_resolved?: boolean;
    limit?: number;
}) {
    return useQuery({
        queryKey: ["alerts", params],
        queryFn: async (): Promise<AlertListResponse> => {
            const response = await api.alerts.list(params);
            return response.data;
        },
        enabled: typeof window !== "undefined",
        refetchInterval: 15_000,
        staleTime: 10_000,
        retry: 1,
        throwOnError: false,
    });
}

export function useAcknowledgeAlert() {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: async ({
            alertId,
            acknowledgedBy,
        }: {
            alertId: string;
            acknowledgedBy: string;
        }) => {
            const response = await api.alerts.acknowledge(alertId, acknowledgedBy);
            return response.data;
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["alerts"] });
        },
    });
}
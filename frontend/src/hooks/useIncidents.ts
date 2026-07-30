"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { IncidentListResponse, Incident, MergedIncidentsResponse } from "@/types";

/**
 * Primary feed for the Incidents page.
 * Hits GET /incidents/merged which returns DB incidents + live TomTom
 * incidents + status counts, and auto-seeds demo data server-side when
 * the DB is empty (so the page is never blank).
 *
 * Filtering is done client-side against the already-fetched list — this
 * hook does NOT re-fetch when the status filter changes.
 */
export function useMergedIncidents(refetchMs: number | false = 30_000) {
    return useQuery({
        queryKey: ["incidents", "merged"],
        queryFn: async (): Promise<MergedIncidentsResponse> => {
            const response = await api.incidents.merged();
            return response.data;
        },
        enabled: typeof window !== "undefined",
        refetchInterval: refetchMs,
        staleTime: 10_000,
        retry: 1,
        throwOnError: false,
    });
}

export function useIncidents(params?: {
    status?: string;
    severity?: number;
    zone_id?: string;
    page?: number;
    page_size?: number;
}) {
    return useQuery({
        queryKey: ["incidents", params],
        queryFn: async (): Promise<IncidentListResponse> => {
            const response = await api.incidents.list(params);
            return response.data;
        },
        enabled: typeof window !== "undefined",
        refetchInterval: 30_000,
        staleTime: 25_000,
        retry: 1,
        throwOnError: false,
    });
}

export function useUpdateIncident() {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: async ({
            id,
            data,
        }: {
            id: string;
            data: { status?: string; operator_notes?: string };
        }): Promise<Incident> => {
            const response = await api.incidents.update(id, data);
            return response.data;
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["incidents"] });
        },
    });
}

export function useCreateIncident() {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: async (data: {
            zone_id?: string;
            incident_type: string;
            severity: number;
            description?: string;
        }): Promise<Incident> => {
            const response = await api.incidents.create(data);
            return response.data;
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["incidents"] });
        },
    });
}
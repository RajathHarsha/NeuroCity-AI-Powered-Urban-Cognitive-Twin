"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { SimulationListResponse, Simulation } from "@/types";

export function useSimulations(params?: { page?: number; page_size?: number }) {
    return useQuery({
        queryKey: ["simulations", params],
        queryFn: async (): Promise<SimulationListResponse> => {
            const response = await api.simulations.list(params);
            return response.data;
        },
        enabled: typeof window !== "undefined",
        staleTime: 30_000,
        retry: 1,
        throwOnError: false,
    });
}

export function useSimulation(id: string | null) {
    return useQuery({
        queryKey: ["simulation", id],
        queryFn: async (): Promise<Simulation> => {
            const response = await api.simulations.get(id!);
            return response.data;
        },
        enabled: !!id && typeof window !== "undefined",
        retry: 1,
        throwOnError: false,
    });
}

export function useCreateSimulation() {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: async (data: {
            name: string;
            description?: string;
            scenario_json?: Record<string, unknown>;
        }): Promise<Simulation> => {
            const response = await api.simulations.create(data);
            return response.data;
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["simulations"] });
        },
    });
}
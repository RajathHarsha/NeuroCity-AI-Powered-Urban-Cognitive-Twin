"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import apiClient from "@/lib/api";

export interface CitizenRoute {
    origin: string;
    destination: string;
    distance_km: number;
    normal_minutes: number;
    usual: { via: string[]; minutes: number };
    suggested: { via: string[]; minutes: number };
    delay_vs_normal_min: number;
    time_saved_min: number;
    delay_cause: string | null;
    use_suggested: boolean;
    coords: {
        origin: { lat: number; lon: number };
        destination: { lat: number; lon: number };
    };
}

export interface CitizenBmtc {
    route: string;
    corridor: string;
    scheduled: string;
    expected: string;
    delay_min: number;
    bunching: boolean;
    status: string;
    reason: string | null;
    alternative: { route: string; corridor: string; delay_min: number; note: string } | null;
}

export interface CitizenAqi {
    station: string;
    pm25: number;
    level: string;
    color: string;
    tip: string;
    mask_recommended: boolean;
    best_window: { hour: number; label: string; projected_pm25: number; text: string } | null;
}

export interface NearbyIncident {
    id: string;
    type: string;
    title: string;
    description: string;
    distance_km: number;
    severity: number;
    what_to_do: string;
}

export interface TimelineNow {
    corridor: string;
    name: string;
    level: string;
    speed_kmph: number;
    congestion_pct: number;
    intervention_active: boolean;
}
export interface TimelineFuture {
    corridor: string;
    name: string;
    state: string;
    eta_minutes: number;
    confidence: number;
    preventable: boolean;
}

export interface CitizenHome {
    timestamp: string;
    you_are_near: string;
    context: {
        weather: { condition: string; is_rain: boolean; source: string };
        is_peak: boolean;
        events: { name: string; venue: string }[];
    };
    route: CitizenRoute;
    bmtc: CitizenBmtc | null;
    air_quality: CitizenAqi | null;
    nearby_incidents: NearbyIncident[];
    whatsapp: { subscribed_in_area: number; recent: { message: string }[] };
    timeline: {
        past: { time: string; title: string; outcome: string; kind: string }[];
        now: TimelineNow[];
        future: TimelineFuture[];
        per_commuter_cost: { inr_per_hr: number; text: string };
    };
}

export function useCitizenAreas() {
    return useQuery({
        queryKey: ["citizen", "areas"],
        queryFn: async (): Promise<{ areas: { id: string; name: string }[] }> => {
            const r = await apiClient.get("/citizen/areas");
            return r.data;
        },
        staleTime: Infinity,
    });
}

export function useCitizenHome(origin: string, destination: string) {
    return useQuery({
        queryKey: ["citizen", "home", origin, destination],
        queryFn: async (): Promise<CitizenHome> => {
            const r = await apiClient.get("/citizen/home", { params: { origin, destination } });
            return r.data;
        },
        refetchInterval: 60_000,
        staleTime: 55_000,
        refetchOnMount: true,
        retry: 1,
        throwOnError: false,
    });
}

export interface PreventReceipt {
    applied: boolean;
    corridor_name: string;
    action: string;
    green_before_s: number;
    green_after_s: number;
    advisory_recipients: number;
    expected_congestion_drop_pct: number;
    expires_in_min: number;
}

export function usePrevent() {
    const qc = useQueryClient();
    return useMutation({
        mutationFn: async (corridor: string): Promise<PreventReceipt> => {
            const r = await apiClient.post("/citizen/prevent", { corridor });
            return r.data;
        },
        onSuccess: () => {
            qc.invalidateQueries({ queryKey: ["citizen", "home"] });
            qc.invalidateQueries({ queryKey: ["brain", "citystate"] });
        },
    });
}

export function useSubscribeWhatsApp() {
    const qc = useQueryClient();
    return useMutation({
        mutationFn: async (area: string) => {
            const r = await apiClient.post("/citizen/subscribe", { area });
            return r.data as { status: string; area: string; subscribers_in_area: number; sample_message: string };
        },
        onSuccess: () => qc.invalidateQueries({ queryKey: ["citizen", "home"] }),
    });
}

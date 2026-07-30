// src/hooks/useLiveIncidents.ts
import { useQuery } from "@tanstack/react-query";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface DbIncident {
    id: string;
    incident_type: string;
    severity: number;
    status: "predicted" | "confirmed" | "resolved" | "false_alarm";
    latitude: number | null;
    longitude: number | null;
    ml_confidence: number | null;
    description: string | null;
    predicted_at: string | null;
    confirmed_at: string | null;
    resolved_at: string | null;
    source: string;
}

export interface LiveIncident {
    id: string;
    type: number;
    title: string;
    severity: number;
    latitude: number | null;
    longitude: number | null;
    delay_seconds: number;
    source: "TomTom";
    status: "confirmed";
}

export interface MergedIncidentsResponse {
    timestamp: string;
    db_incidents: DbIncident[];
    live_incidents: LiveIncident[];
    total_db: number;
    total_live: number;
    counts: { predicted: number; confirmed: number; resolved: number };
}

async function fetchMergedIncidents(): Promise<MergedIncidentsResponse> {
    const res = await fetch(`${API}/api/v1/incidents/merged`, {
        headers: { "Content-Type": "application/json" },
        credentials: "include",
    });
    if (!res.ok) throw new Error(`Incidents API error: ${res.status}`);
    return res.json();
}

export function useLiveIncidents() {
    return useQuery<MergedIncidentsResponse>({
        queryKey: ["incidents-merged"],
        queryFn: fetchMergedIncidents,
        refetchInterval: 30_000,   // 30s auto-refresh
        staleTime: 30_000,
        retry: 2,
    });
}
/**
 * NeuroCity — Shared UI utilities
 * ================================
 * Pure, dependency-light helpers used across the operator console.
 */

import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import type { IncidentType, ZoneType, AlertSeverity } from "@/types";

/** Tailwind-aware className combiner. */
export function cn(...inputs: ClassValue[]): string {
    return twMerge(clsx(inputs));
}

// ─────────────────────────────────────────────────────────────
// Number / date formatting
// ─────────────────────────────────────────────────────────────

/** 3264 -> "3,264"; 1250000 -> "1.25M". Null-safe. */
export function formatNumber(
    value: number | null | undefined,
    opts: { compact?: boolean; decimals?: number } = {}
): string {
    if (value === null || value === undefined || Number.isNaN(value)) return "—";
    const { compact = Math.abs(value) >= 1_000_000, decimals } = opts;
    if (compact) {
        return new Intl.NumberFormat("en-IN", {
            notation: "compact",
            maximumFractionDigits: decimals ?? 2,
        }).format(value);
    }
    return new Intl.NumberFormat("en-IN", {
        maximumFractionDigits: decimals ?? 0,
    }).format(value);
}

/**
 * Format an R-squared score as a percentage.
 * Returns an em dash for null/undefined so the UI never invents an accuracy
 * figure when the backend reports that no trained model is loaded.
 */
export function formatR2(value: number | null | undefined): string {
    if (value === null || value === undefined || Number.isNaN(value)) return "—";
    return `${(value * 100).toFixed(2)}%`;
}

/** ISO timestamp -> "01 May 2024, 15:00" in IST. */
export function formatDateTime(
    input: string | number | Date | null | undefined
): string {
    if (!input) return "—";
    const d = new Date(input);
    if (Number.isNaN(d.getTime())) return "—";
    return new Intl.DateTimeFormat("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
        timeZone: "Asia/Kolkata",
    }).format(d);
}

/** "just now" | "4m ago" | "2h ago" | "3d ago". */
export function formatRelativeTime(
    input: string | number | Date | null | undefined
): string {
    if (!input) return "—";
    const d = new Date(input);
    if (Number.isNaN(d.getTime())) return "—";

    const seconds = Math.round((Date.now() - d.getTime()) / 1000);
    if (seconds < 0) {
        // Future timestamp (clock skew, or a scheduled/predicted event).
        const ahead = Math.abs(seconds);
        if (ahead < 60) return "in a moment";
        if (ahead < 3600) return `in ${Math.round(ahead / 60)}m`;
        return `in ${Math.round(ahead / 3600)}h`;
    }
    if (seconds < 45) return "just now";
    if (seconds < 3600) return `${Math.round(seconds / 60)}m ago`;
    if (seconds < 86_400) return `${Math.round(seconds / 3600)}h ago`;
    if (seconds < 2_592_000) return `${Math.round(seconds / 86_400)}d ago`;
    return formatDateTime(d);
}

// ─────────────────────────────────────────────────────────────
// Domain classification
// ─────────────────────────────────────────────────────────────

export interface AQILevel {
    label: string;
    color: string;
    /** Advice string shown next to the badge. */
    advice: string;
}

/**
 * Classify a PM2.5 concentration (micrograms per cubic metre) using CPCB
 * (India) National AQI sub-index breakpoints, which are the relevant standard
 * for Bengaluru — not the US EPA scale the synthetic generator assumed.
 */
export function getAQILevel(pm25: number | null | undefined): AQILevel {
    if (pm25 === null || pm25 === undefined || Number.isNaN(pm25)) {
        return { label: "Unknown", color: "#94a3b8", advice: "No reading available." };
    }
    if (pm25 <= 30) return { label: "Good", color: "#22c55e", advice: "Air quality is satisfactory." };
    if (pm25 <= 60) return { label: "Satisfactory", color: "#84cc16", advice: "Minor discomfort to sensitive groups." };
    if (pm25 <= 90) return { label: "Moderate", color: "#eab308", advice: "Discomfort to people with lung or heart disease." };
    if (pm25 <= 120) return { label: "Poor", color: "#f59e0b", advice: "Discomfort to most on prolonged exposure." };
    if (pm25 <= 250) return { label: "Very Poor", color: "#ef4444", advice: "Respiratory illness on prolonged exposure." };
    return { label: "Severe", color: "#991b1b", advice: "Serious health impact. Avoid outdoor activity." };
}

export interface CongestionLevel {
    label: string;
    color: string;
    /** 0..1 — observed flow as a fraction of reference capacity. */
    ratio: number;
    /** 0..100 — the same figure as a percentage, for progress bars. */
    percentage: number;
}

/**
 * Classify an observed flow (vehicles/hour) against a reference capacity.
 * Default capacity is the city-wide reference peak from TRAFFIC_STATS.
 */
export function getCongestionLevel(
    flow: number | null | undefined,
    capacity = 7_280
): CongestionLevel {
    if (flow === null || flow === undefined || Number.isNaN(flow)) {
        return { label: "Unknown", color: "#94a3b8", ratio: 0, percentage: 0 };
    }
    const ratio = Math.max(0, Math.min(1, flow / capacity));
    const percentage = ratio * 100;
    if (ratio >= 0.8) return { label: "Severe", color: "#ef4444", ratio, percentage };
    if (ratio >= 0.6) return { label: "Heavy", color: "#f59e0b", ratio, percentage };
    if (ratio >= 0.4) return { label: "Moderate", color: "#eab308", ratio, percentage };
    return { label: "Free flowing", color: "#22c55e", ratio, percentage };
}

// ─────────────────────────────────────────────────────────────
// Colour maps
// ─────────────────────────────────────────────────────────────

const SEVERITY_COLORS: Record<string, string> = {
    low: "#22c55e",
    medium: "#eab308",
    high: "#f59e0b",
    critical: "#ef4444",
};

/** Accepts either the string severity ("high") or the numeric 1..5 scale. */
export function severityColor(severity: AlertSeverity | string | number): string {
    if (typeof severity === "number") {
        if (severity >= 5) return "#991b1b";
        if (severity >= 4) return "#ef4444";
        if (severity >= 3) return "#f59e0b";
        if (severity >= 2) return "#eab308";
        return "#22c55e";
    }
    return SEVERITY_COLORS[String(severity).toLowerCase()] ?? "#94a3b8";
}

const ZONE_TYPE_COLORS: Record<string, string> = {
    residential: "#38bdf8",
    commercial: "#a855f7",
    transit: "#00d4ff",
    market: "#f59e0b",
    park: "#22c55e",
    hospital: "#ef4444",
    mixed: "#94a3b8",
};

export function zoneTypeColor(zoneType: ZoneType | string): string {
    return ZONE_TYPE_COLORS[String(zoneType).toLowerCase()] ?? "#94a3b8";
}

const INCIDENT_TYPE_COLORS: Record<string, string> = {
    accident: "#ef4444",
    congestion: "#f59e0b",
    road_closure: "#991b1b",
    construction: "#a855f7",
    flood: "#0ea5e9",
    fire: "#dc2626",
    protest: "#eab308",
    other: "#94a3b8",
};

export function incidentTypeColor(incidentType: IncidentType | string): string {
    return INCIDENT_TYPE_COLORS[String(incidentType).toLowerCase()] ?? "#94a3b8";
}

const INCIDENT_TYPE_LABELS: Record<string, string> = {
    accident: "Accident",
    congestion: "Congestion",
    road_closure: "Road closure",
    construction: "Roadworks",
    flood: "Flooding",
    fire: "Fire",
    protest: "Public gathering",
    other: "Other",
};

export function incidentTypeLabel(incidentType: IncidentType | string): string {
    const key = String(incidentType ?? "").toLowerCase();
    if (INCIDENT_TYPE_LABELS[key]) return INCIDENT_TYPE_LABELS[key];
    if (!key) return "Unknown";
    return key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

// ─────────────────────────────────────────────────────────────
// Synthetic series (explicitly labelled)
// ─────────────────────────────────────────────────────────────

export interface SyntheticPoint {
    timestamp: string;
    /** Alias of `timestamp`, kept for chart components that read `.time`. */
    time: string;
    label: string;
    value: number;
    /** Always "simulated" — this series is NOT an observation. */
    provenance: "simulated";
}

/**
 * Generate a deterministic synthetic hourly series for chart placeholders.
 *
 * IMPORTANT: this produces fabricated data. It is deterministic (seeded by the
 * hour, not Math.random) so it does not shimmer between renders, and every
 * point is tagged `provenance: "simulated"` so the UI can badge it.
 * Never present the output of this function as a measurement.
 */
export function generateMockTimeSeriesData(
    points: number,
    baseline: number,
    amplitude = 0.3
): SyntheticPoint[] {
    const now = new Date();
    const out: SyntheticPoint[] = [];

    for (let i = points - 1; i >= 0; i--) {
        const t = new Date(now.getTime() - i * 3_600_000);
        const hour = t.getHours();

        // Deterministic diurnal shape: twin peaks at ~09:00 and ~18:00.
        const morning = Math.exp(-((hour - 9) ** 2) / 8);
        const evening = Math.exp(-((hour - 18) ** 2) / 8);
        const shape = 0.45 + 0.55 * Math.max(morning, evening);

        // Deterministic pseudo-noise — no Math.random, stable across renders.
        const jitter = Math.sin(hour * 12.9898) * 0.5;

        out.push({
            timestamp: t.toISOString(),
            time: t.toISOString(),
            label: `${String(hour).padStart(2, "0")}:00`,
            value: Math.max(
                0,
                Math.round(baseline * (shape + jitter * amplitude * 0.2))
            ),
            provenance: "simulated",
        });
    }
    return out;
}

// Re-export all types from one place
export * from "./api";

// ─────────────────────────────────────────────────────────────
// UI-specific types (not from API)
// ─────────────────────────────────────────────────────────────

export interface NavItem {
    label: string;
    href: string;
    icon: string;
    badge?: number;
    description?: string;
}

export interface MetricCard {
    label: string;
    value: string | number;
    unit?: string;
    change?: number;
    changeLabel?: string;
    color: "blue" | "traffic" | "pollution" | "crowd" | "prediction";
    icon?: string;
}

export interface ChartDataPoint {
    timestamp: string;
    value: number;
    label?: string;
}

export type ThemeColor =
    | "blue"
    | "traffic"
    | "pollution"
    | "crowd"
    | "prediction"
    | "simulation";

// Import types properly at the top, then use them in the interface
import type { Zone, ZoneMetrics } from "./api";

export interface MapZoneData extends Zone {
    metrics?: ZoneMetrics;
    isSelected?: boolean;
    isHovered?: boolean;
}
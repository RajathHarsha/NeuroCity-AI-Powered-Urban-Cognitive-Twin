import { create } from "zustand";
import { Zone, Alert, Incident } from "@/types";

// ─────────────────────────────────────────────────────────────
// City Store — shared city intelligence state
// ─────────────────────────────────────────────────────────────

interface CityState {
    // Zone selection
    selectedZone: Zone | null;
    hoveredZone: Zone | null;

    // Live data
    zones: Zone[];
    activeAlerts: Alert[];
    activeIncidents: Incident[];
    totalAlerts: number;
    totalIncidents: number;

    // Map state
    mapStyle: "dark" | "satellite" | "terrain";
    mapLayers: {
        traffic: boolean;
        pollution: boolean;
        crowd: boolean;
        sensors: boolean;
        incidents: boolean;
        predictions: boolean;
    };

    // Time simulation
    isLive: boolean;
    simulationTime: Date;

    // Actions
    setSelectedZone: (zone: Zone | null) => void;
    setHoveredZone: (zone: Zone | null) => void;
    setZones: (zones: Zone[]) => void;
    setActiveAlerts: (alerts: Alert[], total: number) => void;
    setActiveIncidents: (incidents: Incident[], total: number) => void;
    setMapStyle: (style: "dark" | "satellite" | "terrain") => void;
    toggleLayer: (layer: keyof CityState["mapLayers"]) => void;
    setIsLive: (live: boolean) => void;
}

export const useCityStore = create<CityState>((set) => ({
    // Initial state
    selectedZone: null,
    hoveredZone: null,
    zones: [],
    activeAlerts: [],
    activeIncidents: [],
    totalAlerts: 0,
    totalIncidents: 0,

    mapStyle: "dark",
    mapLayers: {
        traffic: true,
        pollution: true,
        crowd: true,
        sensors: true,
        incidents: true,
        predictions: false,
    },

    isLive: true,
    simulationTime: new Date(),

    // Actions
    setSelectedZone: (zone) => set({ selectedZone: zone }),
    setHoveredZone: (zone) => set({ hoveredZone: zone }),
    setZones: (zones) => set({ zones }),
    setActiveAlerts: (alerts, total) =>
        set({ activeAlerts: alerts, totalAlerts: total }),
    setActiveIncidents: (incidents, total) =>
        set({ activeIncidents: incidents, totalIncidents: total }),
    setMapStyle: (style) => set({ mapStyle: style }),
    toggleLayer: (layer) =>
        set((state) => ({
            mapLayers: {
                ...state.mapLayers,
                [layer]: !state.mapLayers[layer],
            },
        })),
    setIsLive: (live) => set({ isLive: live }),
}));
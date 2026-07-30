"use client";

import { useState, useMemo, useCallback } from "react";
import DeckGL from "@deck.gl/react";
import { TileLayer } from "@deck.gl/geo-layers";
import { BitmapLayer } from "@deck.gl/layers";
import { ScatterplotLayer, IconLayer } from "@deck.gl/layers";
import { MapViewState } from "@deck.gl/core";
import { Zone } from "@/types";
import { zoneTypeColor } from "@/lib/utils";
import { BENGALURU_CENTER } from "@/lib/constants";

// Permissive shape so both API Zones and the local fallback (which carries
// lat/lon + zone_type) satisfy the prop without `never` unions.
interface CityMapZone {
    id?: string;
    code?: string;
    name: string;
    latitude?: number;
    longitude?: number;
    lat?: number;
    lon?: number;
    zone_type?: string;
    type?: string;
}

interface CityMapProps {
    zones: readonly CityMapZone[];
    onZoneClick?: (zoneId: string) => void;
    selectedZoneId?: string | null;
    height?: string;
}

const INITIAL_VIEW_STATE: MapViewState = {
    longitude: BENGALURU_CENTER.lon,
    latitude: BENGALURU_CENTER.lat,
    zoom: BENGALURU_CENTER.zoom,
    pitch: 45,
    bearing: 0,
};

function hexToRgb(hex: string): [number, number, number] {
    const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
    return result
        ? [parseInt(result[1], 16), parseInt(result[2], 16), parseInt(result[3], 16)]
        : [0, 212, 255];
}

export function CityMap({
    zones,
    onZoneClick,
    selectedZoneId,
    height = "600px",
}: CityMapProps) {
    const [viewState, setViewState] = useState<MapViewState>(INITIAL_VIEW_STATE);
    const [hoveredId, setHoveredId] = useState<string | null>(null);

    // Normalize zone data — works with both API Zone[] and fallback constants
    const normalizedZones = useMemo(() => {
        return zones.map((z) => ({
            id: z.id ?? z.code ?? z.name,
            code: z.code ?? z.id ?? "",
            name: z.name,
            lat: z.latitude ?? z.lat ?? 0,
            lon: z.longitude ?? z.lon ?? 0,
            type: z.zone_type ?? z.type ?? "mixed",
        }));
    }, [zones]);

    const layers = useMemo(() => {
        // Free OpenStreetMap tile layer — no token required
        const tileLayer = new TileLayer({
            id: "osm-tiles",
            data: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
            maxZoom: 19,
            minZoom: 0,
            tileSize: 256,
            renderSubLayers: (props) => {
                const { boundingBox } = props.tile;
                return new BitmapLayer(props, {
                    data: undefined,
                    image: props.data,
                    bounds: [
                        boundingBox[0][0],
                        boundingBox[0][1],
                        boundingBox[1][0],
                        boundingBox[1][1],
                    ],
                    // Dark mode tint over OSM tiles
                    desaturate: 0.7,
                    opacity: 0.45,
                });
            },
        });

        // Zone glow rings (pulse effect)
        const glowLayer = new ScatterplotLayer({
            id: "zone-glow",
            data: normalizedZones,
            getPosition: (d) => [d.lon, d.lat],
            getRadius: (d) =>
                d.id === selectedZoneId ? 900 : hoveredId === d.id ? 700 : 500,
            getFillColor: (d) => {
                const [r, g, b] = hexToRgb(zoneTypeColor(d.type as Zone["zone_type"]));
                return [r, g, b, 40];
            },
            radiusUnits: "meters",
            pickable: false,
            updateTriggers: {
                getRadius: [selectedZoneId, hoveredId],
            },
            transitions: {
                getRadius: 300,
            },
        });

        // Zone markers (clickable points)
        const markerLayer = new ScatterplotLayer({
            id: "zone-markers",
            data: normalizedZones,
            getPosition: (d) => [d.lon, d.lat],
            getRadius: (d) => (d.id === selectedZoneId ? 220 : 160),
            getFillColor: (d) => {
                const [r, g, b] = hexToRgb(zoneTypeColor(d.type as Zone["zone_type"]));
                return [r, g, b, 255];
            },
            getLineColor: [255, 255, 255, 200],
            lineWidthMinPixels: 2,
            stroked: true,
            radiusUnits: "meters",
            pickable: true,
            autoHighlight: true,
            highlightColor: [255, 255, 255, 80],
            onClick: (info) => {
                if (info.object && onZoneClick) {
                    onZoneClick(info.object.id);
                }
            },
            onHover: (info) => {
                setHoveredId(info.object ? info.object.id : null);
            },
            updateTriggers: {
                getRadius: [selectedZoneId],
            },
            transitions: {
                getRadius: 200,
            },
        });

        return [tileLayer, glowLayer, markerLayer];
    }, [normalizedZones, selectedZoneId, hoveredId, onZoneClick]);

    const hoveredZone = normalizedZones.find((z) => z.id === hoveredId);

    return (
        <div
            className="relative w-full rounded-nc-lg overflow-hidden border border-nc-border bg-[#0a0a1a]"
            style={{ height }}
        >
            <DeckGL
                viewState={viewState}
                onViewStateChange={(e) => setViewState(e.viewState as MapViewState)}
                controller={true}
                layers={layers}
                style={{ position: "relative", width: "100%", height: "100%" }}
            />

            {/* Hover tooltip */}
            {hoveredZone && (
                <div className="absolute top-4 left-4 nc-glass rounded-nc px-3 py-2 pointer-events-none z-10">
                    <p className="text-xs font-mono text-nc-text-dim">
                        {hoveredZone.code}
                    </p>
                    <p className="text-sm font-semibold text-nc-text-primary">
                        {hoveredZone.name}
                    </p>
                    <p className="text-[10px] text-nc-text-dim capitalize">
                        {hoveredZone.type.replace(/_/g, " ")}
                    </p>
                </div>
            )}

            {/* Map controls hint */}
            <div className="absolute bottom-4 right-4 nc-glass rounded-nc px-3 py-2 pointer-events-none">
                <p className="text-[10px] text-nc-text-dim">
                    Scroll to zoom · Drag to pan · Click zones for details
                </p>
            </div>

            {/* Legend */}
            <div className="absolute top-4 right-4 nc-glass rounded-nc px-3 py-2.5 space-y-1.5">
                <p className="text-[10px] font-semibold text-nc-text-secondary uppercase tracking-wider mb-1.5">
                    Zone Types
                </p>
                {["commercial", "residential", "mixed", "transit"].map((type) => (
                    <div key={type} className="flex items-center gap-1.5">
                        <span
                            className="w-2 h-2 rounded-full flex-shrink-0"
                            style={{ background: zoneTypeColor(type as Zone["zone_type"]) }}
                        />
                        <span className="text-[10px] text-nc-text-dim capitalize">
                            {type}
                        </span>
                    </div>
                ))}
            </div>
        </div>
    );
}
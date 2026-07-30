"use client";

// Leaflet-based, production-grade live traffic map.
// Client-only — the Traffic page loads it via next/dynamic({ ssr:false }).
// NOTE: Leaflet/markercluster CSS is imported globally in app/layout.tsx — do
// NOT import it here, or it becomes a lazy CSS chunk that can fail to load.

import { useEffect, useMemo } from "react";
import { MapContainer, TileLayer, Marker, Popup, CircleMarker, Tooltip, useMap } from "react-leaflet";
import MarkerClusterGroup from "react-leaflet-cluster";
import { BENGALURU_CENTER, SEVERITY_CONFIG } from "@/lib/constants";
import { incidentTypeLabel, formatRelativeTime } from "@/lib/utils";
import { CAMERAS, nearestCamera } from "@/lib/cameras";
import { incidentDivIcon } from "./markerIcons";
import HeatmapLayer from "./HeatmapLayer";
import VehicleFlowLayer from "./VehicleFlowLayer";
import CCTVFeed from "@/components/cctv/CCTVFeed";
import type { IncidentType } from "@/types";
import { Video, Send } from "lucide-react";

export interface MapIncident {
    id: string;
    incident_type?: string;
    severity: number;
    description?: string | null;
    latitude: number | null;
    longitude: number | null;
    status?: string;
    source?: string;
    time?: string | null;
    delay_seconds?: number;
    length_meters?: number;
}

interface TrafficMapProps {
    incidents: MapIncident[];
    tomtomKey?: string;
    showFlow?: boolean;
    tileKey?: number;
    focus?: { lat: number; lon: number; ts: number } | null;
    onViewCctv?: (cameraId: string) => void;
    onDispatch?: (incident: MapIncident) => void;
    height?: string;
}

const CARTO_DARK = "https://{s}.basemaps.cartocdn.com/dark_nolabels/{z}/{x}/{y}{r}.png";
const CARTO_LABELS = "https://{s}.basemaps.cartocdn.com/dark_only_labels/{z}/{x}/{y}{r}.png";

function severityMeta(sev: number) {
    return SEVERITY_CONFIG[sev as keyof typeof SEVERITY_CONFIG] ?? { label: `L${sev}`, color: "#94a3b8" };
}

// Imperatively fly to a focus point when it changes.
function FlyTo({ focus }: { focus?: { lat: number; lon: number; ts: number } | null }) {
    const map = useMap();
    useEffect(() => {
        if (focus) map.flyTo([focus.lat, focus.lon], 15, { duration: 1.1 });
    }, [focus, map]);
    return null;
}

export default function TrafficMap({
    incidents,
    tomtomKey,
    showFlow = false,
    tileKey = 0,
    focus,
    onViewCctv,
    onDispatch,
    height = "480px",
}: TrafficMapProps) {
    const center: [number, number] = [BENGALURU_CENTER.lat, BENGALURU_CENTER.lon];

    const points = useMemo(
        () => incidents.filter((i) => i.latitude != null && i.longitude != null),
        [incidents]
    );

    // Heatmap: incidents weighted by severity + a little congestion density
    // seeded around each known junction so the overlay reads as "congestion".
    const heatPoints = useMemo<Array<[number, number, number]>>(() => {
        const pts: Array<[number, number, number]> = points.map((i) => [
            i.latitude as number,
            i.longitude as number,
            Math.min(1, (i.severity ?? 1) / 5),
        ]);
        CAMERAS.forEach((c) => {
            for (let k = 0; k < 6; k++) {
                pts.push([c.lat + (Math.random() - 0.5) * 0.02, c.lon + (Math.random() - 0.5) * 0.02, 0.35 + Math.random() * 0.4]);
            }
        });
        return pts;
    }, [points]);

    const flowUrl = tomtomKey
        ? `https://api.tomtom.com/traffic/map/4/tile/flow/relative0/{z}/{x}/{y}.png?key=${tomtomKey}&t=${tileKey}`
        : null;

    return (
        <div className="relative w-full rounded-nc-lg overflow-hidden border border-nc-border nc-map-dark" style={{ height }}>
            <MapContainer
                center={center}
                zoom={BENGALURU_CENTER.zoom}
                scrollWheelZoom
                preferCanvas
                style={{ height: "100%", width: "100%", background: "#060812" }}
            >
                <TileLayer url={CARTO_DARK} subdomains="abcd" attribution="© OpenStreetMap © CARTO" />
                <TileLayer url={CARTO_LABELS} subdomains="abcd" opacity={0.75} />

                {showFlow && flowUrl && <TileLayer key={`flow-${tileKey}`} url={flowUrl} opacity={0.55} />}

                <HeatmapLayer points={heatPoints} />
                <VehicleFlowLayer enabled />
                <FlyTo focus={focus} />

                {/* Junction / CCTV markers — hover shows the zone name */}
                {CAMERAS.map((cam) => (
                    <CircleMarker
                        key={cam.id}
                        center={[cam.lat, cam.lon]}
                        radius={6}
                        pathOptions={{
                            color: cam.online ? "#00d4ff" : "#64748b",
                            fillColor: cam.online ? "#00d4ff" : "#334155",
                            fillOpacity: 0.9,
                            weight: 2,
                        }}
                    >
                        <Tooltip direction="top" offset={[0, -6]} opacity={1}>
                            <span style={{ fontWeight: 600 }}>{cam.name}</span>
                            {cam.online ? " · CCTV live" : " · CCTV offline"}
                        </Tooltip>
                        <Popup minWidth={220}>
                            <div style={{ width: 220 }}>
                                <CCTVFeed camera={cam} variant="thumbnail" />
                                <button
                                    onClick={() => onViewCctv?.(cam.id)}
                                    style={btnStyle("#00d4ff")}
                                >
                                    <Video size={13} /> Open CCTV
                                </button>
                            </div>
                        </Popup>
                    </CircleMarker>
                ))}

                {/* Incident markers with clustering */}
                <MarkerClusterGroup chunkedLoading maxClusterRadius={50} showCoverageOnHover={false}>
                    {points.map((i) => {
                        const type = (i.incident_type ?? "accident") as IncidentType;
                        const sev = severityMeta(i.severity);
                        const cam = nearestCamera(i.latitude as number, i.longitude as number);
                        return (
                            <Marker
                                key={i.id}
                                position={[i.latitude as number, i.longitude as number]}
                                icon={incidentDivIcon(i.incident_type, i.severity)}
                            >
                                <Popup minWidth={250}>
                                    <div style={{ width: 250 }}>
                                        <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 4 }}>
                                            {incidentTypeLabel(type)}
                                        </div>
                                        <div style={{ display: "flex", gap: 6, marginBottom: 6, flexWrap: "wrap" }}>
                                            <span style={pillStyle(sev.color)}>{sev.label}</span>
                                            <span style={pillStyle("#64748b")}>{i.status ?? "confirmed"}</span>
                                            {i.source && <span style={pillStyle("#334155")}>{i.source}</span>}
                                        </div>
                                        <div style={{ fontSize: 12, color: "#cbd5e1", marginBottom: 6 }}>
                                            {i.description ?? "Traffic incident"}
                                        </div>
                                        <div style={{ fontSize: 11, color: "#94a3b8", marginBottom: 6 }}>
                                            {i.delay_seconds ? `Delay ~${Math.round(i.delay_seconds / 60)} min · ` : ""}
                                            {i.length_meters ? `${(i.length_meters / 1000).toFixed(1)} km · ` : ""}
                                            {i.time ? formatRelativeTime(i.time) : "just now"}
                                        </div>

                                        {cam && (
                                            <div style={{ marginBottom: 6 }}>
                                                <CCTVFeed camera={cam} variant="thumbnail" />
                                            </div>
                                        )}

                                        <div style={{ display: "flex", gap: 6 }}>
                                            {cam && (
                                                <button onClick={() => onViewCctv?.(cam.id)} style={btnStyle("#00d4ff")}>
                                                    <Video size={13} /> View CCTV
                                                </button>
                                            )}
                                            <button onClick={() => onDispatch?.(i)} style={btnStyle("#ef4444")}>
                                                <Send size={13} /> Dispatch
                                            </button>
                                        </div>
                                    </div>
                                </Popup>
                            </Marker>
                        );
                    })}
                </MarkerClusterGroup>
            </MapContainer>

            {/* Legend */}
            <div className="absolute bottom-3 left-3 z-[500] nc-glass rounded-nc px-3 py-2 space-y-1">
                <p className="text-[10px] font-semibold text-nc-text-secondary uppercase tracking-wider mb-1">Legend</p>
                {[
                    { label: "Accident", color: "#ef4444" },
                    { label: "Congestion", color: "#f97316" },
                    { label: "Road Closure", color: "#eab308" },
                    { label: "CCTV junction", color: "#00d4ff" },
                ].map((l) => (
                    <div key={l.label} className="flex items-center gap-1.5">
                        <span className="w-2.5 h-2.5 rounded-full flex-shrink-0" style={{ background: l.color }} />
                        <span className="text-[10px] text-nc-text-dim">{l.label}</span>
                    </div>
                ))}
                <div className="pt-1 mt-1 border-t border-white/10 text-[9px] text-nc-text-dim">
                    Heatmap = congestion · dots = live traffic
                </div>
            </div>
        </div>
    );
}

function pillStyle(color: string): React.CSSProperties {
    return {
        fontSize: 10,
        fontWeight: 700,
        color: "#fff",
        background: color,
        borderRadius: 6,
        padding: "1px 6px",
        textTransform: "capitalize",
    };
}

function btnStyle(color: string): React.CSSProperties {
    return {
        flex: 1,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        gap: 4,
        fontSize: 11,
        fontWeight: 600,
        color: "#fff",
        background: color,
        border: "none",
        borderRadius: 6,
        padding: "6px 8px",
        cursor: "pointer",
    };
}

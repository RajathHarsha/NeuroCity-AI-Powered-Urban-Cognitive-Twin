"use client";

// Leaflet CSS is imported globally in app/layout.tsx (not here) to avoid a
// lazy CSS chunk that can fail to load.
import { MapContainer, TileLayer, CircleMarker, Tooltip, useMap } from "react-leaflet";
import { useEffect } from "react";
import type { Camera } from "@/lib/cameras";
import type { MapIncident } from "./TrafficMap";
import { incidentTypeColor } from "@/lib/utils";
import type { IncidentType } from "@/types";

const CARTO_DARK = "https://{s}.basemaps.cartocdn.com/dark_nolabels/{z}/{x}/{y}{r}.png";

function Recenter({ lat, lon }: { lat: number; lon: number }) {
    const map = useMap();
    useEffect(() => {
        map.setView([lat, lon], 14, { animate: true });
    }, [lat, lon, map]);
    return null;
}

export default function MiniMap({
    camera,
    incidents,
    height = "180px",
}: {
    camera: Camera;
    incidents: MapIncident[];
    height?: string;
}) {
    return (
        <div className="rounded-nc overflow-hidden border border-nc-border nc-map-dark" style={{ height }}>
            <MapContainer
                center={[camera.lat, camera.lon]}
                zoom={14}
                zoomControl={false}
                attributionControl={false}
                dragging={false}
                scrollWheelZoom={false}
                doubleClickZoom={false}
                style={{ height: "100%", width: "100%", background: "#060812" }}
            >
                <TileLayer url={CARTO_DARK} subdomains="abcd" />
                <Recenter lat={camera.lat} lon={camera.lon} />

                {/* Camera location */}
                <CircleMarker
                    center={[camera.lat, camera.lon]}
                    radius={7}
                    pathOptions={{ color: "#00d4ff", fillColor: "#00d4ff", fillOpacity: 1, weight: 2 }}
                >
                    <Tooltip permanent direction="top" offset={[0, -6]}>
                        {camera.name}
                    </Tooltip>
                </CircleMarker>

                {/* Nearby incidents */}
                {incidents
                    .filter((i) => i.latitude != null && i.longitude != null)
                    .map((i) => {
                        const c = incidentTypeColor((i.incident_type ?? "accident") as IncidentType);
                        return (
                            <CircleMarker
                                key={i.id}
                                center={[i.latitude as number, i.longitude as number]}
                                radius={4}
                                pathOptions={{ color: c, fillColor: c, fillOpacity: 0.85, weight: 1 }}
                            />
                        );
                    })}
            </MapContainer>
        </div>
    );
}

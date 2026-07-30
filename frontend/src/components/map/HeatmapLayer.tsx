"use client";

import { useEffect } from "react";
import { useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet.heat";

interface Props {
    // [lat, lon, intensity 0..1]
    points: Array<[number, number, number]>;
}

/**
 * Congestion heatmap overlay (green → yellow → red) rendered with leaflet.heat.
 * Replaces the thick uniform TomTom flow lines with a smooth intensity gradient.
 */
export default function HeatmapLayer({ points }: Props) {
    const map = useMap();

    useEffect(() => {
        // leaflet.heat augments L at runtime; the typing is loose.
        const layer = (L as unknown as {
            heatLayer: (pts: Array<[number, number, number]>, opts: object) => L.Layer;
        }).heatLayer(points, {
            radius: 34,
            blur: 26,
            maxZoom: 15,
            minOpacity: 0.25,
            gradient: {
                0.2: "#22c55e",
                0.45: "#eab308",
                0.7: "#f97316",
                1.0: "#ef4444",
            },
        });
        layer.addTo(map);
        return () => {
            map.removeLayer(layer);
        };
    }, [map, points]);

    return null;
}

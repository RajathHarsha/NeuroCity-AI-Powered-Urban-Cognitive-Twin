/**
 * NeuroCity — Junction camera registry
 * =====================================
 *
 * ⚠ THESE ARE NOT REAL CAMERA FEEDS.
 *
 * Bengaluru Traffic Police ATCS camera feeds are not publicly available, so
 * NeuroCity renders a procedurally drawn <canvas> approximation of a night
 * traffic camera (see `components/cctv/CCTVCanvas.tsx`). The junction NAMES
 * and COORDINATES below are real; the imagery, vehicle counts and uptime are
 * synthetic.
 *
 * Every consumer of this module must surface that distinction to the operator
 * — see `lib/provenance.ts`. A control-room tool that lets someone believe
 * they are watching a live junction when they are watching a simulation is a
 * safety problem, not a cosmetic one.
 *
 * To wire a real feed later: give a Camera a `streamUrl` (HLS/WebRTC) and set
 * `synthetic: false`; `CCTVFeed` should then prefer the stream over canvas.
 */

import type { CCTVScene } from "@/components/cctv/CCTVCanvas";
import { PROVENANCE_META, type Provenance } from "./provenance";

export interface Camera {
    id: string;
    name: string;
    /** Real junction latitude. */
    lat: number;
    /** Real junction longitude. */
    lon: number;
    /** Which procedural scene the canvas renderer should draw. */
    scene: CCTVScene;
    /** Simulated uptime flag. */
    online: boolean;
    /** Corridor id in the City Brain model, when this junction maps to one. */
    corridorId?: string;
    /** Real stream URL, when one is ever configured. */
    streamUrl?: string;
    /** True whenever the imagery is procedurally generated rather than captured. */
    synthetic: boolean;
    /** Most common incident class historically reported at this junction. */
    typicalIncident: string;
}

/**
 * Junction coordinates are real Bengaluru locations; imagery is synthetic.
 * Corridor ids match `backend/app/brain/engine.py::CORRIDORS`.
 */
export const CAMERAS: Camera[] = [
    {
        id: "cam-silk-board",
        name: "Silk Board Junction",
        lat: 12.9172,
        lon: 77.6228,
        scene: "flyover",
        online: true,
        corridorId: "silk_board",
        synthetic: true,
        typicalIncident: "Merge congestion",
    },
    {
        id: "cam-orr-marathahalli",
        name: "ORR Marathahalli Bridge",
        lat: 12.956,
        lon: 77.697,
        scene: "highway",
        online: true,
        corridorId: "orr_marathahalli",
        synthetic: true,
        typicalIncident: "Rear-end collision",
    },
    {
        id: "cam-hebbal",
        name: "Hebbal Flyover",
        lat: 13.0358,
        lon: 77.597,
        scene: "flyover",
        online: true,
        corridorId: "hebbal",
        synthetic: true,
        typicalIncident: "Peak-hour gridlock",
    },
    {
        id: "cam-kr-puram",
        name: "KR Puram Hanging Bridge",
        lat: 12.997,
        lon: 77.703,
        scene: "wideroad",
        online: true,
        corridorId: "kr_puram",
        synthetic: true,
        typicalIncident: "Lane blockage",
    },
    {
        id: "cam-ecity",
        name: "Electronic City Toll",
        lat: 12.8452,
        lon: 77.6604,
        scene: "highway",
        online: true,
        corridorId: "ecity",
        synthetic: true,
        typicalIncident: "Toll-plaza queue",
    },
    {
        id: "cam-mg-road",
        name: "MG Road / Trinity",
        lat: 12.9757,
        lon: 77.6097,
        scene: "intersection",
        online: true,
        corridorId: "mg_road",
        synthetic: true,
        typicalIncident: "Pedestrian conflict",
    },
    {
        id: "cam-whitefield",
        name: "Whitefield ORR",
        lat: 12.9698,
        lon: 77.7499,
        scene: "wideroad",
        online: true,
        corridorId: "whitefield",
        synthetic: true,
        typicalIncident: "Signal overflow",
    },
    {
        id: "cam-tin-factory",
        name: "Tin Factory Junction",
        lat: 12.999,
        lon: 77.669,
        scene: "intersection",
        online: false,
        corridorId: "tin_factory",
        synthetic: true,
        typicalIncident: "Heavy-vehicle breakdown",
    },
    {
        id: "cam-indiranagar",
        name: "Indiranagar 100ft Road",
        lat: 12.9784,
        lon: 77.6408,
        scene: "street",
        online: true,
        synthetic: true,
        typicalIncident: "Illegal parking",
    },
    {
        id: "cam-koramangala",
        name: "Koramangala Sony World",
        lat: 12.9352,
        lon: 77.6245,
        scene: "intersection",
        online: true,
        synthetic: true,
        typicalIncident: "Two-wheeler collision",
    },
];

export function getCameraById(id: string | null | undefined): Camera | undefined {
    if (!id) return undefined;
    return CAMERAS.find((c) => c.id === id);
}

/** Great-circle distance in kilometres. */
export function haversineKm(
    aLat: number,
    aLon: number,
    bLat: number,
    bLon: number
): number {
    const R = 6371;
    const toRad = (d: number) => (d * Math.PI) / 180;
    const dLat = toRad(bLat - aLat);
    const dLon = toRad(bLon - aLon);
    const s =
        Math.sin(dLat / 2) ** 2 +
        Math.cos(toRad(aLat)) * Math.cos(toRad(bLat)) * Math.sin(dLon / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(s));
}

/**
 * Nearest camera to a point, or undefined when the coordinates are unusable or
 * nothing is within `maxKm`. Returning undefined rather than the globally
 * nearest camera prevents the UI from showing a junction 40km away as if it
 * were covering the incident.
 */
export function nearestCamera(
    lat: number | null | undefined,
    lon: number | null | undefined,
    maxKm = 3
): Camera | undefined {
    if (
        lat === null ||
        lat === undefined ||
        lon === null ||
        lon === undefined ||
        Number.isNaN(lat) ||
        Number.isNaN(lon)
    ) {
        return undefined;
    }

    let best: Camera | undefined;
    let bestDist = Infinity;

    for (const cam of CAMERAS) {
        const d = haversineKm(lat, lon, cam.lat, cam.lon);
        if (d < bestDist) {
            bestDist = d;
            best = cam;
        }
    }

    return bestDist <= maxKm ? best : undefined;
}

/** Provenance descriptor for anything rendered from a Camera. */
export function cameraProvenance(camera: Camera): Provenance {
    return camera.synthetic
        ? {
              source: "simulated",
              origin: "Procedural canvas renderer (no live feed available)",
              observed_at: null,
              confidence: null,
          }
        : {
              source: "measured",
              origin: camera.streamUrl ?? "Live camera stream",
              observed_at: new Date().toISOString(),
              confidence: null,
          };
}

export const CAMERA_DISCLAIMER = `Imagery is ${PROVENANCE_META.simulated.label.toLowerCase()}: junction names and coordinates are real, the video is procedurally generated.`;

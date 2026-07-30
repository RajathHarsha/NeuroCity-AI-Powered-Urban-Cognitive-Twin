"use client";

import { useMemo } from "react";
import { motion } from "framer-motion";
import { ArrowLeft, Radio, Maximize2, MapPin } from "lucide-react";
import CCTVFeed from "./CCTVFeed";
import MiniMap from "@/components/map/MiniMap";
import { CAMERAS, getCameraById } from "@/lib/cameras";
import type { MapIncident } from "@/components/map/TrafficMap";

interface Props {
    incidents: MapIncident[];
    selectedId: string | null;
    onSelect: (id: string | null) => void;
}

function nearbyIncidents(lat: number, lon: number, incidents: MapIncident[]): MapIncident[] {
    return incidents.filter((i) => {
        if (i.latitude == null || i.longitude == null) return false;
        const dLat = Math.abs(i.latitude - lat);
        const dLon = Math.abs(i.longitude - lon);
        return dLat < 0.05 && dLon < 0.05; // ~5km box
    });
}

export default function CCTVView({ incidents, selectedId, onSelect }: Props) {
    const selected = selectedId ? getCameraById(selectedId) : undefined;
    const onlineCount = CAMERAS.filter((c) => c.online).length;

    const nearby = useMemo(
        () => (selected ? nearbyIncidents(selected.lat, selected.lon, incidents) : []),
        [selected, incidents]
    );

    if (selected) {
        return (
            <div className="p-4 space-y-3">
                <div className="flex items-center justify-between">
                    <button
                        onClick={() => onSelect(null)}
                        className="flex items-center gap-1.5 text-xs text-nc-text-dim hover:text-nc-text-primary transition-colors"
                    >
                        <ArrowLeft className="w-3.5 h-3.5" /> All cameras
                    </button>
                    <span className="inline-flex items-center gap-1 text-[10px] text-nc-success">
                        <Radio className="w-3 h-3" /> {selected.name}
                    </span>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-[1fr_260px] gap-3">
                    {/* Fullscreen feed */}
                    <motion.div
                        key={selected.id}
                        initial={{ opacity: 0, scale: 0.98 }}
                        animate={{ opacity: 1, scale: 1 }}
                        transition={{ duration: 0.25 }}
                        className="h-[420px]"
                    >
                        <CCTVFeed camera={selected} variant="full" className="h-full" />
                    </motion.div>

                    {/* Side panel: mini-map + details + switcher */}
                    <div className="space-y-3">
                        <div>
                            <p className="text-[10px] uppercase tracking-wider text-nc-text-secondary mb-1.5 flex items-center gap-1">
                                <MapPin className="w-3 h-3" /> Location
                            </p>
                            <MiniMap camera={selected} incidents={nearby} height="170px" />
                        </div>
                        <div className="nc-glass rounded-nc p-3 text-xs space-y-1">
                            <div className="flex justify-between">
                                <span className="text-nc-text-dim">Status</span>
                                <span className={selected.online ? "text-nc-success" : "text-nc-text-dim"}>
                                    {selected.online ? "Online" : "Offline"}
                                </span>
                            </div>
                            <div className="flex justify-between">
                                <span className="text-nc-text-dim">Typical incident</span>
                                <span className="text-nc-text-primary">{selected.typicalIncident}</span>
                            </div>
                            <div className="flex justify-between">
                                <span className="text-nc-text-dim">Nearby incidents</span>
                                <span className="text-nc-text-primary">{nearby.length}</span>
                            </div>
                        </div>

                        <div>
                            <p className="text-[10px] uppercase tracking-wider text-nc-text-secondary mb-1.5">
                                Switch camera
                            </p>
                            <div className="grid grid-cols-3 gap-1.5">
                                {CAMERAS.map((c) => (
                                    <button
                                        key={c.id}
                                        onClick={() => onSelect(c.id)}
                                        className={`text-[9px] px-1.5 py-1 rounded border transition-colors truncate ${c.id === selected.id
                                                ? "bg-nc-blue/20 text-nc-blue border-nc-blue/40"
                                                : "text-nc-text-dim border-nc-border hover:text-nc-text-primary"
                                            }`}
                                        title={c.name}
                                    >
                                        {c.name}
                                    </button>
                                ))}
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        );
    }

    // Grid
    return (
        <div className="p-4 space-y-3">
            <div className="flex items-center justify-between">
                <p className="text-xs text-nc-text-dim">
                    {CAMERAS.length} junction cameras · {onlineCount} online
                </p>
                <span className="inline-flex items-center gap-1 text-[10px] text-nc-success">
                    <Radio className="w-3 h-3" /> Feeds simulated
                </span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {CAMERAS.map((cam) => (
                    <CCTVFeed key={cam.id} camera={cam} variant="grid" onExpand={() => onSelect(cam.id)} />
                ))}
            </div>
        </div>
    );
}

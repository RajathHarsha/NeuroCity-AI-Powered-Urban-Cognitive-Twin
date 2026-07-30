"use client";

import { useState } from "react";
import dynamic from "next/dynamic";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { useZones, useZoneMetrics, useZoneSensors } from "@/hooks/useZones";
import { BENGALURU_ZONES_FALLBACK } from "@/lib/constants";
import { zoneTypeColor } from "@/lib/utils";
import { ZoneType } from "@/types"; // ← ADD THIS IMPORT
import { MapPin, Radio, Activity, X } from "lucide-react";

// deck.gl uses WebGL — must be client-only, no SSR
const CityMap = dynamic(
    () => import("@/components/map/CityMap").then((mod) => mod.CityMap),
    {
        ssr: false,
        loading: () => (
            <div className="w-full h-[600px] rounded-nc-lg border border-nc-border bg-[#0a0a1a] flex items-center justify-center">
                <div className="text-center">
                    <div className="w-10 h-10 border-2 border-nc-blue/30 border-t-nc-blue rounded-full animate-spin mx-auto mb-3" />
                    <p className="text-xs text-nc-text-dim">Loading city map…</p>
                </div>
            </div>
        ),
    }
);

export default function MapPage() {
    const { data: zonesData, isLoading } = useZones();
    const [selectedZoneId, setSelectedZoneId] = useState<string | null>(null);

    const apiZones = zonesData?.zones ?? [];
    const hasApiZones = apiZones.length > 0;
    const zones = hasApiZones ? apiZones : BENGALURU_ZONES_FALLBACK;

    const { data: metrics } = useZoneMetrics(
        hasApiZones ? selectedZoneId : null
    );
    const { data: sensors } = useZoneSensors(
        hasApiZones ? selectedZoneId : null
    );

    // Both API zones and the fallback expose `id`, so look up by id uniformly.
    const selectedZone = zones.find((z) => z.id === selectedZoneId);

    return (
        <div className="space-y-6">
            <div>
                <h2 className="text-xl font-display font-bold text-nc-text-primary">
                    City Command Map
                </h2>
                <p className="text-sm text-nc-text-dim mt-0.5">
                    Live geospatial view of Bengaluru&apos;s {zones.length} monitored zones
                </p>
            </div>

            <div className="grid grid-cols-1 xl:grid-cols-4 gap-6">
                {/* Map */}
                <div className="xl:col-span-3">
                    {isLoading ? (
                        <div className="w-full h-[600px] rounded-nc-lg border border-nc-border bg-[#0a0a1a] flex items-center justify-center">
                            <div className="text-center">
                                <div className="w-10 h-10 border-2 border-nc-blue/30 border-t-nc-blue rounded-full animate-spin mx-auto mb-3" />
                                <p className="text-xs text-nc-text-dim">Loading zones…</p>
                            </div>
                        </div>
                    ) : (
                        <CityMap
                            zones={zones}
                            selectedZoneId={selectedZoneId}
                            onZoneClick={(id) => setSelectedZoneId(id)}
                            height="600px"
                        />
                    )}
                </div>

                {/* Side panel */}
                <div className="space-y-4">
                    {selectedZone ? (
                        <Card className="relative">
                            <button
                                onClick={() => setSelectedZoneId(null)}
                                className="absolute top-3 right-3 text-nc-text-dim hover:text-nc-text-primary transition-colors"
                            >
                                <X className="w-4 h-4" />
                            </button>

                            <div className="flex items-center gap-2 mb-3">
                                <span
                                    className="w-2.5 h-2.5 rounded-full"
                                    style={{
                                        background: zoneTypeColor(selectedZone.zone_type as ZoneType),
                                    }}
                                />
                                <span className="text-[10px] font-mono text-nc-text-dim">
                                    {selectedZone.code}
                                </span>
                            </div>

                            <h3 className="text-lg font-semibold text-nc-text-primary mb-0.5">
                                {selectedZone.name}
                            </h3>
                            <p className="text-xs text-nc-text-dim capitalize mb-4">
                                {selectedZone.zone_type.replace(/_/g, " ")}
                            </p>

                            <div className="space-y-3 pt-3 border-t border-nc-border">
                                <div className="flex items-center justify-between">
                                    <span className="text-xs text-nc-text-dim flex items-center gap-1.5">
                                        <Radio className="w-3.5 h-3.5" /> Active Sensors
                                    </span>
                                    <span className="text-sm font-semibold text-nc-text-primary">
                                        {sensors?.total ?? metrics?.sensor_count ?? "—"}
                                    </span>
                                </div>
                                <div className="flex items-center justify-between">
                                    <span className="text-xs text-nc-text-dim flex items-center gap-1.5">
                                        <Activity className="w-3.5 h-3.5" /> Active Incidents
                                    </span>
                                    <span className="text-sm font-semibold text-nc-text-primary">
                                        {metrics?.active_incidents ?? 0}
                                    </span>
                                </div>
                            </div>

                            {!hasApiZones && (
                                <p className="text-[10px] text-nc-text-dim mt-4 pt-3 border-t border-nc-border">
                                    Live metrics unavailable in offline mode
                                </p>
                            )}
                        </Card>
                    ) : (
                        <Card className="text-center py-10">
                            <MapPin className="w-8 h-8 text-nc-text-dim mx-auto mb-3" />
                            <p className="text-sm text-nc-text-secondary">
                                Select a zone on the map
                            </p>
                            <p className="text-xs text-nc-text-dim mt-1">
                                Click any marker to view details
                            </p>
                        </Card>
                    )}

                    <Card>
                        <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-3">
                            All Zones
                        </h3>
                        <div className="space-y-1.5 max-h-[280px] overflow-y-auto scrollbar-hide">
                            {zones.map((zone) => {
                                const id = zone.id;
                                const type = zone.zone_type;
                                return (
                                    <button
                                        key={id}
                                        onClick={() => setSelectedZoneId(id)}
                                        className={`w-full flex items-center gap-2 px-2.5 py-2 rounded-nc text-left transition-colors ${selectedZoneId === id
                                            ? "bg-nc-blue/10 border border-nc-blue/30"
                                            : "hover:bg-white/5 border border-transparent"
                                            }`}
                                    >
                                        <span
                                            className="w-1.5 h-1.5 rounded-full flex-shrink-0"
                                            style={{ background: zoneTypeColor(type as ZoneType) }}  // ← FIXED
                                        />
                                        <span className="text-xs text-nc-text-primary truncate">
                                            {zone.name}
                                        </span>
                                    </button>
                                );
                            })}
                        </div>
                    </Card>
                </div>
            </div>
        </div>
    );
}
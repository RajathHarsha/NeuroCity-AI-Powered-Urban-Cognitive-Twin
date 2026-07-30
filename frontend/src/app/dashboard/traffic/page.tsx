"use client";

import { useState, useMemo, useEffect, useCallback } from "react";
import dynamic from "next/dynamic";
import { AnimatePresence, motion } from "framer-motion";
import {
    LineChart, Line, AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine,
} from "recharts";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Select } from "@/components/ui/Select";
import { StatCard } from "@/components/ui/StatCard";
import { useZones } from "@/hooks/useZones";
import { useMergedIncidents } from "@/hooks/useIncidents";
import { TRAFFIC_STATS } from "@/lib/constants";
import { formatNumber, getCongestionLevel, generateMockTimeSeriesData } from "@/lib/utils";
import { getCameraById } from "@/lib/cameras";
import { ErrorBoundary } from "@/components/ui/ErrorBoundary";
import { Car, Gauge, TrendingUp, Clock, AlertCircle, Map as MapIcon, Video, Radio, Layers, Send, VideoOff } from "lucide-react";
import type { MapIncident } from "@/components/map/TrafficMap";

// Heavy browser-only components — lazy loaded (Issue 5: never block SSR/route render).
const TrafficMap = dynamic(() => import("@/components/map/TrafficMap"), {
    ssr: false,
    loading: () => <div className="nc-skeleton w-full rounded-nc-lg" style={{ height: 480 }} />,
});
const CCTVView = dynamic(() => import("@/components/cctv/CCTVView"), {
    ssr: false,
    loading: () => <div className="nc-skeleton w-full rounded-nc" style={{ height: 420 }} />,
});

const TOMTOM_KEY = process.env.NEXT_PUBLIC_TOMTOM_API_KEY || "";

export default function TrafficPage() {
    const { data: zonesData } = useZones();
    const zones = zonesData?.zones ?? [];

    const [view, setView] = useState<"map" | "cctv">("map");
    const [selectedCameraId, setSelectedCameraId] = useState<string | null>(null);
    const [live, setLive] = useState(true);
    const [showFlow, setShowFlow] = useState(false);
    const [tileKey, setTileKey] = useState(0);
    const [dispatch, setDispatch] = useState<string | null>(null);

    const { data: incidentData } = useMergedIncidents(live ? 15_000 : 30_000);

    useEffect(() => {
        if (!live) return;
        const id = setInterval(() => setTileKey((k) => k + 1), 15_000);
        return () => clearInterval(id);
    }, [live]);

    // Auto-dismiss the dispatch toast.
    useEffect(() => {
        if (!dispatch) return;
        const t = setTimeout(() => setDispatch(null), 3500);
        return () => clearTimeout(t);
    }, [dispatch]);

    const mapIncidents = useMemo<MapIncident[]>(() => {
        const db = incidentData?.db_incidents ?? [];
        const liveInc = incidentData?.live_incidents ?? [];
        return [...db, ...liveInc]
            .filter((i) => i.latitude != null && i.longitude != null)
            .map((i) => {
                const anyI = i as Record<string, unknown>;
                return {
                    id: i.id,
                    incident_type: i.incident_type,
                    severity: i.severity,
                    description: i.description,
                    latitude: i.latitude,
                    longitude: i.longitude,
                    status: i.status,
                    source: anyI.source as string | undefined,
                    time: (anyI.predicted_at as string) ?? (anyI.start_time as string) ?? null,
                    delay_seconds: anyI.delay_seconds as number | undefined,
                    length_meters: anyI.length_meters as number | undefined,
                };
            });
    }, [incidentData]);

    const liveCount = incidentData?.live_incidents?.length ?? 0;

    const onViewCctv = useCallback((cameraId: string) => {
        setSelectedCameraId(cameraId);
        setView("cctv");
    }, []);

    const onDispatch = useCallback((incident: MapIncident) => {
        setDispatch(`Unit dispatched to ${incident.description?.slice(0, 40) ?? "incident"}…`);
    }, []);

    // ── chart data (below the map) ────────────────────────────
    const [selectedZoneCode, setSelectedZoneCode] = useState<string>("");
    const effectiveZoneCode = selectedZoneCode || zones[0]?.id || "";
    const selectedZone = zones.find((z) => z.id === effectiveZoneCode);
    const zoneName = selectedZone?.name ?? "City-wide";

    const timeSeries = useMemo(
        () => generateMockTimeSeriesData(24, TRAFFIC_STATS.mean, 0.35),
        // eslint-disable-next-line react-hooks/exhaustive-deps
        [effectiveZoneCode]
    );
    const currentFlow = timeSeries[timeSeries.length - 1]?.value ?? TRAFFIC_STATS.mean;
    const congestion = getCongestionLevel(currentFlow);

    const peakHourData = useMemo(() => {
        const hours = [6, 7, 8, 9, 12, 15, 17, 18, 19, 21];
        return hours.map((h) => ({
            hour: `${h}:00`,
            flow: Math.round(TRAFFIC_STATS.mean * ((h >= 7 && h <= 9) || (h >= 17 && h <= 19) ? 1.6 : h >= 11 && h <= 14 ? 1.1 : 0.7)),
        }));
    }, []);

    const chartData = useMemo(
        () => timeSeries.map((d) => ({
            time: new Date(d.time).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }),
            flow: d.value,
        })),
        [timeSeries]
    );

    const zoneOptions = useMemo(() => zones.map((z) => ({ value: z.id, label: z.name })), [zones]);
    const onZoneChange = useCallback((e: React.ChangeEvent<HTMLSelectElement>) => setSelectedZoneCode(e.target.value), []);

    const selectedCameraName = selectedCameraId ? getCameraById(selectedCameraId)?.name : null;

    return (
        <div className="space-y-6">
            <div className="flex items-start justify-between flex-wrap gap-3">
                <div>
                    <h2 className="text-xl font-display font-bold text-nc-text-primary">Traffic Intelligence</h2>
                    <p className="text-sm text-nc-text-dim mt-0.5">
                        {view === "map"
                            ? `Live map · heatmap · ${liveCount} live incidents`
                            : selectedCameraName
                                ? `CCTV · ${selectedCameraName}`
                                : "CCTV junction cameras"}
                    </p>
                </div>
                <div className="flex items-center gap-2">
                    <div className="flex rounded-nc border border-nc-border overflow-hidden">
                        <button
                            onClick={() => setView("map")}
                            className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium transition-colors ${view === "map" ? "bg-nc-blue/20 text-nc-blue" : "text-nc-text-dim hover:text-nc-text-primary"}`}
                        >
                            <MapIcon className="w-3.5 h-3.5" /> Map
                        </button>
                        <button
                            onClick={() => setView("cctv")}
                            className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium transition-colors ${view === "cctv" ? "bg-nc-blue/20 text-nc-blue" : "text-nc-text-dim hover:text-nc-text-primary"}`}
                        >
                            <Video className="w-3.5 h-3.5" /> CCTV View
                        </button>
                    </div>
                    {view === "map" && (
                        <button
                            onClick={() => setShowFlow((v) => !v)}
                            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-nc text-xs font-medium border transition-colors ${showFlow ? "bg-nc-blue/15 text-nc-blue border-nc-blue/30" : "text-nc-text-dim border-nc-border hover:text-nc-text-primary"}`}
                            title="Toggle TomTom flow tiles"
                        >
                            <Layers className="w-3.5 h-3.5" /> Flow
                        </button>
                    )}
                    <button
                        onClick={() => setLive((v) => !v)}
                        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-nc text-xs font-medium border transition-colors ${live ? "bg-nc-success/15 text-nc-success border-nc-success/30" : "text-nc-text-dim border-nc-border hover:text-nc-text-primary"}`}
                    >
                        <Radio className="w-3.5 h-3.5" /> {live ? "Live" : "Paused"}
                    </button>
                </div>
            </div>

            <Card className="!p-0 overflow-hidden">
                <ErrorBoundary
                    label={view === "map" ? "Live map" : "Camera feed"}
                    fallback={
                        <div className="flex flex-col items-center justify-center gap-2 py-16 text-center">
                            <div className="w-11 h-11 rounded-full bg-nc-warning/10 border border-nc-warning/20 flex items-center justify-center">
                                <VideoOff className="w-5 h-5 text-nc-warning" />
                            </div>
                            <p className="text-sm text-nc-text-secondary">
                                {view === "map" ? "Map" : "Camera feed"} unavailable
                            </p>
                            <p className="text-xs text-nc-text-dim">Reload the page to reconnect</p>
                        </div>
                    }
                >
                    {view === "map" ? (
                        <TrafficMap
                            incidents={mapIncidents}
                            tomtomKey={TOMTOM_KEY}
                            showFlow={showFlow}
                            tileKey={tileKey}
                            onViewCctv={onViewCctv}
                            onDispatch={onDispatch}
                            height="480px"
                        />
                    ) : (
                        <CCTVView incidents={mapIncidents} selectedId={selectedCameraId} onSelect={setSelectedCameraId} />
                    )}
                </ErrorBoundary>
            </Card>

            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                <StatCard label="Current Flow" value={formatNumber(currentFlow)} subtext="veh/hr" icon={<Car className="w-4 h-4" />} color="#f59e0b" badge={<Badge variant="warning" size="sm" dot>{zoneName}</Badge>} />
                <StatCard label="Congestion" value={congestion.label} subtext={`${congestion.percentage.toFixed(0)}% of peak`} icon={<Gauge className="w-4 h-4" />} color={congestion.color} />
                <StatCard label="Live Incidents" value={formatNumber(liveCount)} subtext="from TomTom" icon={<AlertCircle className="w-4 h-4" />} color="#ef4444" />
                <StatCard label="Peak Recorded" value={formatNumber(TRAFFIC_STATS.max)} subtext="all-time high" icon={<TrendingUp className="w-4 h-4" />} color="#00d4ff" />
            </div>

            <Card>
                <div className="flex items-center justify-between mb-4 flex-wrap gap-2">
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest">24-Hour Flow — {zoneName}</h3>
                    <div className="flex items-center gap-2">
                        <div className="w-44"><Select options={zoneOptions} value={effectiveZoneCode} onChange={onZoneChange} /></div>
                        <Badge variant="info" size="sm">Modeled</Badge>
                    </div>
                </div>
                <ResponsiveContainer width="100%" height={280}>
                    <AreaChart data={chartData}>
                        <defs>
                            <linearGradient id="flowGradient" x1="0" y1="0" x2="0" y2="1">
                                <stop offset="0%" stopColor="#f59e0b" stopOpacity={0.35} />
                                <stop offset="100%" stopColor="#f59e0b" stopOpacity={0} />
                            </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                        <XAxis dataKey="time" stroke="#475569" fontSize={10} tickLine={false} />
                        <YAxis stroke="#475569" fontSize={10} tickLine={false} />
                        <Tooltip contentStyle={{ background: "#0d0d20", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 12, fontSize: 12 }} labelStyle={{ color: "#94a3b8" }} />
                        <ReferenceLine y={TRAFFIC_STATS.mean} stroke="#00d4ff" strokeDasharray="4 4" label={{ value: "Mean", position: "insideTopRight", fill: "#00d4ff", fontSize: 10 }} />
                        <Area type="monotone" dataKey="flow" stroke="#f59e0b" strokeWidth={2} fill="url(#flowGradient)" />
                    </AreaChart>
                </ResponsiveContainer>
            </Card>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <Card>
                    <div className="flex items-center gap-2 mb-4">
                        <Clock className="w-4 h-4 text-nc-text-secondary" />
                        <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest">Peak Hours Analysis</h3>
                    </div>
                    <ResponsiveContainer width="100%" height={220}>
                        <LineChart data={peakHourData}>
                            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                            <XAxis dataKey="hour" stroke="#475569" fontSize={10} tickLine={false} />
                            <YAxis stroke="#475569" fontSize={10} tickLine={false} />
                            <Tooltip contentStyle={{ background: "#0d0d20", border: "1px solid rgba(255,255,255,0.1)", borderRadius: 12, fontSize: 12 }} />
                            <Line type="monotone" dataKey="flow" stroke="#00d4ff" strokeWidth={2} dot={{ fill: "#00d4ff", r: 3 }} />
                        </LineChart>
                    </ResponsiveContainer>
                </Card>

                <Card>
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">Congestion Scale</h3>
                    <div className="space-y-3">
                        {[
                            { label: "Free Flow", range: "0–30%", color: "#22c55e" },
                            { label: "Moderate", range: "30–55%", color: "#f59e0b" },
                            { label: "Heavy", range: "55–75%", color: "#f97316" },
                            { label: "Severe", range: "75–100%", color: "#ef4444" },
                        ].map((level) => (
                            <div key={level.label} className="flex items-center gap-3">
                                <span className="w-2.5 h-2.5 rounded-full flex-shrink-0" style={{ background: level.color }} />
                                <span className="text-sm text-nc-text-primary flex-1">{level.label}</span>
                                <span className="text-xs text-nc-text-dim">{level.range}</span>
                            </div>
                        ))}
                        <div className="pt-3 mt-3 border-t border-nc-border">
                            <div className="flex items-center justify-between text-xs mb-1.5">
                                <span className="text-nc-text-dim">Current zone status</span>
                                <span style={{ color: congestion.color }} className="font-semibold">{congestion.label}</span>
                            </div>
                            <div className="w-full h-2 bg-white/5 rounded-full overflow-hidden">
                                <div className="h-full rounded-full transition-all duration-500" style={{ width: `${congestion.percentage}%`, background: congestion.color }} />
                            </div>
                        </div>
                    </div>
                </Card>
            </div>

            {/* Dispatch toast */}
            <AnimatePresence>
                {dispatch && (
                    <motion.div
                        initial={{ opacity: 0, y: 20, x: "-50%" }}
                        animate={{ opacity: 1, y: 0, x: "-50%" }}
                        exit={{ opacity: 0, y: 20, x: "-50%" }}
                        className="fixed bottom-6 left-1/2 z-[1000] flex items-center gap-2 px-4 py-2.5 rounded-nc bg-nc-danger/90 text-white text-sm shadow-lg"
                    >
                        <Send className="w-4 h-4" /> {dispatch}
                    </motion.div>
                )}
            </AnimatePresence>
        </div>
    );
}

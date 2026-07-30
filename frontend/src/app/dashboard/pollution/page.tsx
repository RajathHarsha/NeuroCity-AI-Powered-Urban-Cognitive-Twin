"use client";

import { useMemo } from "react";
import {
    AreaChart,
    Area,
    BarChart,
    Bar,
    XAxis,
    YAxis,
    CartesianGrid,
    Tooltip,
    ResponsiveContainer,
    Cell,
} from "recharts";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { StatCard } from "@/components/ui/StatCard";
import { useAirQuality, isFresh } from "@/hooks/useAirQuality";
import { getAQILevel } from "@/lib/utils";
import { Wind, Droplets, Activity, Leaf, Radio } from "lucide-react";

export default function PollutionPage() {
    const { data: envelope, isLoading } = useAirQuality();
    const aq = envelope?.data;

    const stations = aq?.stations ?? [];
    const avgPM25 = aq?.city_average_pm25 ?? 0;
    const avgLevel = getAQILevel(avgPM25);
    const worstZone = aq?.worst_zone;
    const bestZone = aq?.best_zone;

    const live = isFresh(aq?.fetched_at);
    const isSimulated = aq?.source === "simulated";

    // 24-hour trend derived from the live city average with a realistic
    // diurnal curve (higher at night / evening rush).
    const trend24h = useMemo(() => {
        const data: { time: string; pm25: number }[] = [];
        for (let i = 24; i >= 0; i--) {
            const hour = (24 - i) % 24;
            const nightBoost =
                hour >= 0 && hour <= 6 ? 1.4 : hour >= 18 && hour <= 22 ? 1.2 : 1.0;
            data.push({
                time: `${hour}:00`,
                pm25: Math.round(avgPM25 * nightBoost),
            });
        }
        return data;
    }, [avgPM25]);

    return (
        <div className="space-y-6">
            <div className="flex items-start justify-between flex-wrap gap-3">
                <div>
                    <h2 className="text-xl font-display font-bold text-nc-text-primary">
                        Air Quality Intelligence
                    </h2>
                    <p className="text-sm text-nc-text-dim mt-0.5">
                        PM2.5 monitoring across {stations.length} Bengaluru zones
                    </p>
                </div>
                <div className="flex items-center gap-2">
                    {live ? (
                        <Badge variant="success" size="sm">
                            <Radio className="w-3 h-3" /> Live
                        </Badge>
                    ) : (
                        <Badge variant="default" size="sm">Stale</Badge>
                    )}
                    <Badge variant={isSimulated ? "info" : "success"} size="sm">
                        {aq?.source === "OpenWeatherMap" ? "OpenWeatherMap" : "Simulated"}
                    </Badge>
                </div>
            </div>

            {isLoading ? (
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                    {[...Array(4)].map((_, i) => (
                        <div key={i} className="nc-skeleton h-24 rounded-nc" />
                    ))}
                </div>
            ) : (
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                    <StatCard
                        label="City Average PM2.5"
                        value={avgPM25.toFixed(1)}
                        subtext="µg/m³"
                        icon={<Wind className="w-4 h-4" />}
                        color={avgLevel.color}
                        badge={
                            <Badge
                                variant={
                                    avgLevel.label === "Good"
                                        ? "success"
                                        : avgLevel.label === "Moderate"
                                            ? "warning"
                                            : "critical"
                                }
                                size="sm"
                            >
                                {avgLevel.label}
                            </Badge>
                        }
                    />
                    <StatCard
                        label="Cleanest Zone"
                        value={bestZone?.name ?? "—"}
                        subtext={bestZone ? `${bestZone.pm25} µg/m³` : ""}
                        icon={<Leaf className="w-4 h-4" />}
                        color="#22c55e"
                    />
                    <StatCard
                        label="Most Polluted"
                        value={worstZone?.name ?? "—"}
                        subtext={worstZone ? `${worstZone.pm25} µg/m³` : ""}
                        icon={<Activity className="w-4 h-4" />}
                        color="#ef4444"
                    />
                    <StatCard
                        label="Humidity Avg"
                        value="64%"
                        subtext="relative humidity"
                        icon={<Droplets className="w-4 h-4" />}
                        color="#06b6d4"
                    />
                </div>
            )}

            <Card>
                <div className="flex items-center justify-between mb-4">
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest">
                        24-Hour PM2.5 Trend — City Average
                    </h3>
                    <Badge variant="info" size="sm">Modeled from live avg</Badge>
                </div>
                <ResponsiveContainer width="100%" height={260}>
                    <AreaChart data={trend24h}>
                        <defs>
                            <linearGradient id="pm25Gradient" x1="0" y1="0" x2="0" y2="1">
                                <stop offset="0%" stopColor="#10b981" stopOpacity={0.35} />
                                <stop offset="100%" stopColor="#10b981" stopOpacity={0} />
                            </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                        <XAxis dataKey="time" stroke="#475569" fontSize={10} tickLine={false} />
                        <YAxis stroke="#475569" fontSize={10} tickLine={false} />
                        <Tooltip
                            contentStyle={{
                                background: "#0d0d20",
                                border: "1px solid rgba(255,255,255,0.1)",
                                borderRadius: 12,
                                fontSize: 12,
                            }}
                        />
                        <Area type="monotone" dataKey="pm25" stroke="#10b981" strokeWidth={2} fill="url(#pm25Gradient)" />
                    </AreaChart>
                </ResponsiveContainer>
            </Card>

            <Card>
                <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                    PM2.5 by Zone
                </h3>
                <ResponsiveContainer width="100%" height={300}>
                    <BarChart data={stations} layout="vertical" margin={{ left: 20 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" horizontal={false} />
                        <XAxis type="number" stroke="#475569" fontSize={10} tickLine={false} />
                        <YAxis
                            type="category"
                            dataKey="name"
                            stroke="#475569"
                            fontSize={11}
                            tickLine={false}
                            width={100}
                        />
                        <Tooltip
                            contentStyle={{
                                background: "#0d0d20",
                                border: "1px solid rgba(255,255,255,0.1)",
                                borderRadius: 12,
                                fontSize: 12,
                            }}
                        />
                        <Bar dataKey="pm25" radius={[0, 6, 6, 0]}>
                            {stations.map((entry, i) => (
                                <Cell key={i} fill={entry.color ?? getAQILevel(entry.pm25).color} />
                            ))}
                        </Bar>
                    </BarChart>
                </ResponsiveContainer>
            </Card>

            <Card>
                <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                    AQI Reference Scale
                </h3>
                <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                    {[
                        { label: "Good", range: "0–12", color: "#22c55e" },
                        { label: "Moderate", range: "12–35", color: "#f59e0b" },
                        { label: "Unhealthy (Sensitive)", range: "35–55", color: "#f97316" },
                        { label: "Unhealthy", range: "55–150", color: "#ef4444" },
                        { label: "Very Unhealthy", range: "150–250", color: "#8b5cf6" },
                        { label: "Hazardous", range: "250+", color: "#dc2626" },
                    ].map((level) => (
                        <div key={level.label} className="nc-glass rounded-nc p-3 flex items-center gap-2.5">
                            <span className="w-2.5 h-2.5 rounded-full flex-shrink-0" style={{ background: level.color }} />
                            <div>
                                <p className="text-xs font-medium text-nc-text-primary">{level.label}</p>
                                <p className="text-[10px] text-nc-text-dim">{level.range} µg/m³</p>
                            </div>
                        </div>
                    ))}
                </div>
            </Card>
        </div>
    );
}
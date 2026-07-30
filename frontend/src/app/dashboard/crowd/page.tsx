"use client";

import { useMemo } from "react";
import {
    RadarChart,
    PolarGrid,
    PolarAngleAxis,
    PolarRadiusAxis,
    Radar,
    ResponsiveContainer,
    BarChart,
    Bar,
    XAxis,
    YAxis,
    CartesianGrid,
    Tooltip,
} from "recharts";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { StatCard } from "@/components/ui/StatCard";
import { useZones } from "@/hooks/useZones";
import { BENGALURU_ZONES_FALLBACK } from "@/lib/constants";
import { Users, TrendingUp, MapPin, Clock } from "lucide-react";

export default function CrowdPage() {
    const { data: zonesData } = useZones();
    const apiZones = zonesData?.zones ?? [];
    const zones = apiZones.length > 0 ? apiZones : BENGALURU_ZONES_FALLBACK;

    const crowdData = useMemo(() => {
        return zones.map((z) => {
            // Both the API Zone and the fallback share `name`, `zone_type`, `id`.
            const name = z.name ?? "";
            const type = z.zone_type;
            const seed = name.split("").reduce((a, c) => a + c.charCodeAt(0), 0);
            const baseDensity =
                type === "commercial" ? 75 : type === "mixed" ? 60 : type === "transit" ? 85 : 40;
            const density = Math.min(100, baseDensity + (seed % 20));
            return { zone: name, density, code: z.id };
        });
    }, [zones]);

    const hourlyPattern = [
        { hour: "06:00", density: 20 },
        { hour: "09:00", density: 85 },
        { hour: "12:00", density: 70 },
        { hour: "15:00", density: 55 },
        { hour: "18:00", density: 95 },
        { hour: "21:00", density: 60 },
        { hour: "00:00", density: 15 },
    ];

    const avgDensity = crowdData.reduce((s, d) => s + d.density, 0) / crowdData.length;
    const busiest = crowdData.reduce((a, b) => (a.density > b.density ? a : b));

    const radarData = crowdData.slice(0, 6).map((d) => ({ zone: d.zone, density: d.density }));

    return (
        <div className="space-y-6">
            <div>
                <h2 className="text-xl font-display font-bold text-nc-text-primary">
                    Crowd Intelligence
                </h2>
                <p className="text-sm text-nc-text-dim mt-0.5">
                    Pedestrian density across {zones.length} zones
                </p>
            </div>

            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                <StatCard
                    label="Average Density"
                    value={`${avgDensity.toFixed(0)}%`}
                    subtext="city-wide"
                    icon={<Users className="w-4 h-4" />}
                    color="#8b5cf6"
                />
                <StatCard
                    label="Busiest Zone"
                    value={busiest.zone}
                    subtext={`${busiest.density}% density`}
                    icon={<MapPin className="w-4 h-4" />}
                    color="#ec4899"
                />
                <StatCard
                    label="Peak Hour"
                    value="18:00"
                    subtext="evening rush"
                    icon={<Clock className="w-4 h-4" />}
                    color="#f59e0b"
                />
                <StatCard
                    label="Trend"
                    value="+12%"
                    subtext="vs last week"
                    icon={<TrendingUp className="w-4 h-4" />}
                    color="#22c55e"
                />
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <Card>
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                        Daily Pattern
                    </h3>
                    <ResponsiveContainer width="100%" height={260}>
                        <BarChart data={hourlyPattern}>
                            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                            <XAxis dataKey="hour" stroke="#475569" fontSize={10} tickLine={false} />
                            <YAxis stroke="#475569" fontSize={10} tickLine={false} />
                            <Tooltip
                                contentStyle={{
                                    background: "#0d0d20",
                                    border: "1px solid rgba(255,255,255,0.1)",
                                    borderRadius: 12,
                                    fontSize: 12,
                                }}
                            />
                            <Bar dataKey="density" fill="#8b5cf6" radius={[6, 6, 0, 0]} />
                        </BarChart>
                    </ResponsiveContainer>
                </Card>

                <Card>
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                        Zone Comparison
                    </h3>
                    <ResponsiveContainer width="100%" height={260}>
                        <RadarChart data={radarData}>
                            <PolarGrid stroke="rgba(255,255,255,0.08)" />
                            <PolarAngleAxis dataKey="zone" stroke="#94a3b8" fontSize={10} />
                            <PolarRadiusAxis stroke="rgba(255,255,255,0.08)" fontSize={9} />
                            <Radar
                                name="Density"
                                dataKey="density"
                                stroke="#8b5cf6"
                                fill="#8b5cf6"
                                fillOpacity={0.3}
                            />
                            <Tooltip
                                contentStyle={{
                                    background: "#0d0d20",
                                    border: "1px solid rgba(255,255,255,0.1)",
                                    borderRadius: 12,
                                    fontSize: 12,
                                }}
                            />
                        </RadarChart>
                    </ResponsiveContainer>
                </Card>
            </div>

            <Card>
                <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                    All Zones Density
                </h3>
                <div className="space-y-3">
                    {crowdData.map((d) => (
                        <div key={d.code} className="flex items-center gap-3">
                            <span className="text-xs text-nc-text-primary w-32 truncate">{d.zone}</span>
                            <div className="flex-1 h-2 bg-white/5 rounded-full overflow-hidden">
                                <div
                                    className="h-full rounded-full bg-gradient-to-r from-nc-crowd to-nc-crowd-dim transition-all duration-700"
                                    style={{ width: `${d.density}%` }}
                                />
                            </div>
                            <span className="text-xs text-nc-text-dim w-10 text-right">{d.density}%</span>
                        </div>
                    ))}
                </div>
            </Card>
        </div>
    );
}
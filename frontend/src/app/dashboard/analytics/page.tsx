"use client";

import { useMemo, useState, useCallback } from "react";
import {
    ComposedChart,
    Line,
    Area,
    Bar,
    XAxis,
    YAxis,
    CartesianGrid,
    Tooltip,
    Legend,
    ResponsiveContainer,
    ReferenceLine,
} from "recharts";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { StatCard } from "@/components/ui/StatCard";
import { TRAFFIC_STATS, ANALYTICS_PERIODS } from "@/lib/constants";
import { useZones } from "@/hooks/useZones";
import {
    BarChart3,
    TrendingUp,
    Calendar,
    ArrowUpRight,
    ArrowDownRight,
    Download,
} from "lucide-react";

// ── Generate deterministic mock history ──
function generateHistory(days: number) {
    const result = [];
    const now = new Date();
    for (let i = days - 1; i >= 0; i--) {
        const date = new Date(now);
        date.setDate(date.getDate() - i);
        const isWeekend = [0, 6].includes(date.getDay());
        const base = TRAFFIC_STATS.mean * (isWeekend ? 0.7 : 1.05);
        const noise = (Math.sin(i * 1.7) * 0.12 + Math.cos(i * 0.8) * 0.08) * base;
        result.push({
            date: date.toLocaleDateString("en-IN", { day: "numeric", month: "short" }),
            flow: Math.round(base + noise),
            pm25: Math.round(38 + Math.sin(i * 0.5) * 12 + (isWeekend ? -5 : 3)),
            incidents: Math.max(0, Math.round(2.5 + Math.sin(i * 2.1) * 2.2)),
            isWeekend,
        });
    }
    return result;
}

const WEEK_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

function generateWeekly() {
    return WEEK_DAYS.map((day, i) => ({
        day,
        traffic: Math.round(TRAFFIC_STATS.mean * (i < 5 ? 1.1 : 0.72) * (0.92 + (i % 3) * 0.04)),
        pollution: Math.round(38 + (i < 5 ? i * 2 : (6 - i) * 3)),
        incidents: [2, 3, 4, 5, 6, 2, 1][i],
    }));
}

export default function AnalyticsPage() {
    const [period, setPeriod] = useState<"7d" | "30d" | "90d">("30d");
    const { data: zones } = useZones();

    const currentPeriod = ANALYTICS_PERIODS.find((p) => p.value === period)!;
    const historyData = useMemo(() => generateHistory(currentPeriod.days), [period]);
    const weeklyData = useMemo(() => generateWeekly(), []);

    // Export chart as PNG (downloads the page)
    const handleExport = useCallback(() => {
        window.print();
    }, []);

    // Aggregate stats
    const avgFlow = Math.round(
        historyData.reduce((s, d) => s + d.flow, 0) / historyData.length
    );
    const avgPM25 = (
        historyData.reduce((s, d) => s + d.pm25, 0) / historyData.length
    ).toFixed(1);
    const totalIncidents = historyData.reduce((s, d) => s + d.incidents, 0);
    const peakFlow = Math.max(...historyData.map((d) => d.flow));

    return (
        <div className="space-y-6">
            {/* Header */}
            <div className="flex items-start justify-between">
                <div>
                    <h2 className="text-xl font-display font-bold text-nc-text-primary">
                        City Analytics
                    </h2>
                    <p className="text-sm text-nc-text-dim mt-0.5">
                        Historical trends · Cross-domain correlation · {currentPeriod.label} view
                    </p>
                </div>
                <button
                    onClick={handleExport}
                    className="flex items-center gap-2 px-3 py-2 rounded-nc border border-nc-border text-xs text-nc-text-secondary hover:text-nc-text-primary hover:border-white/20 transition-all"
                >
                    <Download className="w-3.5 h-3.5" />
                    Export PNG
                </button>
            </div>

            {/* Period selector */}
            <div className="flex gap-2">
                {ANALYTICS_PERIODS.map((p) => (
                    <button
                        key={p.value}
                        onClick={() => setPeriod(p.value as typeof period)}
                        className={`px-4 py-1.5 rounded-nc text-xs font-semibold transition-all border ${period === p.value
                            ? "bg-nc-blue/20 border-nc-blue text-nc-blue"
                            : "border-nc-border text-nc-text-secondary hover:border-white/20"
                            }`}
                    >
                        {p.label}
                    </button>
                ))}
            </div>

            {/* Summary stats */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                <StatCard
                    label="Avg Daily Flow"
                    value={avgFlow.toLocaleString()}
                    subtext="vehicles / hour"
                    icon={<TrendingUp className="w-4 h-4" />}
                    color="#00d4ff"
                    badge={
                        <Badge variant="success" size="sm">
                            <ArrowUpRight className="w-3 h-3" />
                            +4.2%
                        </Badge>
                    }
                />
                <StatCard
                    label="Total Incidents"
                    value={totalIncidents}
                    subtext={`in ${currentPeriod.label.toLowerCase()}`}
                    icon={<Calendar className="w-4 h-4" />}
                    color="#ef4444"
                    badge={
                        <Badge variant="success" size="sm">
                            <ArrowDownRight className="w-3 h-3" />
                            -12%
                        </Badge>
                    }
                />
                <StatCard
                    label="Avg PM2.5"
                    value={avgPM25}
                    subtext="µg/m³"
                    icon={<BarChart3 className="w-4 h-4" />}
                    color="#10b981"
                />
                <StatCard
                    label="Peak Flow"
                    value={peakFlow.toLocaleString()}
                    subtext="vehicles / hour"
                    icon={<TrendingUp className="w-4 h-4" />}
                    color="#f59e0b"
                />
            </div>

            {/* Main time-series chart */}
            <Card>
                <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                    Traffic Flow · {currentPeriod.label} Trend
                </h3>
                <ResponsiveContainer width="100%" height={300}>
                    <ComposedChart data={historyData}>
                        <defs>
                            <linearGradient id="flowGrad" x1="0" y1="0" x2="0" y2="1">
                                <stop offset="0%" stopColor="#00d4ff" stopOpacity={0.3} />
                                <stop offset="100%" stopColor="#00d4ff" stopOpacity={0} />
                            </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                        <XAxis
                            dataKey="date"
                            stroke="#475569"
                            fontSize={10}
                            tickLine={false}
                            interval={Math.floor(historyData.length / 8)}
                        />
                        <YAxis stroke="#475569" fontSize={10} tickLine={false} />
                        <Tooltip
                            contentStyle={{
                                background: "#0d0d20",
                                border: "1px solid rgba(255,255,255,0.1)",
                                borderRadius: 12,
                                fontSize: 12,
                            }}
                        />
                        <ReferenceLine
                            y={TRAFFIC_STATS.mean}
                            stroke="#475569"
                            strokeDasharray="4 4"
                            label={{ value: "Mean", fill: "#64748b", fontSize: 10 }}
                        />
                        <Area
                            type="monotone"
                            dataKey="flow"
                            stroke="#00d4ff"
                            strokeWidth={2}
                            fill="url(#flowGrad)"
                            name="Traffic Flow"
                        />
                    </ComposedChart>
                </ResponsiveContainer>
            </Card>

            {/* Cross-domain weekly chart */}
            <Card>
                <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                    Weekly Cross-Domain Pattern (avg per day of week)
                </h3>
                <ResponsiveContainer width="100%" height={280}>
                    <ComposedChart data={weeklyData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                        <XAxis dataKey="day" stroke="#475569" fontSize={11} tickLine={false} />
                        <YAxis yAxisId="left" stroke="#475569" fontSize={10} tickLine={false} />
                        <YAxis
                            yAxisId="right"
                            orientation="right"
                            stroke="#475569"
                            fontSize={10}
                            tickLine={false}
                        />
                        <Tooltip
                            contentStyle={{
                                background: "#0d0d20",
                                border: "1px solid rgba(255,255,255,0.1)",
                                borderRadius: 12,
                                fontSize: 12,
                            }}
                        />
                        <Legend wrapperStyle={{ fontSize: 11 }} />
                        <Bar
                            yAxisId="left"
                            dataKey="traffic"
                            fill="#f59e0b"
                            radius={[6, 6, 0, 0]}
                            name="Traffic Flow"
                        />
                        <Line
                            yAxisId="right"
                            type="monotone"
                            dataKey="pollution"
                            stroke="#10b981"
                            strokeWidth={2}
                            name="PM2.5 (µg/m³)"
                            dot={{ fill: "#10b981", r: 3 }}
                        />
                        <Line
                            yAxisId="right"
                            type="monotone"
                            dataKey="incidents"
                            stroke="#ef4444"
                            strokeWidth={2}
                            name="Incidents"
                            dot={{ fill: "#ef4444", r: 3 }}
                        />
                    </ComposedChart>
                </ResponsiveContainer>
            </Card>

            {/* Zone breakdown */}
            {zones && zones.zones.length > 0 && (
                <Card>
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                        Zone Activity Breakdown
                    </h3>
                    <div className="space-y-3">
                        {zones.zones.slice(0, 8).map((zone, i) => {
                            const pct = Math.round(65 + Math.sin(i * 1.4) * 25);
                            return (
                                <div key={zone.id} className="flex items-center gap-3">
                                    <p className="text-xs text-nc-text-secondary w-32 truncate">
                                        {zone.name}
                                    </p>
                                    <div className="flex-1 h-2 bg-white/5 rounded-full overflow-hidden">
                                        <div
                                            className="h-full rounded-full transition-all"
                                            style={{
                                                width: `${pct}%`,
                                                background: `hsl(${200 + i * 20}, 80%, 55%)`,
                                            }}
                                        />
                                    </div>
                                    <p className="text-xs font-mono text-nc-text-dim w-10 text-right">
                                        {pct}%
                                    </p>
                                </div>
                            );
                        })}
                    </div>
                </Card>
            )}
        </div>
    );
}
"use client";

import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { useZones } from "@/hooks/useZones";
import { useModelInfo } from "@/hooks/usePredictions";
import { useAlerts } from "@/hooks/useAlerts";
import { useIncidents } from "@/hooks/useIncidents";
import { useMounted } from "@/hooks/useMounted";
import {
    formatNumber,
    formatRelativeTime,
    zoneTypeColor,
    severityColor,
    incidentTypeLabel,
} from "@/lib/utils";
import {
    MapPin, Brain, Activity, AlertTriangle,
    TrendingUp, Zap, Clock, ChevronRight,
} from "lucide-react";
import Link from "next/link";
import { TRAFFIC_STATS } from "@/lib/constants";
import { Zone, Alert, Incident } from "@/types";

// ── Severity badge variant map ─────────────────────────────────
const severityVariant = (s: string) => {
    const map: Record<string, "success" | "warning" | "critical" | "info"> = {
        low: "success", medium: "warning", high: "critical", critical: "critical",
    };
    return map[s] ?? "info";
};

// ── Alert row ─────────────────────────────────────────────────
function AlertRow({ alert }: { alert: Alert }) {
    return (
        <div className="flex items-start gap-3 py-3 border-b border-white/[0.05] last:border-0 group">
            <span
                className="mt-1.5 w-1.5 h-1.5 rounded-full flex-shrink-0"
                style={{ background: severityColor(alert.severity) }}
            />
            <div className="flex-1 min-w-0">
                <p className="text-xs font-medium text-nc-text-primary truncate group-hover:text-nc-blue transition-colors">
                    {alert.title}
                </p>
                <p className="text-[10px] text-nc-text-dim mt-0.5">
                    {alert.alert_type.replace(/_/g, " ")} · {formatRelativeTime(alert.created_at)}
                </p>
            </div>
            <Badge variant={severityVariant(alert.severity)} size="sm">
                {alert.severity}
            </Badge>
        </div>
    );
}

// ── Incident row ──────────────────────────────────────────────
function IncidentRow({ incident }: { incident: Incident }) {
    const statusVariant: Record<string, "info" | "warning" | "success" | "default"> = {
        predicted: "info", confirmed: "warning", resolved: "success",
    };
    return (
        <div className="flex items-center gap-3 py-2.5 border-b border-white/[0.05] last:border-0">
            <div
                className="w-1 h-8 rounded-full flex-shrink-0"
                style={{
                    background: incident.severity >= 4 ? "#ef4444"
                        : incident.severity >= 3 ? "#f59e0b" : "#22c55e",
                }}
            />
            <div className="flex-1 min-w-0">
                <p className="text-xs font-medium text-nc-text-primary truncate">
                    {incidentTypeLabel(incident.incident_type)}
                </p>
                <p className="text-[10px] text-nc-text-dim mt-0.5">
                    {formatRelativeTime(incident.predicted_at)}
                </p>
            </div>
            <Badge variant={statusVariant[incident.status] ?? "default"} size="sm">
                {incident.status}
            </Badge>
        </div>
    );
}

// ── Zone chip ─────────────────────────────────────────────────
function ZoneChip({ zone }: { zone: Zone }) {
    const color = zoneTypeColor(zone.zone_type);
    return (
        <Link href={`/dashboard/traffic?zone=${zone.id}`}>
            <div className="nc-glass p-3 hover:border-white/15 transition-all cursor-pointer group">
                <div className="flex items-center gap-1.5 mb-1.5">
                    <span
                        className="w-1.5 h-1.5 rounded-full animate-pulse"
                        style={{ background: color }}
                    />
                    <span className="text-[10px] font-mono text-nc-text-dim">{zone.code}</span>
                </div>
                <p className="text-xs font-semibold text-nc-text-primary truncate group-hover:text-nc-blue transition-colors">
                    {zone.name}
                </p>
                <p className="text-[10px] text-nc-text-dim capitalize mt-0.5">
                    {zone.zone_type.replace("_", " ")}
                </p>
            </div>
        </Link>
    );
}

// ── Stat Card ─────────────────────────────────────────────────
function StatCard({
    label,
    value,
    unit,
    icon,
    color,
    subtext,
    badge,
    isLoading,
}: {
    label: string;
    value: string | number;
    unit?: string;
    icon: React.ReactNode;
    color: string;
    subtext?: string;
    badge: React.ReactNode;
    isLoading?: boolean;
}) {
    const displayValue = isLoading ? "—" : value;

    return (
        <Card className="relative overflow-hidden group hover:border-white/15 transition-all">
            <div
                className="absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-500"
                style={{
                    background: `radial-gradient(ellipse at top left, ${color}12, transparent 70%)`,
                }}
            />
            <div className="relative">
                <div className="flex items-start justify-between mb-3">
                    <div
                        className="w-9 h-9 rounded-nc flex items-center justify-center"
                        style={{
                            background: `${color}15`,
                            border: `1px solid ${color}30`,
                        }}
                    >
                        <div style={{ color: color }}>{icon}</div>
                    </div>
                    {badge}
                </div>
                <p className="text-2xl font-display font-bold nc-counter" style={{ color: color }}>
                    {displayValue}
                </p>
                <p className="text-xs text-nc-text-dim mt-0.5">{label}</p>
                {subtext && (
                    <p className="text-[10px] text-nc-text-dim mt-0.5 opacity-70">{subtext}</p>
                )}
            </div>
        </Card>
    );
}

// ── Main page ─────────────────────────────────────────────────
export default function DashboardPage() {
    const mounted = useMounted();
    const { data: zonesData, isLoading: zonesLoading } = useZones();
    const { data: modelInfo, isLoading: modelLoading } = useModelInfo();
    const { data: alertsData } = useAlerts({ is_resolved: false });
    const { data: incidentsData } = useIncidents({ status: "confirmed" });

    const zones = zonesData?.zones ?? [];
    const alerts = alertsData?.alerts ?? [];
    const incidents = incidentsData?.incidents ?? [];

    const activeAlerts = alertsData?.total ?? 0;
    const criticalAlerts = alerts.filter((a) => a.severity === "critical").length;

    // Prevent hydration mismatch: always show loading state until mounted
    const isReady = mounted;
    const showZonesLoading = !isReady || zonesLoading;
    const showModelLoading = !isReady || modelLoading;

    const stats = [
        {
            label: "Active Zones",
            value: zones.length,
            unit: "Bengaluru",
            icon: <MapPin className="w-4 h-4" />,
            color: "#00d4ff",
            subtext: "Real-time monitoring",
            badge: <Badge variant="info" size="sm" dot>Live</Badge>,
            isLoading: showZonesLoading,
        },
        {
            label: "Model Accuracy",
            value: modelInfo ? `${((modelInfo.test_r2 ?? 0) * 100).toFixed(1)}%` : "—",
            icon: <Brain className="w-4 h-4" />,
            color: "#8b5cf6",
            subtext: modelInfo?.model_name ?? "Loading…",
            badge: <Badge variant="purple" size="sm">XGBoost</Badge>,
            isLoading: showModelLoading,
        },
        {
            label: "Active Alerts",
            value: activeAlerts,
            icon: <Activity className="w-4 h-4" />,
            color: criticalAlerts > 0 ? "#ef4444" : "#f59e0b",
            subtext: `${criticalAlerts} critical`,
            badge: criticalAlerts > 0
                ? <Badge variant="critical" size="sm" dot>Critical</Badge>
                : <Badge variant="success" size="sm">Clear</Badge>,
            isLoading: !isReady,
        },
        {
            label: "Open Incidents",
            value: incidentsData?.total ?? 0,
            icon: <AlertTriangle className="w-4 h-4" />,
            color: "#ef4444",
            subtext: "Confirmed events",
            badge: <Badge variant="critical" size="sm">Real-time</Badge>,
            isLoading: !isReady,
        },
    ];

    return (
        <div className="space-y-6 animate-[fadeIn_0.4s_ease]">
            {/* ── Header ─────────────────────────────────────────── */}
            <div className="flex items-start justify-between">
                <div>
                    <h2 className="text-xl font-display font-bold text-nc-text-primary">
                        Bengaluru City Intelligence
                    </h2>
                    <p className="text-sm text-nc-text-dim mt-0.5">
                        Real-time urban monitoring · {isReady ? zones.length : "—"} zones ·{" "}
                        {modelInfo?.feature_count ?? 20} ML features
                    </p>
                </div>
                <div className="flex items-center gap-2">
                    {criticalAlerts > 0 && (
                        <Badge variant="critical" dot>
                            {criticalAlerts} Critical Alert{criticalAlerts > 1 ? "s" : ""}
                        </Badge>
                    )}
                    <Badge variant="success" dot>Systems Nominal</Badge>
                </div>
            </div>

            {/* ── KPI strip ──────────────────────────────────────── */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                {stats.map((stat) => (
                    <StatCard key={stat.label} {...stat} />
                ))}
            </div>

            {/* ── Main content grid ──────────────────────────────── */}
            <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">

                {/* ── Zone grid (2/3) ──────────────────────────────── */}
                <div className="xl:col-span-2 space-y-4">
                    <div className="flex items-center justify-between">
                        <h3 className="text-sm font-semibold text-nc-text-secondary uppercase tracking-widest">
                            Bengaluru Zones
                        </h3>
                        <Link
                            href="/dashboard/traffic"
                            className="flex items-center gap-1 text-xs text-nc-blue hover:text-nc-blue/80 transition-colors"
                        >
                            View traffic <ChevronRight className="w-3 h-3" />
                        </Link>
                    </div>
                    {showZonesLoading ? (
                        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
                            {[...Array(10)].map((_, i) => (
                                <Card key={i} padding="sm">
                                    <div className="nc-skeleton h-4 w-20 rounded mb-2" />
                                    <div className="nc-skeleton h-3 w-14 rounded" />
                                </Card>
                            ))}
                        </div>
                    ) : (
                        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
                            {zones.map((zone) => (
                                <ZoneChip key={zone.id} zone={zone} />
                            ))}
                        </div>
                    )}

                    {/* Traffic stats summary */}
                    <Card className="mt-4">
                        <div className="flex items-center justify-between mb-4">
                            <h3 className="text-sm font-semibold text-nc-text-secondary uppercase tracking-widest">
                                Traffic Baseline — Bengaluru
                            </h3>
                            <Badge variant="info" size="sm">Historical</Badge>
                        </div>
                        <div className="grid grid-cols-3 gap-4">
                            {[
                                { label: "Mean Flow", value: formatNumber(TRAFFIC_STATS.mean), color: "#00d4ff", icon: <TrendingUp className="w-3.5 h-3.5" /> },
                                { label: "Peak Flow", value: formatNumber(TRAFFIC_STATS.max), color: "#ef4444", icon: <Zap className="w-3.5 h-3.5" /> },
                                { label: "Unit", value: "veh/hr", color: "#f59e0b", icon: <Clock className="w-3.5 h-3.5" /> },
                            ].map((item) => (
                                <div key={item.label} className="text-center">
                                    <div
                                        className="w-8 h-8 rounded-nc mx-auto mb-2 flex items-center justify-center"
                                        style={{ background: `${item.color}15`, border: `1px solid ${item.color}30` }}
                                    >
                                        <div style={{ color: item.color }}>{item.icon}</div>
                                    </div>
                                    <p className="text-lg font-bold nc-counter" style={{ color: item.color }}>
                                        {item.value}
                                    </p>
                                    <p className="text-[10px] text-nc-text-dim mt-0.5">{item.label}</p>
                                </div>
                            ))}
                        </div>
                    </Card>
                </div>

                {/* ── Right panel (1/3): alerts + incidents ─────────── */}
                <div className="space-y-4">
                    {/* Alerts */}
                    <Card className="overflow-hidden">
                        <div className="flex items-center justify-between mb-3">
                            <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest">
                                Recent Alerts
                            </h3>
                            <Link href="/dashboard/alerts">
                                <span className="text-xs text-nc-blue hover:text-nc-blue/80 transition-colors flex items-center gap-1">
                                    All <ChevronRight className="w-3 h-3" />
                                </span>
                            </Link>
                        </div>
                        {!isReady || alerts.length === 0 ? (
                            <div className="text-center py-8">
                                <div className="w-10 h-10 rounded-full bg-nc-success/10 border border-nc-success/20 flex items-center justify-center mx-auto mb-3">
                                    <Activity className="w-5 h-5 text-nc-success" />
                                </div>
                                <p className="text-xs text-nc-text-dim">No active alerts</p>
                                <p className="text-[10px] text-nc-text-dim mt-1">All systems nominal</p>
                            </div>
                        ) : (
                            <div>
                                {alerts.slice(0, 6).map((alert) => (
                                    <AlertRow key={alert.alert_id} alert={alert} />
                                ))}
                            </div>
                        )}
                    </Card>

                    {/* Incidents */}
                    <Card>
                        <div className="flex items-center justify-between mb-3">
                            <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest">
                                Active Incidents
                            </h3>
                            <Link href="/dashboard/incidents">
                                <span className="text-xs text-nc-blue hover:text-nc-blue/80 transition-colors flex items-center gap-1">
                                    All <ChevronRight className="w-3 h-3" />
                                </span>
                            </Link>
                        </div>
                        {!isReady || incidents.length === 0 ? (
                            <div className="text-center py-6">
                                <p className="text-xs text-nc-text-dim">No confirmed incidents</p>
                            </div>
                        ) : (
                            <div>
                                {incidents.slice(0, 5).map((inc) => (
                                    <IncidentRow key={inc.id} incident={inc} />
                                ))}
                            </div>
                        )}
                    </Card>
                </div>
            </div>
        </div>
    );
}
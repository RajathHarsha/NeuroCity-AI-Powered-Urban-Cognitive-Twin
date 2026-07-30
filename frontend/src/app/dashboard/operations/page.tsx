"use client";

import { useState, useEffect } from "react";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { useIncidents } from "@/hooks/useIncidents";
import { useAlerts } from "@/hooks/useAlerts";
import { api } from "@/lib/api";
import { formatRelativeTime, incidentTypeLabel } from "@/lib/utils";
import {
    Radio, Truck, AlertTriangle, CheckCircle2,
    Clock, Activity, Zap
} from "lucide-react";

// Simulated resource availability — wire to your backend later
const RESOURCES = [
    { id: "R1", type: "Ambulance", status: "available", zone: "Whitefield" },
    { id: "R2", type: "Fire Truck", status: "dispatched", zone: "Koramangala" },
    { id: "R3", type: "Police", status: "available", zone: "Indiranagar" },
    { id: "R4", type: "Police", status: "on-scene", zone: "MG Road" },
];

export default function OperationsPage() {
    const { data: incidentData } = useIncidents({ page_size: 20 });
    const { data: alertData } = useAlerts({ is_resolved: false, limit: 10 });
    const [log, setLog] = useState<Array<{ time: string; msg: string; type: string }>>([]);
    const [tick, setTick] = useState(0);

    // Live clock
    useEffect(() => {
        const t = setInterval(() => setTick(n => n + 1), 1000);
        return () => clearInterval(t);
    }, []);

    const addLog = (msg: string, type = "action") => {
        setLog(prev => [
            { time: new Date().toLocaleTimeString("en-IN"), msg, type },
            ...prev.slice(0, 49)
        ]);
    };

    const handleDispatch = (incidentId: string, resource: string) => {
        addLog(`Dispatched ${resource} to incident ${incidentId.slice(0, 8)}`, "dispatch");
    };

    const handleResolve = async (incidentId: string) => {
        try {
            await api.incidents.update(incidentId, { status: "resolved", operator_notes: "Resolved via Operations Center" });
            addLog(`Incident ${incidentId.slice(0, 8)} marked as resolved`, "resolve");
        } catch {
            addLog(`Failed to resolve ${incidentId.slice(0, 8)}`, "error");
        }
    };

    const incidents = incidentData?.incidents ?? [];
    const alerts = alertData?.alerts ?? [];
    const criticalCount = incidents.filter((i: any) => i.severity >= 4).length;
    const now = new Date().toLocaleTimeString("en-IN", { hour12: false });

    return (
        <div className="space-y-6">
            {/* Header row */}
            <div className="flex items-center justify-between">
                <div>
                    <h2 className="text-xl font-display font-bold text-nc-text-primary flex items-center gap-2">
                        <Radio className="w-5 h-5 text-nc-critical" /> Operations Center
                    </h2>
                    <p className="text-sm text-nc-text-dim mt-0.5">Live city intelligence & dispatch</p>
                </div>
                <div className="flex items-center gap-3">
                    <Badge variant="critical" dot>{criticalCount} Critical</Badge>
                    <span className="font-mono text-xs text-nc-text-dim nc-glass rounded px-3 py-1.5">
                        🕐 {now}
                    </span>
                </div>
            </div>

            {/* Stat row */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                {[
                    { label: "Active Incidents", value: incidents.filter((i: any) => i.status !== "resolved").length, icon: AlertTriangle, color: "text-nc-critical" },
                    { label: "Unresolved Alerts", value: alerts.length, icon: Zap, color: "text-nc-warning" },
                    { label: "Resources Available", value: RESOURCES.filter(r => r.status === "available").length, icon: Truck, color: "text-nc-success" },
                    { label: "Actions Logged", value: log.length, icon: Activity, color: "text-nc-blue" },
                ].map(({ label, value, icon: Icon, color }) => (
                    <Card key={label}>
                        <Icon className={`w-4 h-4 ${color} mb-2`} />
                        <p className="text-2xl font-bold text-nc-text-primary">{value}</p>
                        <p className="text-xs text-nc-text-dim mt-0.5">{label}</p>
                    </Card>
                ))}
            </div>

            {/* Triage + Log layout */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

                {/* Left: triage panel */}
                <div className="lg:col-span-2 space-y-4">
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest">
                        Live Incident Triage — Sorted by Severity
                    </h3>
                    {incidents.length === 0 ? (
                        <Card><p className="text-sm text-nc-text-dim text-center py-8">No active incidents</p></Card>
                    ) : (
                        [...incidents]
                            .filter((i: any) => i.status !== "resolved")
                            .sort((a: any, b: any) => b.severity - a.severity)
                            .map((incident: any) => (
                                <div
                                    key={incident.id}
                                    className={`nc-glass rounded-nc p-4 border-l-4 ${incident.severity >= 4 ? "border-nc-critical" :
                                            incident.severity >= 3 ? "border-nc-warning" : "border-nc-info"
                                        }`}
                                >
                                    <div className="flex items-start justify-between gap-4">
                                        <div>
                                            <div className="flex items-center gap-2 flex-wrap">
                                                <span className="text-sm font-semibold text-nc-text-primary">
                                                    {incidentTypeLabel(incident.incident_type)}
                                                </span>
                                                <Badge variant={incident.severity >= 4 ? "critical" : incident.severity >= 3 ? "warning" : "info"} size="sm">
                                                    Sev {incident.severity}
                                                </Badge>
                                                <Badge size="sm">{incident.status}</Badge>
                                            </div>
                                            <p className="text-xs text-nc-text-dim mt-1">
                                                {incident.description ?? "No description"}
                                            </p>
                                            <div className="flex items-center gap-3 mt-2 text-[10px] text-nc-text-dim">
                                                <span><Clock className="w-3 h-3 inline mr-1" />{formatRelativeTime(incident.predicted_at)}</span>
                                                {incident.ml_confidence && (
                                                    <span>{(incident.ml_confidence * 100).toFixed(0)}% confidence</span>
                                                )}
                                            </div>
                                        </div>
                                        <div className="flex flex-col gap-2 flex-shrink-0">
                                            <button
                                                onClick={() => handleDispatch(incident.id, "Nearest Unit")}
                                                className="text-xs px-3 py-1.5 rounded-nc bg-nc-blue/15 border border-nc-blue/30 text-nc-blue hover:bg-nc-blue/25 transition-colors"
                                            >
                                                <Truck className="w-3 h-3 inline mr-1" /> Dispatch
                                            </button>
                                            <button
                                                onClick={() => handleResolve(incident.id)}
                                                className="text-xs px-3 py-1.5 rounded-nc bg-nc-success/10 border border-nc-success/20 text-nc-success hover:bg-nc-success/20 transition-colors"
                                            >
                                                <CheckCircle2 className="w-3 h-3 inline mr-1" /> Resolve
                                            </button>
                                        </div>
                                    </div>
                                </div>
                            ))
                    )}
                </div>

                {/* Right: action log + resources */}
                <div className="space-y-4">
                    {/* Resource status */}
                    <Card>
                        <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-3">
                            Resources
                        </h3>
                        {RESOURCES.map(r => (
                            <div key={r.id} className="flex items-center justify-between text-xs py-2 border-b border-white/5 last:border-0">
                                <span className="text-nc-text-primary font-medium">{r.type} · {r.zone}</span>
                                <Badge
                                    variant={r.status === "available" ? "success" : r.status === "dispatched" ? "warning" : "info"}
                                    size="sm"
                                >{r.status}</Badge>
                            </div>
                        ))}
                    </Card>

                    {/* Operator action log */}
                    <Card>
                        <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-3">
                            Action Log
                        </h3>
                        {log.length === 0 ? (
                            <p className="text-xs text-nc-text-dim">No actions yet this session</p>
                        ) : (
                            <div className="space-y-2 max-h-64 overflow-y-auto">
                                {log.map((entry, i) => (
                                    <div key={i} className="flex gap-2 text-[11px]">
                                        <span className="text-nc-text-dim font-mono flex-shrink-0">{entry.time}</span>
                                        <span className={
                                            entry.type === "dispatch" ? "text-nc-blue" :
                                                entry.type === "resolve" ? "text-nc-success" :
                                                    entry.type === "error" ? "text-nc-critical" :
                                                        "text-nc-text-secondary"
                                        }>{entry.msg}</span>
                                    </div>
                                ))}
                            </div>
                        )}
                    </Card>
                </div>
            </div>
        </div>
    );
}
"use client";

import { useMemo, useState, useCallback } from "react";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Select } from "@/components/ui/Select";
import { useMergedIncidents } from "@/hooks/useIncidents";
import { incidentTypeLabel, incidentTypeColor, formatRelativeTime, formatDateTime } from "@/lib/utils";
import { SEVERITY_CONFIG } from "@/lib/constants";
import { IncidentType } from "@/types";
import { AlertTriangle, MapPin, Clock, Radio } from "lucide-react";

const STATUS_OPTIONS = [
    { value: "", label: "All Statuses" },
    { value: "predicted", label: "Predicted" },
    { value: "confirmed", label: "Confirmed" },
    { value: "resolved", label: "Resolved" },
    { value: "false_alarm", label: "False Alarm" },
];

const statusVariant: Record<string, "info" | "warning" | "success" | "default"> = {
    predicted: "info",
    confirmed: "warning",
    resolved: "success",
    false_alarm: "default",
};

export default function IncidentsPage() {
    const [statusFilter, setStatusFilter] = useState("");
    const { data, isLoading } = useMergedIncidents();

    const dbIncidents = data?.db_incidents ?? [];
    const liveIncidents = data?.live_incidents ?? [];

    // Set of live TomTom incident ids for fast "is live" lookups.
    const liveIds = useMemo(
        () => new Set(liveIncidents.map((li) => li.id)),
        [liveIncidents]
    );

    // Unified list: DB incidents + live TomTom incidents (deduped).
    // Sorted by severity descending. Computed once per data change.
    const allIncidents = useMemo(() => {
        const dbIds = new Set(dbIncidents.map((d) => d.id));
        const merged = [
            ...dbIncidents,
            ...liveIncidents.filter((li) => !dbIds.has(li.id)),
        ];
        return merged.sort((a, b) => (b.severity ?? 0) - (a.severity ?? 0));
    }, [dbIncidents, liveIncidents]);

    // Client-side filter — does NOT re-fetch when the dropdown changes.
    const visibleIncidents = useMemo(() => {
        if (!statusFilter) return allIncidents;
        return allIncidents.filter((i) => i.status === statusFilter);
    }, [allIncidents, statusFilter]);

    // Stat cards come straight from the API `counts` (DB incidents).
    const statusCounts = data?.counts ?? { predicted: 0, confirmed: 0, resolved: 0 };

    const onFilterChange = useCallback(
        (e: React.ChangeEvent<HTMLSelectElement>) => setStatusFilter(e.target.value),
        []
    );

    return (
        <div className="space-y-6">
            <div className="flex items-start justify-between flex-wrap gap-3">
                <div>
                    <h2 className="text-xl font-display font-bold text-nc-text-primary">
                        Incident Management
                    </h2>
                    <p className="text-sm text-nc-text-dim mt-0.5">
                        {allIncidents.length} total incidents tracked
                        {liveIncidents.length > 0 && (
                            <span className="ml-2 inline-flex items-center gap-1 text-nc-success">
                                <Radio className="w-3 h-3" />
                                {liveIncidents.length} live
                            </span>
                        )}
                    </p>
                </div>
                <div className="w-48">
                    <Select
                        options={STATUS_OPTIONS}
                        value={statusFilter}
                        onChange={onFilterChange}
                    />
                </div>
            </div>

            <div className="grid grid-cols-3 gap-4">
                <Card className="text-center">
                    <p className="text-2xl font-bold text-nc-blue">{statusCounts.predicted}</p>
                    <p className="text-xs text-nc-text-dim mt-1">Predicted</p>
                </Card>
                <Card className="text-center">
                    <p className="text-2xl font-bold text-nc-warning">{statusCounts.confirmed}</p>
                    <p className="text-xs text-nc-text-dim mt-1">Confirmed</p>
                </Card>
                <Card className="text-center">
                    <p className="text-2xl font-bold text-nc-success">{statusCounts.resolved}</p>
                    <p className="text-xs text-nc-text-dim mt-1">Resolved</p>
                </Card>
            </div>

            <Card>
                <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                    Incident Feed
                </h3>

                {isLoading ? (
                    <div className="space-y-3">
                        {[...Array(4)].map((_, i) => (
                            <div key={i} className="nc-skeleton h-16 rounded-nc" />
                        ))}
                    </div>
                ) : visibleIncidents.length === 0 ? (
                    <div className="text-center py-12">
                        <div className="w-12 h-12 rounded-full bg-nc-success/10 border border-nc-success/20 flex items-center justify-center mx-auto mb-3">
                            <AlertTriangle className="w-6 h-6 text-nc-success" />
                        </div>
                        <p className="text-sm text-nc-text-secondary">No incidents found</p>
                        <p className="text-xs text-nc-text-dim mt-1">
                            {statusFilter ? "Try a different filter" : "All clear across the city"}
                        </p>
                    </div>
                ) : (
                    <div className="space-y-2">
                        {visibleIncidents.map((incident) => {
                            const isLive = liveIds.has(incident.id);
                            const sev = SEVERITY_CONFIG[incident.severity as keyof typeof SEVERITY_CONFIG];
                            const incidentType = (incident.incident_type ?? "accident") as IncidentType;
                            const zoneId = (incident as { zone_id?: string | null }).zone_id ?? null;
                            const timeStamp =
                                (incident as { predicted_at?: string | null }).predicted_at ??
                                (incident as { start_time?: string | null }).start_time ??
                                null;
                            return (
                                <div
                                    key={incident.id}
                                    className="flex items-start gap-3 p-3.5 rounded-nc nc-glass hover:border-white/15 transition-all"
                                >
                                    <div
                                        className="w-1.5 self-stretch rounded-full flex-shrink-0"
                                        style={{ background: incidentTypeColor(incidentType) }}
                                    />
                                    <div className="flex-1 min-w-0">
                                        <div className="flex items-center gap-2 mb-1 flex-wrap">
                                            <p className="text-sm font-semibold text-nc-text-primary">
                                                {incidentTypeLabel(incidentType)}
                                            </p>
                                            <Badge variant={statusVariant[incident.status] ?? "default"} size="sm">
                                                {incident.status?.replace("_", " ") ?? "unknown"}
                                            </Badge>
                                            {isLive && (
                                                <Badge variant="success" size="sm">
                                                    <Radio className="w-3 h-3" /> Live
                                                </Badge>
                                            )}
                                            <Badge
                                                variant={
                                                    incident.severity >= 4
                                                        ? "critical"
                                                        : incident.severity >= 3
                                                            ? "warning"
                                                            : "success"
                                                }
                                                size="sm"
                                            >
                                                {sev?.label ?? `Level ${incident.severity}`}
                                            </Badge>
                                        </div>
                                        {incident.description && (
                                            <p className="text-xs text-nc-text-secondary mb-1.5">
                                                {incident.description}
                                            </p>
                                        )}
                                        <div className="flex items-center gap-3 text-[10px] text-nc-text-dim">
                                            {timeStamp && (
                                                <span className="flex items-center gap-1">
                                                    <Clock className="w-3 h-3" />
                                                    {formatRelativeTime(timeStamp)}
                                                </span>
                                            )}
                                            {zoneId && (
                                                <span className="flex items-center gap-1">
                                                    <MapPin className="w-3 h-3" />
                                                    {zoneId}
                                                </span>
                                            )}
                                            {timeStamp && <span>{formatDateTime(timeStamp)}</span>}
                                        </div>
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                )}
            </Card>
        </div>
    );
}
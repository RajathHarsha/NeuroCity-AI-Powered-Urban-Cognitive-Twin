"use client";

import { useState } from "react";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { useAlerts, useAcknowledgeAlert } from "@/hooks/useAlerts";
import { severityColor, formatRelativeTime } from "@/lib/utils";
import { Alert, AlertSeverity } from "@/types";
import { Bell, CheckCircle2, Check } from "lucide-react";

const SEVERITY_OPTIONS = [
    { value: "", label: "All Severities" },
    { value: "low", label: "Low" },
    { value: "medium", label: "Medium" },
    { value: "high", label: "High" },
    { value: "critical", label: "Critical" },
];

export default function AlertsPage() {
    const [severityFilter, setSeverityFilter] = useState("");
    const { data, isLoading } = useAlerts({
        severity: severityFilter || undefined,
        is_resolved: false,
    });
    const acknowledge = useAcknowledgeAlert();

    const alerts = data?.alerts ?? [];

    const severityVariant: Record<AlertSeverity, "success" | "warning" | "critical"> = {
        low: "success",
        medium: "warning",
        high: "critical",
        critical: "critical",
    };

    const counts = {
        critical: alerts.filter((a: Alert) => a.severity === "critical").length,
        high: alerts.filter((a: Alert) => a.severity === "high").length,
        medium: alerts.filter((a: Alert) => a.severity === "medium").length,
        low: alerts.filter((a: Alert) => a.severity === "low").length,
    };

    return (
        <div className="space-y-6">
            <div className="flex items-start justify-between flex-wrap gap-3">
                <div>
                    <h2 className="text-xl font-display font-bold text-nc-text-primary">
                        System Alerts
                    </h2>
                    <p className="text-sm text-nc-text-dim mt-0.5">
                        {data?.total ?? 0} active alerts requiring attention
                    </p>
                </div>
                <div className="w-48">
                    <Select
                        options={SEVERITY_OPTIONS}
                        value={severityFilter}
                        onChange={(e) => setSeverityFilter(e.target.value)}
                    />
                </div>
            </div>

            <div className="grid grid-cols-4 gap-4">
                {(["critical", "high", "medium", "low"] as const).map((sev) => (
                    <Card key={sev} className="text-center">
                        <p className="text-2xl font-bold" style={{ color: severityColor(sev) }}>
                            {counts[sev]}
                        </p>
                        <p className="text-xs text-nc-text-dim mt-1 capitalize">{sev}</p>
                    </Card>
                ))}
            </div>

            <Card>
                <div className="flex items-center gap-2 mb-4">
                    <Bell className="w-4 h-4 text-nc-text-secondary" />
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest">
                        Alert Feed
                    </h3>
                    <Badge variant="info" size="sm" dot className="ml-auto">
                        Auto-refresh 15s
                    </Badge>
                </div>

                {isLoading ? (
                    <div className="space-y-3">
                        {[...Array(4)].map((_, i) => (
                            <div key={i} className="nc-skeleton h-16 rounded-nc" />
                        ))}
                    </div>
                ) : alerts.length === 0 ? (
                    <div className="text-center py-12">
                        <div className="w-12 h-12 rounded-full bg-nc-success/10 border border-nc-success/20 flex items-center justify-center mx-auto mb-3">
                            <CheckCircle2 className="w-6 h-6 text-nc-success" />
                        </div>
                        <p className="text-sm text-nc-text-secondary">No active alerts</p>
                        <p className="text-xs text-nc-text-dim mt-1">All systems nominal</p>
                    </div>
                ) : (
                    <div className="space-y-2">
                        {alerts.map((alert) => (
                            <div
                                key={alert.alert_id}
                                className="flex items-start gap-3 p-3.5 rounded-nc nc-glass hover:border-white/15 transition-all"
                            >
                                <div
                                    className="w-1.5 self-stretch rounded-full flex-shrink-0"
                                    style={{ background: severityColor(alert.severity) }}
                                />
                                <div className="flex-1 min-w-0">
                                    <div className="flex items-center gap-2 mb-1 flex-wrap">
                                        <p className="text-sm font-semibold text-nc-text-primary">
                                            {alert.title}
                                        </p>
                                        <Badge variant={severityVariant[alert.severity]} size="sm">
                                            {alert.severity}
                                        </Badge>
                                    </div>
                                    <p className="text-xs text-nc-text-secondary mb-2">{alert.message}</p>
                                    {alert.recommended_actions.length > 0 && (
                                        <ul className="text-[10px] text-nc-text-dim space-y-0.5 mb-2">
                                            {alert.recommended_actions.map((action, i) => (
                                                <li key={i}>• {action}</li>
                                            ))}
                                        </ul>
                                    )}
                                    <p className="text-[10px] text-nc-text-dim">
                                        {alert.alert_type.replace(/_/g, " ")} ·{" "}
                                        {formatRelativeTime(alert.created_at)}
                                    </p>
                                </div>
                                {!alert.is_acknowledged && (
                                    <Button
                                        variant="secondary"
                                        size="sm"
                                        onClick={() =>
                                            acknowledge.mutate({
                                                alertId: alert.alert_id,
                                                acknowledgedBy: "operator",
                                            })
                                        }
                                        isLoading={acknowledge.isPending}
                                    >
                                        <Check className="w-3.5 h-3.5" />
                                    </Button>
                                )}
                                {alert.is_acknowledged && (
                                    <Badge variant="success" size="sm">Acked</Badge>
                                )}
                            </div>
                        ))}
                    </div>
                )}
            </Card>
        </div>
    );
}
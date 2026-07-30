"use client";

import { useState } from "react";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Button } from "@/components/ui/Button";
import { useSimulations, useCreateSimulation } from "@/hooks/useSimulations";
import { formatDateTime, formatRelativeTime } from "@/lib/utils";
import { FlaskConical, Play, FileText, Clock, CheckCircle2, XCircle } from "lucide-react";

const EVENT_TYPES = [
    { value: "road_closure", label: "Road Closure" },
    { value: "festival", label: "Festival" },
    { value: "protest", label: "Protest" },
    { value: "sports_event", label: "Sports Event" },
    { value: "construction", label: "Construction" },
    { value: "monsoon", label: "Monsoon Flooding" },
];

export default function SimulationsPage() {
    const { data: simsData, isLoading } = useSimulations();
    const createSim = useCreateSimulation();

    const [name, setName] = useState("");
    const [eventType, setEventType] = useState("road_closure");
    const [duration, setDuration] = useState("2");

    const simulations = simsData?.simulations ?? [];

    const handleRun = () => {
        if (!name.trim()) return;
        createSim.mutate({
            name,
            description: `${EVENT_TYPES.find((e) => e.value === eventType)?.label} scenario`,
            scenario_json: {
                event_type: eventType,
                affected_zones: ["ZONE_01", "ZONE_02"],
                duration_hours: parseInt(duration, 10),
            },
        });
    };

    const statusConfig: Record<string, { icon: React.ReactNode; variant: "success" | "warning" | "critical" | "info" }> = {
        completed: { icon: <CheckCircle2 className="w-3.5 h-3.5" />, variant: "success" },
        running: { icon: <Clock className="w-3.5 h-3.5 animate-spin" />, variant: "warning" },
        pending: { icon: <Clock className="w-3.5 h-3.5" />, variant: "info" },
        failed: { icon: <XCircle className="w-3.5 h-3.5" />, variant: "critical" },
    };

    return (
        <div className="space-y-6">
            <div>
                <h2 className="text-xl font-display font-bold text-nc-text-primary">
                    Simulation Lab
                </h2>
                <p className="text-sm text-nc-text-dim mt-0.5">
                    Run what-if scenarios and forecast city-wide impact
                </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Scenario builder */}
                <Card className="lg:col-span-1">
                    <div className="flex items-center gap-2 mb-4">
                        <FlaskConical className="w-4 h-4 text-nc-simulation" />
                        <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest">
                            Scenario Builder
                        </h3>
                    </div>
                    <div className="space-y-4">
                        <Input
                            label="Simulation Name"
                            placeholder="e.g. MG Road Marathon Closure"
                            value={name}
                            onChange={(e) => setName(e.target.value)}
                        />
                        <Select
                            label="Event Type"
                            options={EVENT_TYPES}
                            value={eventType}
                            onChange={(e) => setEventType(e.target.value)}
                        />
                        <Select
                            label="Duration"
                            options={[
                                { value: "1", label: "1 hour" },
                                { value: "2", label: "2 hours" },
                                { value: "4", label: "4 hours" },
                                { value: "8", label: "8 hours" },
                            ]}
                            value={duration}
                            onChange={(e) => setDuration(e.target.value)}
                        />
                        <Button
                            onClick={handleRun}
                            isLoading={createSim.isPending}
                            disabled={!name.trim()}
                            className="w-full"
                            variant="primary"
                        >
                            <Play className="w-4 h-4" />
                            Run Simulation
                        </Button>
                    </div>
                </Card>

                {/* Latest result */}
                <Card className="lg:col-span-2">
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                        Simulation Result
                    </h3>
                    {createSim.isPending ? (
                        <div className="flex items-center justify-center h-48">
                            <div className="text-center">
                                <div className="w-10 h-10 border-2 border-nc-simulation/30 border-t-nc-simulation rounded-full animate-spin mx-auto mb-3" />
                                <p className="text-xs text-nc-text-dim">Running scenario simulation…</p>
                            </div>
                        </div>
                    ) : createSim.data ? (
                        <div className="space-y-4">
                            <div className="flex items-center gap-2">
                                <h4 className="text-lg font-semibold text-nc-text-primary">
                                    {createSim.data.name}
                                </h4>
                                <Badge variant="success" size="sm">{createSim.data.status}</Badge>
                            </div>

                            {createSim.data.result_json && (
                                <div className="grid grid-cols-2 gap-3">
                                    <div className="nc-glass rounded-nc p-3">
                                        <p className="text-[10px] text-nc-text-dim">Congestion Increase</p>
                                        <p className="text-xl font-bold text-nc-critical">
                                            +{createSim.data.result_json.estimated_congestion_increase_pct}%
                                        </p>
                                    </div>
                                    <div className="nc-glass rounded-nc p-3">
                                        <p className="text-[10px] text-nc-text-dim">Additional Vehicles</p>
                                        <p className="text-xl font-bold text-nc-traffic">
                                            {createSim.data.result_json.estimated_additional_vehicles}
                                        </p>
                                    </div>
                                </div>
                            )}

                            {createSim.data.llm_narrative && (
                                <div className="nc-glass rounded-nc p-4 border border-nc-blue/20">
                                    <div className="flex items-center gap-2 mb-2">
                                        <FileText className="w-3.5 h-3.5 text-nc-blue" />
                                        <p className="text-[10px] font-semibold text-nc-blue uppercase tracking-wider">
                                            AI Recommendation
                                        </p>
                                    </div>
                                    <p className="text-sm text-nc-text-secondary leading-relaxed">
                                        {createSim.data.llm_narrative}
                                    </p>
                                </div>
                            )}
                        </div>
                    ) : (
                        <div className="flex items-center justify-center h-48 text-center">
                            <div>
                                <FlaskConical className="w-8 h-8 text-nc-text-dim mx-auto mb-3" />
                                <p className="text-sm text-nc-text-secondary">No simulation run yet</p>
                                <p className="text-xs text-nc-text-dim mt-1">
                                    Build a scenario and click Run Simulation
                                </p>
                            </div>
                        </div>
                    )}
                </Card>
            </div>

            <Card>
                <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                    Simulation History
                </h3>
                {isLoading ? (
                    <div className="space-y-2">
                        {[...Array(3)].map((_, i) => (
                            <div key={i} className="nc-skeleton h-12 rounded-nc" />
                        ))}
                    </div>
                ) : simulations.length === 0 ? (
                    <p className="text-xs text-nc-text-dim text-center py-8">
                        No simulations have been run yet
                    </p>
                ) : (
                    <div className="space-y-2">
                        {simulations.map((sim) => {
                            const cfg = statusConfig[sim.status] ?? statusConfig.pending;
                            return (
                                <div
                                    key={sim.id}
                                    className="flex items-center gap-3 p-3 rounded-nc hover:bg-white/5 transition-colors border border-transparent hover:border-nc-border"
                                >
                                    <div style={{ color: "currentColor" }}>{cfg.icon}</div>
                                    <div className="flex-1 min-w-0">
                                        <p className="text-sm font-medium text-nc-text-primary truncate">
                                            {sim.name}
                                        </p>
                                        <p className="text-[10px] text-nc-text-dim">
                                            {formatRelativeTime(sim.created_at)} · {formatDateTime(sim.created_at)}
                                        </p>
                                    </div>
                                    <Badge variant={cfg.variant} size="sm">
                                        {sim.status}
                                    </Badge>
                                </div>
                            );
                        })}
                    </div>
                )}
            </Card>
        </div>
    );
}
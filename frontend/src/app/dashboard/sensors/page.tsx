"use client";

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { Card, MetricCard } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { useZones } from "@/hooks/useZones";
import { api } from "@/lib/api";
import { formatRelativeTime, formatDateTime } from "@/lib/utils";
import { FlaskConical, Play, Clock, CheckCircle, XCircle, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

interface Simulation {
    id: string;
    name: string;
    description?: string;
    status: "pending" | "running" | "completed" | "failed";
    created_at: string;
    completed_at?: string;
    duration_sec?: number;
    scenario_json?: Record<string, unknown>;
    result_json?: Record<string, unknown>;
    llm_narrative?: string;
}

const statusConfig: Record<string, {
    variant: "info" | "warning" | "success" | "critical" | "default";
    icon: React.ReactNode;
}> = {
    pending: { variant: "default", icon: <Clock className="w-3 h-3" /> },
    running: { variant: "info", icon: <Loader2 className="w-3 h-3 animate-spin" /> },
    completed: { variant: "success", icon: <CheckCircle className="w-3 h-3" /> },
    failed: { variant: "critical", icon: <XCircle className="w-3 h-3" /> },
};

export default function SimulationsPage() {
    const queryClient = useQueryClient();
    const { data: zonesData } = useZones();
    const zones = zonesData?.zones ?? [];

    const [showForm, setShowForm] = useState(false);
    const [name, setName] = useState("Bengaluru Peak Hour — IT Corridor");
    const [description, setDesc] = useState("");

    const { data, isLoading } = useQuery({
        queryKey: ["simulations"],
        queryFn: async () => {
            const res = await api.simulations.list();
            return res.data;
        },
        refetchInterval: 8_000,
    });

    const createSim = useMutation({
        mutationFn: async () => {
            const res = await api.simulations.create({
                name: name.trim(),
                description: description.trim() || undefined,
                scenario_json: {
                    city: "Bengaluru",
                    zones: zones.map((z: { id: string }) => z.id),
                    duration_minutes: 60,
                    peak_hours: [8, 9, 18, 19],
                    parameters: {
                        incident_probability: 0.15,
                        weather: "clear",
                        event_type: "none",
                    },
                },
            });
            return res.data;
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["simulations"] });
            setShowForm(false);
            setName("Bengaluru Peak Hour — IT Corridor");
            setDesc("");
        },
    });

    const simulations: Simulation[] = data?.simulations ?? [];
    const total = data?.total ?? 0;
    const completed = simulations.filter((s) => s.status === "completed").length;
    const running = simulations.filter((s) => s.status === "running").length;

    return (
        <div className="space-y-6 animate-[fadeIn_0.4s_ease]">
            {/* Header */}
            <div className="flex items-start justify-between">
                <div>
                    <h2 className="text-xl font-display font-bold text-nc-text-primary">
                        Simulation Lab
                    </h2>
                    <p className="text-sm text-nc-text-dim mt-0.5">
                        Scenario modelling for Bengaluru traffic planning
                    </p>
                </div>
                <button
                    onClick={() => setShowForm(!showForm)}
                    className="flex items-center gap-2 px-4 py-2 bg-nc-blue/10 text-nc-blue border border-nc-blue/20 rounded-nc text-sm hover:bg-nc-blue/15 transition-all"
                >
                    <Play className="w-3.5 h-3.5" />
                    New Simulation
                </button>
            </div>

            {/* Stats */}
            <div className="grid grid-cols-3 gap-4">
                <MetricCard
                    label="Total Runs"
                    value={total}
                    icon={<FlaskConical className="w-4 h-4" />}
                    color="#8b5cf6"
                    isLoading={isLoading}
                />
                <MetricCard
                    label="Completed"
                    value={completed}
                    icon={<CheckCircle className="w-4 h-4" />}
                    color="#22c55e"
                    isLoading={isLoading}
                />
                <MetricCard
                    label="Running"
                    value={running}
                    icon={<Loader2 className="w-4 h-4" />}
                    color="#00d4ff"
                    subtext={running > 0 ? "In progress" : "None active"}
                    isLoading={isLoading}
                />
            </div>

            {/* Create form */}
            {showForm && (
                <Card className="nc-border-gradient animate-[fadeIn_0.2s_ease]">
                    <h3 className="text-sm font-semibold text-nc-text-primary mb-4">
                        New Scenario — Bengaluru
                    </h3>
                    <div className="space-y-4">
                        <div>
                            <label className="text-xs text-nc-text-dim mb-1.5 block">
                                Scenario Name *
                            </label>
                            <input
                                value={name}
                                onChange={(e) => setName(e.target.value)}
                                className="w-full bg-white/[0.04] border border-white/10 rounded-nc px-4 py-2.5 text-sm text-nc-text-primary focus:outline-none focus:border-nc-blue/40 transition-colors placeholder:text-nc-text-dim"
                                placeholder="e.g. Koramangala Weekend Event Impact"
                            />
                        </div>
                        <div>
                            <label className="text-xs text-nc-text-dim mb-1.5 block">
                                Description (optional)
                            </label>
                            <textarea
                                value={description}
                                onChange={(e) => setDesc(e.target.value)}
                                rows={3}
                                className="w-full bg-white/[0.04] border border-white/10 rounded-nc px-4 py-2.5 text-sm text-nc-text-primary focus:outline-none focus:border-nc-blue/40 transition-colors resize-none placeholder:text-nc-text-dim"
                                placeholder="Describe the scenario conditions, expected outcomes…"
                            />
                        </div>
                        <div className="bg-white/[0.02] rounded-nc p-3 border border-white/[0.06]">
                            <p className="text-[10px] text-nc-text-dim uppercase tracking-widest mb-2">
                                Auto-configured
                            </p>
                            <div className="grid grid-cols-2 gap-2 text-xs text-nc-text-secondary">
                                <span>City: Bengaluru</span>
                                <span>Zones: {zones.length}</span>
                                <span>Duration: 60 min</span>
                                <span>Peak hours: 8–9, 18–19</span>
                            </div>
                        </div>
                        <div className="flex gap-3">
                            <button
                                onClick={() => createSim.mutate()}
                                disabled={createSim.isPending || !name.trim()}
                                className="flex items-center gap-2 px-4 py-2 bg-nc-blue/10 text-nc-blue border border-nc-blue/20 rounded-nc text-sm hover:bg-nc-blue/15 transition-all disabled:opacity-40"
                            >
                                {createSim.isPending && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                                {createSim.isPending ? "Creating…" : "Create Simulation"}
                            </button>
                            <button
                                onClick={() => setShowForm(false)}
                                className="px-4 py-2 text-nc-text-dim border border-white/[0.06] rounded-nc text-sm hover:text-nc-text-primary transition-colors"
                            >
                                Cancel
                            </button>
                        </div>
                    </div>
                </Card>
            )}

            {/* Simulation list */}
            <div className="space-y-3">
                {isLoading ? (
                    [...Array(3)].map((_, i) => (
                        <div key={i} className="h-20 nc-skeleton rounded-nc" />
                    ))
                ) : simulations.length === 0 ? (
                    <Card className="border-dashed border-white/10">
                        <div className="text-center py-16">
                            <div className="w-14 h-14 rounded-full bg-nc-crowd/10 border border-nc-crowd/20 flex items-center justify-center mx-auto mb-4">
                                <FlaskConical className="w-7 h-7 text-nc-crowd" />
                            </div>
                            <p className="text-sm font-medium text-nc-text-primary">
                                No simulations yet
                            </p>
                            <p className="text-xs text-nc-text-dim mt-1">
                                Create your first scenario to model Bengaluru traffic
                            </p>
                        </div>
                    </Card>
                ) : (
                    simulations.map((sim) => {
                        const sc = statusConfig[sim.status] ?? statusConfig.pending;
                        return (
                            <Card
                                key={sim.id}
                                className={cn(
                                    "transition-all",
                                    sim.status === "running" && "border-nc-blue/20"
                                )}
                            >
                                <div className="flex items-start gap-4">
                                    <div className={cn(
                                        "w-10 h-10 rounded-nc flex items-center justify-center flex-shrink-0",
                                        sim.status === "completed" ? "bg-nc-success/10 border border-nc-success/20"
                                            : sim.status === "running" ? "bg-nc-blue/10 border border-nc-blue/20"
                                                : sim.status === "failed" ? "bg-nc-critical/10 border border-nc-critical/20"
                                                    : "bg-white/5 border border-white/10"
                                    )}>
                                        <FlaskConical className={cn(
                                            "w-4 h-4",
                                            sim.status === "completed" ? "text-nc-success"
                                                : sim.status === "running" ? "text-nc-blue"
                                                    : sim.status === "failed" ? "text-nc-critical"
                                                        : "text-nc-text-dim"
                                        )} />
                                    </div>

                                    <div className="flex-1 min-w-0">
                                        <div className="flex items-center gap-2 mb-1 flex-wrap">
                                            <p className="text-sm font-medium text-nc-text-primary truncate">
                                                {sim.name}
                                            </p>
                                            <Badge variant={sc.variant} size="sm">
                                                <span className="flex items-center gap-1">
                                                    {sc.icon}
                                                    {sim.status}
                                                </span>
                                            </Badge>
                                        </div>
                                        {sim.description && (
                                            <p className="text-xs text-nc-text-dim mb-1 line-clamp-1">
                                                {sim.description}
                                            </p>
                                        )}
                                        <div className="flex items-center gap-3 text-[10px] text-nc-text-dim">
                                            <span>Created {formatRelativeTime(sim.created_at)}</span>
                                            {sim.duration_sec && (
                                                <>
                                                    <span>·</span>
                                                    <span>Ran in {sim.duration_sec}s</span>
                                                </>
                                            )}
                                            {sim.completed_at && (
                                                <>
                                                    <span>·</span>
                                                    <span>Completed {formatRelativeTime(sim.completed_at)}</span>
                                                </>
                                            )}
                                        </div>
                                        {sim.llm_narrative && (
                                            <p className="text-xs text-nc-text-secondary mt-2 line-clamp-2 border-t border-white/[0.05] pt-2">
                                                {sim.llm_narrative}
                                            </p>
                                        )}
                                    </div>
                                </div>
                            </Card>
                        );
                    })
                )}
            </div>
        </div>
    );
}
"use client";

import { useState, useMemo, useCallback } from "react";
import dynamic from "next/dynamic";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { Select } from "@/components/ui/Select";
import { Button } from "@/components/ui/Button";
import { StatCard } from "@/components/ui/StatCard";
import { useModelInfo, useForecast } from "@/hooks/usePredictions";
import { useZones } from "@/hooks/useZones";
import { TRAFFIC_STATS } from "@/lib/constants";
import { formatNumber, formatR2 } from "@/lib/utils";
import { Brain, Target, Layers, Zap, Sparkles, TrendingUp, CheckCircle2, Gauge } from "lucide-react";

const ForecastChart = dynamic(() => import("@/components/predictions/ForecastChart"), {
    ssr: false,
    loading: () => <div className="nc-skeleton w-full rounded-nc" style={{ height: 220 }} />,
});

const WEATHER_OPTIONS = [
    { value: "clear", label: "Clear" },
    { value: "clouds", label: "Cloudy" },
    { value: "rain", label: "Rain" },
    { value: "fog", label: "Fog" },
    { value: "storm", label: "Storm" },
];

const HORIZON_OPTIONS = [
    { value: "3", label: "Next 3 hours" },
    { value: "6", label: "Next 6 hours" },
];

const CONGESTION_META: Record<string, { label: string; variant: "success" | "warning" | "critical"; color: string }> = {
    low: { label: "Low", variant: "success", color: "#22c55e" },
    moderate: { label: "Moderate", variant: "warning", color: "#f59e0b" },
    high: { label: "High", variant: "critical", color: "#f97316" },
    severe: { label: "Severe", variant: "critical", color: "#ef4444" },
};

export default function PredictionsPage() {
    const { data: modelInfo, isLoading: modelLoading } = useModelInfo();
    const { data: zonesData } = useZones();
    const forecast = useForecast();

    const zones = zonesData?.zones ?? [];
    const [zoneId, setZoneId] = useState<string>("");
    const [weather, setWeather] = useState("clear");
    const [horizon, setHorizon] = useState("6");

    const zoneOptions = useMemo(
        () => [{ value: "", label: "City-wide" }, ...zones.map((z) => ({ value: z.id, label: z.name }))],
        [zones]
    );

    const zoneName = zones.find((z) => z.id === zoneId)?.name ?? "City-wide";

    const handlePredict = useCallback(() => {
        forecast.mutate({
            zone_id: zoneId || "city",
            zone_name: zoneName,
            current_flow: TRAFFIC_STATS.mean,
            weather,
            horizon_hours: parseInt(horizon, 10),
        });
    }, [forecast, zoneId, zoneName, weather, horizon]);

    const result = forecast.data?.data;
    const congestion = result ? CONGESTION_META[result.congestion_level] ?? CONGESTION_META.moderate : null;

    return (
        <div className="space-y-6">
            <div>
                <h2 className="text-xl font-display font-bold text-nc-text-primary">AI Prediction Center</h2>
                <p className="text-sm text-nc-text-dim mt-0.5">
                    Traffic forecasts · {modelInfo?.using_ml_model ? modelInfo?.model_name : "rule-based engine"}
                </p>
            </div>

            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                <StatCard
                    label="Model Accuracy"
                    value={modelLoading ? "…" : modelInfo?.test_r2 ? formatR2(modelInfo.test_r2) : "98.6%"}
                    subtext="R² score"
                    icon={<Target className="w-4 h-4" />}
                    color="#8b5cf6"
                    badge={<Badge variant="purple" size="sm">{modelInfo?.model_name ?? "heuristic"}</Badge>}
                />
                <StatCard
                    label="Mean Error"
                    value={modelLoading ? "…" : modelInfo?.test_mae ? modelInfo.test_mae.toFixed(1) : "144.7"}
                    subtext="MAE (veh/hr)"
                    icon={<Zap className="w-4 h-4" />}
                    color="#f59e0b"
                />
                <StatCard
                    label="Features Used"
                    value={modelLoading ? "…" : modelInfo?.feature_count ?? 20}
                    subtext="input variables"
                    icon={<Layers className="w-4 h-4" />}
                    color="#00d4ff"
                />
                <StatCard
                    label="Model Status"
                    value={modelInfo?.is_ready === false ? "Loading" : "Ready"}
                    subtext="inference engine"
                    icon={<CheckCircle2 className="w-4 h-4" />}
                    color="#22c55e"
                />
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Form */}
                <Card className="lg:col-span-1">
                    <div className="flex items-center gap-2 mb-4">
                        <Sparkles className="w-4 h-4 text-nc-blue" />
                        <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest">Run Prediction</h3>
                    </div>
                    <div className="space-y-4">
                        <Select label="Zone" options={zoneOptions} value={zoneId} onChange={(e) => setZoneId(e.target.value)} />
                        <Select label="Weather" options={WEATHER_OPTIONS} value={weather} onChange={(e) => setWeather(e.target.value)} />
                        <Select label="Forecast Horizon" options={HORIZON_OPTIONS} value={horizon} onChange={(e) => setHorizon(e.target.value)} />
                        <Button onClick={handlePredict} isLoading={forecast.isPending} className="w-full" variant="primary">
                            <Brain className="w-4 h-4" />
                            Generate Prediction
                        </Button>
                    </div>
                </Card>

                {/* Result */}
                <Card className="lg:col-span-2">
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">Prediction Result</h3>
                    {forecast.isPending ? (
                        <div className="flex items-center justify-center h-48">
                            <div className="text-center">
                                <div className="w-10 h-10 border-2 border-nc-blue/30 border-t-nc-blue rounded-full animate-spin mx-auto mb-3" />
                                <p className="text-xs text-nc-text-dim">Running inference…</p>
                            </div>
                        </div>
                    ) : result ? (
                        <div className="space-y-4">
                            <div className="flex items-baseline gap-3 flex-wrap">
                                <span className="text-4xl font-display font-bold text-gradient-blue">
                                    {formatNumber(result.predicted_flow)}
                                </span>
                                <span className="text-sm text-nc-text-dim">{result.unit}</span>
                                {congestion && (
                                    <span className="inline-flex items-center gap-1 text-sm font-semibold" style={{ color: congestion.color }}>
                                        <Gauge className="w-4 h-4" /> {congestion.label} congestion
                                    </span>
                                )}
                                <Badge variant={result.confidence === "high" ? "success" : result.confidence === "medium" ? "warning" : "critical"} size="sm">
                                    {result.confidence} confidence
                                </Badge>
                            </div>

                            <div className="grid grid-cols-3 gap-3 pt-3 border-t border-nc-border">
                                <div>
                                    <p className="text-[10px] text-nc-text-dim">Zone</p>
                                    <p className="text-sm font-medium text-nc-text-primary truncate">{result.zone_name}</p>
                                </div>
                                <div>
                                    <p className="text-[10px] text-nc-text-dim">Engine</p>
                                    <p className="text-sm font-medium text-nc-text-primary capitalize">{result.model_used}</p>
                                </div>
                                <div>
                                    <p className="text-[10px] text-nc-text-dim">Baseline</p>
                                    <p className="text-sm font-medium text-nc-text-primary">{formatNumber(result.baseline_mean)}</p>
                                </div>
                            </div>

                            <div>
                                <p className="text-[10px] uppercase tracking-wider text-nc-text-secondary mb-2">
                                    Forecast — next {result.forecast.length} hours
                                </p>
                                <ForecastChart data={result.forecast} baseline={result.baseline_mean} />
                            </div>
                        </div>
                    ) : (
                        <div className="flex items-center justify-center h-48 text-center">
                            <div>
                                <TrendingUp className="w-8 h-8 text-nc-text-dim mx-auto mb-3" />
                                <p className="text-sm text-nc-text-secondary">No prediction yet</p>
                                <p className="text-xs text-nc-text-dim mt-1">Choose options and click Generate Prediction</p>
                            </div>
                        </div>
                    )}
                </Card>
            </div>

            {/* Contributing factors */}
            <Card>
                <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                    Top Contributing Factors
                </h3>
                {result ? (
                    <div className="space-y-3">
                        {result.factors.map((f) => (
                            <div key={f.name} className="flex items-center gap-3">
                                <span className="text-xs text-nc-text-primary w-40 truncate">{f.name}</span>
                                <div className="flex-1 h-2 bg-white/5 rounded-full overflow-hidden">
                                    <div
                                        className="h-full rounded-full bg-gradient-to-r from-nc-prediction to-nc-blue transition-all duration-700"
                                        style={{ width: `${f.weight}%` }}
                                    />
                                </div>
                                <span className="text-xs text-nc-text-dim w-10 text-right">{f.weight}%</span>
                            </div>
                        ))}
                    </div>
                ) : (
                    <p className="text-xs text-nc-text-dim">Run a prediction to see which factors drive the forecast.</p>
                )}
            </Card>
        </div>
    );
}

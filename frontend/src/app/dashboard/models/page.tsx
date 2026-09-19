"use client";

import { useState } from "react";
import {
    BarChart,
    Bar,
    XAxis,
    YAxis,
    CartesianGrid,
    Tooltip,
    ResponsiveContainer,
    RadarChart,
    PolarGrid,
    PolarAngleAxis,
    Radar,
    Legend,
} from "recharts";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { StatCard } from "@/components/ui/StatCard";
import { useModelInfo } from "@/hooks/usePredictions";
import { ALL_MODELS, TOP_FEATURES } from "@/lib/constants";
import { formatR2 } from "@/lib/utils";
import { LiveAccuracyPanel } from "@/components/models/LiveAccuracyPanel";
import { ProvenanceLegend } from "@/components/ui/ProvenanceBadge";
import { Brain, Target, Zap, Layers, CheckCircle2, Cpu, TrendingUp } from "lucide-react";

// ── Metric display helpers ──
// formatR2 now comes from @/lib/utils, which returns an em dash for
// null/undefined so the UI cannot invent an accuracy figure.
function metricColor(value: number, metric: "mae" | "r2") {
    if (metric === "r2") return value > 0.97 ? "#22c55e" : value > 0.90 ? "#f59e0b" : "#ef4444";
    return value < 200 ? "#22c55e" : value < 400 ? "#f59e0b" : "#ef4444";
}

// ── Radar data ────────────────────────────────────────────────────────
// Only the qualitative axes are authored here; they are properties of the
// model FAMILY (how fast it runs, how interpretable it is), not measurements.
// Accuracy axes were removed: they previously hardcoded R²=98.6 for models
// that may never have been trained on this machine. Accuracy now comes from
// the backend, or is shown as unavailable.
const radarData = [
    { metric: "Inference speed", RF: 72, XGB: 92, LSTM: 45, LR: 99 },
    { metric: "Interpretability", RF: 68, XGB: 62, LSTM: 20, LR: 95 },
    { metric: "Training cost (inverse)", RF: 70, XGB: 65, LSTM: 25, LR: 98 },
];

export default function ModelsPage() {
    const { data: modelInfo, isLoading } = useModelInfo();
    const [selectedModel, setSelectedModel] = useState<string>("random_forest");

    const active = ALL_MODELS.find((m) => m.name === selectedModel) ?? ALL_MODELS[1];
    const productionModel = modelInfo?.model_name ?? "random_forest";

    // Bar chart data for feature importance
    const featureBarData = TOP_FEATURES.map((f) => ({
        name: f.label,
        importance: +(f.importance * 100).toFixed(1),
    }));

    // MAE comparison bar
    const maeData = ALL_MODELS.map((m) => ({
        name: m.shortLabel,
        MAE: m.mae,
        fill: m.color,
    }));

    return (
        <div className="space-y-6">
            {/* Header */}
            <div>
                <h2 className="text-xl font-display font-bold text-nc-text-primary">
                    ML Model Registry
                </h2>
                <p className="text-sm text-nc-text-dim mt-0.5">
                    {modelInfo?.using_ml_model
                        ? `Active engine: ${modelInfo.model_name}`
                        : "No trained model loaded — serving rule-based heuristic"}
                </p>
            </div>

            {/* Stat cards */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                <StatCard
                    label="Production Model"
                    value={isLoading ? "…" : productionModel.replace("_", " ")}
                    icon={<Brain className="w-4 h-4" />}
                    color="#8b5cf6"
                    badge={<Badge variant="success" size="sm" dot>Active</Badge>}
                />
                <StatCard
                    label="Best R² (offline)"
                    value={isLoading ? "…" : formatR2(modelInfo?.test_r2)}
                    icon={<Target className="w-4 h-4" />}
                    color="#22c55e"
                />
                <StatCard
                    label="Best MAE"
                    value={
                        isLoading
                            ? "…"
                            : typeof modelInfo?.test_mae === "number"
                                ? modelInfo.test_mae.toFixed(2)
                                : "—"
                    }
                    subtext="vehicles / hour (offline test set)"
                    icon={<Zap className="w-4 h-4" />}
                    color="#f59e0b"
                />
                <StatCard
                    label="Feature Count"
                    value={isLoading ? "…" : modelInfo?.feature_count ?? "—"}
                    icon={<Layers className="w-4 h-4" />}
                    color="#00d4ff"
                />
            </div>

            {/* Live, observed accuracy -- the number that actually describes
                this deployment. Shown above the offline comparison so the
                test-set score is never the first thing a reader sees. */}
            <LiveAccuracyPanel />

            <ProvenanceLegend className="px-1" />

            {/* Model selector tabs */}
            <div className="flex gap-2 flex-wrap">
                {ALL_MODELS.map((m) => (
                    <button
                        key={m.name}
                        onClick={() => setSelectedModel(m.name)}
                        className={`px-4 py-2 rounded-nc text-xs font-semibold transition-all border ${selectedModel === m.name
                            ? "border-transparent text-white"
                            : "border-nc-border text-nc-text-secondary hover:border-white/20"
                            }`}
                        style={
                            selectedModel === m.name
                                ? { background: m.color + "33", borderColor: m.color }
                                : {}
                        }
                    >
                        {m.shortLabel}
                        {m.name === productionModel && (
                            <span className="ml-2 text-[9px] text-nc-success">● PROD</span>
                        )}
                    </button>
                ))}
            </div>

            {/* Selected model detail */}
            <Card>
                <div className="flex items-start justify-between mb-4">
                    <div>
                        <div className="flex items-center gap-2">
                            <span
                                className="w-3 h-3 rounded-full"
                                style={{ background: active.color }}
                            />
                            <h3 className="text-base font-semibold text-nc-text-primary">
                                {active.label}
                            </h3>
                            {active.name === productionModel && (
                                <Badge variant="success" size="sm">
                                    <CheckCircle2 className="w-3 h-3" /> Production
                                </Badge>
                            )}
                        </div>
                        <p className="text-xs text-nc-text-dim mt-1 max-w-lg">
                            {active.description}
                        </p>
                    </div>
                    <div className="text-right">
                        <p className="text-xs text-nc-text-dim">Training time</p>
                        <p className="text-sm font-mono text-nc-text-primary">{active.trainingTime}</p>
                    </div>
                </div>

                {/* Metric cards for selected model */}
                <div className="grid grid-cols-4 gap-3">
                    {(["mae", "rmse", "r2", "smape"] as const).map((metric) => {
                        const labels: Record<string, string> = {
                            mae: "MAE (veh/hr)",
                            rmse: "RMSE (veh/hr)",
                            r2: "R² Score",
                            smape: "SMAPE (%)",
                        };
                        const val = active[metric];
                        const display =
                            metric === "r2" ? formatR2(val as number) : String(val);
                        return (
                            <div key={metric} className="nc-glass rounded-nc p-3 text-center">
                                <p
                                    className="text-xl font-bold font-mono"
                                    style={{
                                        color: metricColor(
                                            val as number,
                                            metric === "mae" ? "mae" : "r2"
                                        ),
                                    }}
                                >
                                    {display}
                                </p>
                                <p className="text-[10px] text-nc-text-dim mt-1">{labels[metric]}</p>
                            </div>
                        );
                    })}
                </div>
            </Card>

            {/* Full comparison table */}
            <Card>
                <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                    Full Model Comparison
                </h3>
                <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                        <thead>
                            <tr className="text-left text-[10px] text-nc-text-dim uppercase tracking-wider border-b border-nc-border">
                                <th className="pb-3 font-medium">Model</th>
                                <th className="pb-3 font-medium">MAE ↓</th>
                                <th className="pb-3 font-medium">RMSE ↓</th>
                                <th className="pb-3 font-medium">R² ↑</th>
                                <th className="pb-3 font-medium">SMAPE ↓</th>
                                <th className="pb-3 font-medium">Status</th>
                            </tr>
                        </thead>
                        <tbody>
                            {ALL_MODELS.map((m) => (
                                <tr
                                    key={m.name}
                                    className={`border-b border-white/[0.04] last:border-0 cursor-pointer transition-colors ${selectedModel === m.name ? "bg-white/[0.03]" : "hover:bg-white/[0.02]"
                                        }`}
                                    onClick={() => setSelectedModel(m.name)}
                                >
                                    <td className="py-3">
                                        <div className="flex items-center gap-2">
                                            <span
                                                className="w-2 h-2 rounded-full"
                                                style={{ background: m.color }}
                                            />
                                            <span className="text-nc-text-primary font-medium">
                                                {m.label}
                                            </span>
                                        </div>
                                    </td>
                                    <td className="py-3 font-mono text-nc-text-secondary">
                                        {m.mae.toFixed(2)}
                                    </td>
                                    <td className="py-3 font-mono text-nc-text-secondary">
                                        {m.rmse.toFixed(1)}
                                    </td>
                                    <td className="py-3">
                                        <div className="flex items-center gap-2">
                                            <div className="w-16 h-1.5 bg-white/5 rounded-full overflow-hidden">
                                                <div
                                                    className="h-full rounded-full"
                                                    style={{ width: `${m.r2 * 100}%`, background: m.color }}
                                                />
                                            </div>
                                            <span className="font-mono text-xs text-nc-text-secondary">
                                                {(m.r2 * 100).toFixed(2)}%
                                            </span>
                                        </div>
                                    </td>
                                    <td className="py-3 font-mono text-nc-text-secondary">
                                        {m.smape}%
                                    </td>
                                    <td className="py-3">
                                        {m.name === productionModel ? (
                                            <Badge variant="success" size="sm">
                                                <CheckCircle2 className="w-3 h-3" /> Production
                                            </Badge>
                                        ) : (
                                            <Badge variant="default" size="sm">Benchmarked</Badge>
                                        )}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            </Card>

            {/* Charts row: MAE bar + Radar */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <Card>
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                        MAE by Model (lower = better)
                    </h3>
                    <ResponsiveContainer width="100%" height={200}>
                        <BarChart data={maeData} barCategoryGap="30%">
                            <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                            <XAxis dataKey="name" stroke="#475569" fontSize={11} tickLine={false} />
                            <YAxis stroke="#475569" fontSize={10} tickLine={false} />
                            <Tooltip
                                contentStyle={{
                                    background: "#0d0d20",
                                    border: "1px solid rgba(255,255,255,0.1)",
                                    borderRadius: 12,
                                    fontSize: 12,
                                }}
                            />
                            <Bar dataKey="MAE" radius={[6, 6, 0, 0]}>
                                {maeData.map((entry, i) => (
                                    <rect key={i} fill={entry.fill} />
                                ))}
                            </Bar>
                        </BarChart>
                    </ResponsiveContainer>
                </Card>

                <Card>
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest mb-4">
                        Multi-Dimensional Comparison
                    </h3>
                    <ResponsiveContainer width="100%" height={200}>
                        <RadarChart data={radarData}>
                            <PolarGrid stroke="rgba(255,255,255,0.08)" />
                            <PolarAngleAxis
                                dataKey="metric"
                                tick={{ fill: "#64748b", fontSize: 10 }}
                            />
                            <Radar name="Random Forest" dataKey="RF" stroke="#8b5cf6" fill="#8b5cf6" fillOpacity={0.15} />
                            <Radar name="XGBoost" dataKey="XGB" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.1} />
                            <Radar name="LSTM" dataKey="LSTM" stroke="#00d4ff" fill="#00d4ff" fillOpacity={0.1} />
                            <Legend wrapperStyle={{ fontSize: 10 }} />
                        </RadarChart>
                    </ResponsiveContainer>
                </Card>
            </div>

            {/* Feature importance */}
            <Card>
                <div className="flex items-center gap-2 mb-4">
                    <TrendingUp className="w-4 h-4 text-nc-text-secondary" />
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest">
                        Top 10 Feature Importances (XGBoost)
                    </h3>
                </div>
                <ResponsiveContainer width="100%" height={280}>
                    <BarChart data={featureBarData} layout="vertical" barCategoryGap="20%">
                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" horizontal={false} />
                        <XAxis type="number" stroke="#475569" fontSize={10} tickLine={false} unit="%" />
                        <YAxis
                            type="category"
                            dataKey="name"
                            stroke="#475569"
                            fontSize={10}
                            tickLine={false}
                            width={120}
                        />
                        <Tooltip
                            contentStyle={{
                                background: "#0d0d20",
                                border: "1px solid rgba(255,255,255,0.1)",
                                borderRadius: 12,
                                fontSize: 12,
                            }}
                            formatter={(v) => [`${v}%`, "Importance"]}
                        />
                        <Bar dataKey="importance" fill="#f59e0b" radius={[0, 6, 6, 0]} />
                    </BarChart>
                </ResponsiveContainer>
            </Card>

            {/* Feature tags */}
            <Card>
                <div className="flex items-center gap-2 mb-4">
                    <Cpu className="w-4 h-4 text-nc-text-secondary" />
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest">
                        All Active Features ({modelInfo?.feature_count ?? 20})
                    </h3>
                </div>
                <div className="flex flex-wrap gap-2">
                    {(modelInfo?.feature_columns ?? TOP_FEATURES.map((f) => f.feature)).map(
                        (f) => (
                            <span
                                key={f}
                                className="text-xs px-2.5 py-1 rounded-full bg-white/5 border border-nc-border text-nc-text-secondary"
                            >
                                {TOP_FEATURES.find((tf) => tf.feature === f)?.label ?? f}
                            </span>
                        )
                    )}
                </div>
            </Card>
        </div>
    );
}
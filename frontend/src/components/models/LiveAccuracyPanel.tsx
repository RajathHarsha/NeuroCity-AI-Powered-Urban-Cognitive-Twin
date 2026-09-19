"use client";

import {
    Bar,
    BarChart,
    CartesianGrid,
    ResponsiveContainer,
    Tooltip,
    XAxis,
    YAxis,
} from "recharts";
import { Activity, AlertTriangle, CheckCircle2, HelpCircle } from "lucide-react";
import { useErrorTimeline, useLiveAccuracy } from "@/hooks/useLedger";
import { ProvenanceBadge } from "@/components/ui/ProvenanceBadge";
import { Card } from "@/components/ui/Card";
import { formatR2 } from "@/lib/utils";

/** "—" for null, so the UI can never imply an accuracy it does not have. */
function num(v: number | null | undefined, digits = 3): string {
    return typeof v === "number" ? v.toFixed(digits) : "—";
}

function SkillVerdict({
    skill,
    beats,
}: {
    skill: number | null;
    beats: boolean | null;
}) {
    if (skill === null || beats === null) {
        return (
            <span className="inline-flex items-center gap-1.5 text-nc-text-dim text-xs">
                <HelpCircle className="w-3.5 h-3.5" aria-hidden="true" />
                Not enough scored predictions yet
            </span>
        );
    }
    const Icon = beats ? CheckCircle2 : AlertTriangle;
    return (
        <span
            className="inline-flex items-center gap-1.5 text-xs font-medium"
            style={{ color: beats ? "#22c55e" : "#ef4444" }}
        >
            <Icon className="w-3.5 h-3.5" aria-hidden="true" />
            {beats
                ? `Beats the naive baseline by ${(skill * 100).toFixed(1)}%`
                : `WORSE than the naive baseline by ${(Math.abs(skill) * 100).toFixed(1)}%`}
        </span>
    );
}

/**
 * Live model report card.
 *
 * Shows observed error against reality NEXT TO the offline test-set score,
 * and explains why they differ. The offline number was measured on a US
 * freeway corpus; presenting it alone as "98.64% accuracy" was the single
 * most misleading thing in the original UI.
 */
export function LiveAccuracyPanel() {
    const { data, isLoading, isError } = useLiveAccuracy(24);
    const { data: timeline } = useErrorTimeline(24);

    if (isError) {
        return (
            <Card>
                <p className="text-sm text-nc-text-dim">
                    Prediction ledger unavailable. Live accuracy cannot be shown.
                </p>
            </Card>
        );
    }

    const live = data?.live;
    const offline = data?.offline_reference;

    const chartData =
        timeline?.buckets.map((b) => ({
            label: b.label,
            // Recharts renders a gap for null, which correctly shows "no data"
            // rather than drawing a misleading zero.
            mae: b.mae,
            n: b.n,
        })) ?? [];

    return (
        <Card>
            <div className="flex items-start justify-between gap-4 mb-4">
                <div>
                    <h3 className="text-sm font-semibold text-nc-text-primary flex items-center gap-2">
                        <Activity className="w-4 h-4" aria-hidden="true" />
                        Live accuracy (last 24h)
                    </h3>
                    <p className="text-[11px] text-nc-text-dim mt-0.5">
                        Observed error against what actually happened in{" "}
                        {"Bengaluru"} — not a test-set score.
                    </p>
                </div>
                <ProvenanceBadge
                    source="measured"
                    origin="Prediction ledger"
                    size="md"
                />
            </div>

            <dl className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-5">
                <div>
                    <dt className="text-[10px] uppercase tracking-wide text-nc-text-dim">
                        Live MAE
                    </dt>
                    <dd className="text-lg font-mono text-nc-text-primary">
                        {isLoading ? "…" : num(live?.mae)}
                    </dd>
                </div>
                <div>
                    <dt className="text-[10px] uppercase tracking-wide text-nc-text-dim">
                        Scored
                    </dt>
                    <dd className="text-lg font-mono text-nc-text-primary">
                        {isLoading ? "…" : live?.n_scored ?? 0}
                    </dd>
                </div>
                <div>
                    <dt className="text-[10px] uppercase tracking-wide text-nc-text-dim">
                        Awaiting outcome
                    </dt>
                    <dd className="text-lg font-mono text-nc-text-primary">
                        {isLoading ? "…" : live?.n_pending ?? 0}
                    </dd>
                </div>
                <div>
                    <dt className="text-[10px] uppercase tracking-wide text-nc-text-dim">
                        Offline R² (reference)
                    </dt>
                    <dd className="text-lg font-mono text-nc-text-dim">
                        {isLoading ? "…" : formatR2(offline?.test_r2)}
                    </dd>
                </div>
            </dl>

            <div className="mb-5">
                <SkillVerdict
                    skill={live?.skill_vs_persistence ?? null}
                    beats={live?.beats_persistence ?? null}
                />
            </div>

            {chartData.length > 0 && (
                <div className="h-40" role="img" aria-label="Hourly mean absolute error over the last 24 hours">
                    <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={chartData}>
                            <CartesianGrid
                                strokeDasharray="3 3"
                                stroke="rgba(255,255,255,0.05)"
                            />
                            <XAxis
                                dataKey="label"
                                tick={{ fontSize: 10, fill: "#64748b" }}
                                interval={3}
                            />
                            <YAxis tick={{ fontSize: 10, fill: "#64748b" }} />
                            <Tooltip
                                contentStyle={{
                                    background: "#0f172a",
                                    border: "1px solid rgba(255,255,255,0.1)",
                                    borderRadius: 8,
                                    fontSize: 12,
                                }}
                                formatter={(v) => [
                                    typeof v === "number" ? v.toFixed(3) : "no data",
                                    "MAE",
                                ]}
                            />
                            <Bar dataKey="mae" fill="#00d4ff" radius={[4, 4, 0, 0]} />
                        </BarChart>
                    </ResponsiveContainer>
                </div>
            )}

            {live?.note && (
                <p className="mt-4 text-[11px] text-nc-text-dim leading-relaxed">
                    {live.note}
                </p>
            )}

            {data?.why_these_differ && (
                <details className="mt-4">
                    <summary className="text-[11px] text-nc-blue cursor-pointer">
                        Why is live accuracy different from the offline score?
                    </summary>
                    <p className="mt-2 text-[11px] text-nc-text-dim leading-relaxed">
                        {data.why_these_differ}
                    </p>
                    {offline?.corpus && (
                        <p className="mt-2 text-[11px] text-nc-text-dim leading-relaxed">
                            Training corpus: {offline.corpus.dataset} —{" "}
                            {offline.corpus.location}, {offline.corpus.period} (
                            {offline.corpus.n_rows.toLocaleString()} rows).
                        </p>
                    )}
                </details>
            )}

            <p className="mt-3 text-[10px] text-nc-text-dim">
                Storage: {live?.storage ?? "unknown"}
            </p>
        </Card>
    );
}

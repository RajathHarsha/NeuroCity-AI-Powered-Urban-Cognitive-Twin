"use client";

import {
    AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine,
} from "recharts";
import type { ForecastPoint } from "@/hooks/usePredictions";

export default function ForecastChart({
    data,
    baseline,
}: {
    data: ForecastPoint[];
    baseline: number;
}) {
    return (
        <ResponsiveContainer width="100%" height={220}>
            <AreaChart data={data}>
                <defs>
                    <linearGradient id="forecastGradient" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#8b5cf6" stopOpacity={0.35} />
                        <stop offset="100%" stopColor="#8b5cf6" stopOpacity={0} />
                    </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                <XAxis dataKey="label" stroke="#475569" fontSize={10} tickLine={false} />
                <YAxis stroke="#475569" fontSize={10} tickLine={false} />
                <Tooltip
                    contentStyle={{
                        background: "#0d0d20",
                        border: "1px solid rgba(255,255,255,0.1)",
                        borderRadius: 12,
                        fontSize: 12,
                    }}
                    formatter={(v: number) => [`${v} veh/hr`, "Predicted flow"]}
                />
                <ReferenceLine
                    y={baseline}
                    stroke="#00d4ff"
                    strokeDasharray="4 4"
                    label={{ value: "Baseline", position: "insideTopRight", fill: "#00d4ff", fontSize: 10 }}
                />
                <Area type="monotone" dataKey="flow" stroke="#8b5cf6" strokeWidth={2} fill="url(#forecastGradient)" />
            </AreaChart>
        </ResponsiveContainer>
    );
}

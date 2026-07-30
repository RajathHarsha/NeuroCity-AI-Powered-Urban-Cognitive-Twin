"use client";

import { ReactNode } from "react";
import { Card } from "@/components/ui/Card";

interface StatCardProps {
    label: string;
    value: string | number;
    subtext?: string;
    icon: ReactNode;
    color: string;
    badge?: ReactNode;
}

export function StatCard({ label, value, subtext, icon, color, badge }: StatCardProps) {
    return (
        <Card className="relative overflow-hidden group hover:border-white/15 transition-all">
            <div
                className="absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-500 pointer-events-none"
                style={{
                    background: `radial-gradient(ellipse at top left, ${color}12, transparent 70%)`,
                }}
            />
            <div className="relative">
                <div className="flex items-start justify-between mb-3">
                    <div
                        className="w-9 h-9 rounded-nc flex items-center justify-center"
                        style={{ background: `${color}15`, border: `1px solid ${color}30` }}
                    >
                        <div style={{ color }}>{icon}</div>
                    </div>
                    {badge}
                </div>
                <p className="text-2xl font-display font-bold nc-counter" style={{ color }}>
                    {value}
                </p>
                <p className="text-xs text-nc-text-dim mt-0.5">{label}</p>
                {subtext && (
                    <p className="text-[10px] text-nc-text-dim mt-0.5 opacity-70">{subtext}</p>
                )}
            </div>
        </Card>
    );
}
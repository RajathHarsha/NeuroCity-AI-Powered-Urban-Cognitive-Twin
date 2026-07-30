import { cn } from "@/lib/utils";

interface CardProps {
    children: React.ReactNode;
    className?: string;
    glow?: "blue" | "traffic" | "pollution" | "crowd" | "none";
    padding?: "none" | "sm" | "md" | "lg";
    onClick?: () => void;
}

export function Card({
    children,
    className,
    glow = "none",
    padding = "md",
    onClick,
}: CardProps) {
    const glowStyles = {
        none: "",
        blue: "shadow-nc-blue hover:shadow-nc-blue-lg",
        traffic: "shadow-nc-traffic",
        pollution: "shadow-nc-pollution",
        crowd: "shadow-nc-crowd",
    };

    const paddingStyles = {
        none: "",
        sm: "p-4",
        md: "p-5",
        lg: "p-6",
    };

    return (
        <div
            onClick={onClick}
            className={cn(
                "nc-glass transition-all duration-200",
                glowStyles[glow],
                paddingStyles[padding],
                onClick && "cursor-pointer hover:border-white/15",
                className
            )}
        >
            {children}
        </div>
    );
}

// Metric card variant used across dashboard
interface MetricCardProps {
    label: string;
    value: string | number;
    unit?: string;
    subtext?: string;
    icon: React.ReactNode;
    color: string;
    glowColor?: string;
    change?: number;
    isLoading?: boolean;
}

export function MetricCard({
    label,
    value,
    unit,
    subtext,
    icon,
    color,
    glowColor,
    change,
    isLoading = false,
}: MetricCardProps) {
    return (
        <Card className="relative overflow-hidden group hover:border-white/15">
            {/* Background glow */}
            <div
                className="absolute inset-0 opacity-0 group-hover:opacity-100 transition-opacity duration-500"
                style={{
                    background: `radial-gradient(ellipse at top left, ${glowColor || color}15, transparent 70%)`,
                }}
            />

            <div className="relative flex items-start justify-between">
                <div className="flex-1">
                    <p className="text-xs text-nc-text-dim uppercase tracking-wider mb-2">
                        {label}
                    </p>
                    {isLoading ? (
                        <div className="nc-skeleton h-8 w-24 rounded mb-1" />
                    ) : (
                        <div className="flex items-baseline gap-1.5">
                            <span
                                className="text-2xl font-display font-bold nc-counter"
                                style={{ color }}
                            >
                                {value}
                            </span>
                            {unit && (
                                <span className="text-xs text-nc-text-dim">{unit}</span>
                            )}
                        </div>
                    )}
                    {subtext && (
                        <p className="text-xs text-nc-text-dim mt-1">{subtext}</p>
                    )}
                    {change !== undefined && (
                        <p
                            className={cn(
                                "text-xs mt-1 font-medium",
                                change >= 0 ? "text-nc-success" : "text-nc-critical"
                            )}
                        >
                            {change >= 0 ? "↑" : "↓"} {Math.abs(change).toFixed(1)}% vs last
                            hour
                        </p>
                    )}
                </div>
                <div
                    className="w-10 h-10 rounded-nc flex items-center justify-center flex-shrink-0"
                    style={{
                        background: `${color}15`,
                        border: `1px solid ${color}30`,
                    }}
                >
                    <div style={{ color }}>{icon}</div>
                </div>
            </div>
        </Card>
    );
}
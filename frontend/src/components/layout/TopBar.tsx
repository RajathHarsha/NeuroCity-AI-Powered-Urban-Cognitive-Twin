"use client";

import { usePathname } from "next/navigation";
import Link from "next/link";
import { Bell, Search, RefreshCw } from "lucide-react";
import { cn } from "@/lib/utils";
import { useAlerts } from "@/hooks/useAlerts";
import { useCityPulse } from "@/hooks/useCityPulse";
import { Badge } from "@/components/ui/Badge";
import { formatRelativeTime } from "@/lib/utils";
import { useState, useEffect } from "react";
import { Alert } from "@/types";

// Page title mapping
const PAGE_TITLES: Record<string, { title: string; subtitle: string }> = {
    "/dashboard": {
        title: "Command Center",
        subtitle: "Real-time urban intelligence",
    },
    "/dashboard/traffic": {
        title: "Traffic Intelligence",
        subtitle: "Vehicle flow and congestion",
    },
    "/dashboard/pollution": {
        title: "Air Quality Monitor",
        subtitle: "PM2.5 and pollutant tracking",
    },
    "/dashboard/crowd": {
        title: "Crowd Analytics",
        subtitle: "Pedestrian density and events",
    },
    "/dashboard/predictions": {
        title: "AI Predictions",
        subtitle: "ML-powered traffic forecasting",
    },
    "/dashboard/simulations": {
        title: "Simulation Lab",
        subtitle: "Scenario modeling and what-if analysis",
    },
    "/dashboard/incidents": {
        title: "Incident Management",
        subtitle: "Detected and predicted incidents",
    },
    "/dashboard/alerts": {
        title: "Alerts",
        subtitle: "System alerts and notifications",
    },
    "/dashboard/models": {
        title: "ML Model Performance",
        subtitle: "XGBoost, LSTM, Random Forest metrics",
    },
    "/dashboard/analytics": {
        title: "Analytics",
        subtitle: "Historical trends and reports",
    },
    "/dashboard/settings": {
        title: "Settings",
        subtitle: "System configuration",
    },
};

export function TopBar() {
    const pathname = usePathname();
    const pageInfo = PAGE_TITLES[pathname] ?? {
        title: "NeuroCity",
        subtitle: "",
    };

    // Live clock
    const [time, setTime] = useState(new Date());
    useEffect(() => {
        const timer = setInterval(() => setTime(new Date()), 1000);
        return () => clearInterval(timer);
    }, []);

    // WebSocket city pulse
    const { wsStatus, pulse } = useCityPulse();

    // Unread alerts
    const { data: alertsData, dataUpdatedAt, refetch, isFetching } =
        useAlerts({ is_resolved: false, limit: 5 });
    const alertCount = alertsData?.total ?? 0;
    const criticalAlerts =
        alertsData?.alerts?.filter((a: Alert) => a.severity === "critical") ?? [];

    return (
        <header className="h-16 border-b border-white/[0.06] bg-[#08080f]/80 backdrop-blur-sm flex items-center px-6 gap-4 flex-shrink-0">
            {/* Page title */}
            <div className="flex-1 min-w-0">
                <div className="flex items-center gap-3">
                    <div>
                        <h1 className="text-sm font-display font-semibold text-nc-text-primary truncate">
                            {pageInfo.title}
                        </h1>
                        {pageInfo.subtitle && (
                            <p className="text-[11px] text-nc-text-dim hidden sm:block">
                                {pageInfo.subtitle}
                            </p>
                        )}
                    </div>
                    {criticalAlerts.length > 0 && (
                        <Badge variant="critical" dot>
                            {criticalAlerts.length} Critical
                        </Badge>
                    )}
                </div>
            </div>

            {/* Right section */}
            <div className="flex items-center gap-2">
                {/* WebSocket live indicator */}
                <div className="flex items-center gap-1.5 px-2">
                    <span
                        className={`w-2 h-2 rounded-full transition-colors ${wsStatus === "connected"
                                ? "bg-nc-success animate-pulse"
                                : wsStatus === "connecting"
                                    ? "bg-nc-warning animate-pulse"
                                    : "bg-nc-critical"
                            }`}
                    />
                    <span className="text-[10px] text-nc-text-dim hidden lg:block">
                        {wsStatus === "connected" ? "Live" : wsStatus === "connecting" ? "Connecting…" : "Offline"}
                    </span>
                </div>

                {/* Live clock */}
                <div className="hidden md:flex items-center gap-2 px-3 h-8 bg-white/[0.03] border border-white/[0.06] rounded-nc">
                    <span className="w-1.5 h-1.5 rounded-full bg-nc-success animate-pulse-slow" />
                    <span className="text-xs font-mono text-nc-text-secondary tabular-nums">
                        {time.toLocaleTimeString("en-IN", {
                            hour: "2-digit",
                            minute: "2-digit",
                            second: "2-digit",
                            hour12: false,
                        })}
                    </span>
                    <span className="text-[10px] text-nc-text-dim">IST</span>
                </div>

                {/* Last updated + refresh */}
                <button
                    type="button"
                    onClick={() => refetch()}
                    title="Refresh data"
                    aria-label="Refresh data"
                    className={cn(
                        "w-8 h-8 rounded-nc flex items-center justify-center text-nc-text-dim hover:text-nc-text-primary hover:bg-white/5 transition-colors",
                    )}
                >
                    <RefreshCw
                        aria-hidden="true"
                        className={cn("w-3.5 h-3.5", isFetching && "animate-spin text-nc-blue")}
                    />
                    {/* Announce loading state to assistive tech, which cannot
                        perceive the spin animation. */}
                    <span className="sr-only" role="status">
                        {isFetching ? "Refreshing data" : ""}
                    </span>
                </button>

                {/* Alerts bell */}
                <Link
                    href="/dashboard/alerts"
                    aria-label={
                        alertCount > 0
                            ? `Alerts, ${alertCount} unread`
                            : "Alerts"
                    }
                    className="relative w-8 h-8 rounded-nc flex items-center justify-center text-nc-text-dim hover:text-nc-text-primary hover:bg-white/5 transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-nc-blue"
                >
                    <Bell className="w-4 h-4" aria-hidden="true" />
                    {alertCount > 0 && (
                        <span
                            aria-hidden="true"
                            className="absolute -top-0.5 -right-0.5 min-w-[16px] h-4 rounded-full bg-nc-critical text-white text-[9px] font-bold flex items-center justify-center px-0.5"
                        >
                            {alertCount > 9 ? "9+" : alertCount}
                        </span>
                    )}
                </Link>
            </div>
        </header>
    );
}
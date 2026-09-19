"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/store/authStore";
import { useLogout } from "@/hooks/useAuth";
import { useAlerts } from "@/hooks/useAlerts";
import { useQueryClient } from "@tanstack/react-query";
import apiClient from "@/lib/api";
import {
    LayoutDashboard,
    Car,
    Wind,
    Users,
    Brain,
    FlaskConical,
    AlertTriangle,
    Bell,
    BarChart3,
    LineChart,
    Settings,
    LogOut,
    ChevronLeft,
    ChevronRight,
    Activity,
    MapPinned,
} from "lucide-react";

// Define NavItem inline to avoid type import issues
interface NavItem {
    label: string;
    href: string;
    icon: React.ComponentType<{ className?: string }>;
    exact?: boolean;
}

const NAV_ITEMS = [
    {
        group: "Overview",
        items: [
            {
                label: "Command Center",
                href: "/dashboard",
                icon: LayoutDashboard,
                exact: true,
            } as NavItem,
            {
                label: "My City",
                href: "/dashboard/citizen",
                icon: MapPinned,
            } as NavItem,
        ],
    },
    {
        group: "City Intelligence",
        items: [
            { label: "Traffic", href: "/dashboard/traffic", icon: Car } as NavItem,
            { label: "Air Quality", href: "/dashboard/pollution", icon: Wind } as NavItem,
            { label: "Crowd", href: "/dashboard/crowd", icon: Users } as NavItem,
        ],
    },
    {
        group: "AI Engine",
        items: [
            { label: "Predictions", href: "/dashboard/predictions", icon: Brain } as NavItem,
            { label: "Simulations", href: "/dashboard/simulations", icon: FlaskConical } as NavItem,
            { label: "ML Models", href: "/dashboard/models", icon: BarChart3 } as NavItem,
        ],
    },
    {
        group: "Operations",
        items: [
            { label: "Incidents", href: "/dashboard/incidents", icon: AlertTriangle } as NavItem,
            { label: "Alerts", href: "/dashboard/alerts", icon: Bell } as NavItem,
            { label: "Analytics", href: "/dashboard/analytics", icon: LineChart } as NavItem,
        ],
    },
    {
        group: "System",
        items: [
            { label: "Settings", href: "/dashboard/settings", icon: Settings } as NavItem,
        ],
    },
];

export function Sidebar() {
    const [collapsed, setCollapsed] = useState(false);
    const pathname = usePathname();
    const { user } = useAuthStore();
    const logout = useLogout();
    const queryClient = useQueryClient();

    // Get unresolved alerts count for badge
    const { data: alertsData } = useAlerts({ is_resolved: false, limit: 1 });
    const alertCount = alertsData?.total ?? 0;

    const isActive = (href: string, exact?: boolean) => {
        if (exact) return pathname === href;
        return pathname.startsWith(href);
    };

    // NOTE: query keys MUST match the page hooks or the prefetch is wasted.
    const prefetchMerged = () =>
        queryClient.prefetchQuery({
            queryKey: ["incidents", "merged"],
            queryFn: async () => (await apiClient.get("/incidents/merged")).data,
            staleTime: 2 * 60 * 1000,
        });

    const PREFETCH_MAP: Record<string, () => Promise<unknown>> = {
        "/dashboard/citizen": () =>
            queryClient.prefetchQuery({
                queryKey: ["citizen", "home", "koramangala", "whitefield"],
                queryFn: async () =>
                    (await apiClient.get("/citizen/home", {
                        params: { origin: "koramangala", destination: "whitefield" },
                    })).data,
                staleTime: 55 * 1000,
            }),
        "/dashboard/traffic": () =>
            Promise.all([
                queryClient.prefetchQuery({
                    queryKey: ["zones"],
                    queryFn: async () => (await apiClient.get("/zones")).data,
                    staleTime: 5 * 60 * 1000,
                }),
                prefetchMerged(),
            ]),
        "/dashboard/pollution": () =>
            queryClient.prefetchQuery({
                queryKey: ["air-quality", "live"],
                queryFn: async () => (await apiClient.get("/air-quality/live")).data,
                staleTime: 60 * 1000,
            }),
        "/dashboard/incidents": prefetchMerged,
        "/dashboard/alerts": () =>
            queryClient.prefetchQuery({
                queryKey: ["alerts", {}],
                queryFn: async () => (await apiClient.get("/alerts")).data,
                staleTime: 30 * 1000,
            }),
    };

    const handleNavHover = (href: string) => {
        const prefetcher = PREFETCH_MAP[href];
        if (prefetcher) prefetcher(); // fire-and-forget
    };

    return (
        <aside
            className={cn(
                "flex flex-col h-screen bg-[#08080f] border-r border-white/[0.06] transition-all duration-300 ease-in-out flex-shrink-0",
                collapsed ? "w-16" : "w-60"
            )}
        >
            {/* Logo */}
            <div className="flex items-center h-16 px-4 border-b border-white/[0.06] flex-shrink-0">
                <div className="flex items-center gap-3 min-w-0">
                    <div className="w-8 h-8 rounded-nc bg-nc-blue/10 border border-nc-blue/30 flex items-center justify-center flex-shrink-0">
                        <Activity className="w-4 h-4 text-nc-blue" />
                    </div>
                    {!collapsed && (
                        <div className="min-w-0">
                            <p className="text-sm font-display font-bold text-gradient-blue truncate">
                                NeuroCity
                            </p>
                            <p className="text-[10px] text-nc-text-dim truncate">
                                Urban Cognitive Twin
                            </p>
                        </div>
                    )}
                </div>
                <button
                    type="button"
                    aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                    aria-expanded={!collapsed}
                    onClick={() => setCollapsed(!collapsed)}
                    className={cn(
                        "ml-auto w-6 h-6 rounded flex items-center justify-center text-nc-text-dim hover:text-nc-text-primary hover:bg-white/5 transition-colors flex-shrink-0",
                        collapsed && "mx-auto ml-auto"
                    )}
                >
                    {collapsed ? (
                        <ChevronRight className="w-3.5 h-3.5" />
                    ) : (
                        <ChevronLeft className="w-3.5 h-3.5" />
                    )}
                </button>
            </div>

            {/* Navigation */}
            <nav
                aria-label="Main navigation"
                className="flex-1 overflow-y-auto scrollbar-hide py-3 space-y-0.5"
            >
                {NAV_ITEMS.map((group) => (
                    <div key={group.group}>
                        {!collapsed && (
                            <p className="px-4 pt-4 pb-1 text-[10px] font-semibold text-nc-text-dim uppercase tracking-widest">
                                {group.group}
                            </p>
                        )}
                        {collapsed && <div className="h-3" />}
                        {group.items.map((item) => {
                            const active = isActive(item.href, item.exact);
                            const showBadge =
                                item.href === "/dashboard/alerts" && alertCount > 0;

                            return (
                                <Link
                                    key={item.href}
                                    href={item.href}
                                    title={collapsed ? item.label : undefined}
                                    onMouseEnter={() => handleNavHover(item.href)}
                                    className={cn(
                                        "flex items-center gap-3 mx-2 px-2 h-9 rounded-nc text-sm transition-all duration-150 group relative",
                                        active
                                            ? "bg-nc-blue/10 text-nc-blue border border-nc-blue/20"
                                            : "text-nc-text-dim hover:text-nc-text-primary hover:bg-white/5 border border-transparent"
                                    )}
                                >
                                    <item.icon
                                        className={cn(
                                            "w-4 h-4 flex-shrink-0 transition-colors",
                                            active ? "text-nc-blue" : "text-nc-text-dim group-hover:text-nc-text-primary"
                                        )}
                                    />
                                    {!collapsed && (
                                        <span className="truncate font-medium">{item.label}</span>
                                    )}
                                    {showBadge && (
                                        <span
                                            className={cn(
                                                "ml-auto flex-shrink-0 min-w-[18px] h-[18px] rounded-full bg-nc-critical text-white text-[10px] font-bold flex items-center justify-center px-1",
                                                collapsed && "absolute -top-1 -right-1"
                                            )}
                                        >
                                            {alertCount > 99 ? "99+" : alertCount}
                                        </span>
                                    )}
                                </Link>
                            );
                        })}
                    </div>
                ))}
            </nav>

            {/* User section */}
            <div className="border-t border-white/[0.06] p-3 flex-shrink-0">
                <div
                    className={cn(
                        "flex items-center gap-3",
                        collapsed && "justify-center"
                    )}
                >
                    {/* Avatar */}
                    <div className="w-8 h-8 rounded-nc bg-gradient-to-br from-nc-blue/30 to-nc-crowd/30 border border-white/10 flex items-center justify-center flex-shrink-0">
                        <span className="text-[11px] font-bold text-nc-text-primary">
                            {user?.email?.[0]?.toUpperCase() ?? "U"}
                        </span>
                    </div>

                    {!collapsed && (
                        <>
                            <div className="flex-1 min-w-0">
                                <p className="text-xs font-medium text-nc-text-primary truncate">
                                    {user?.full_name ?? user?.email?.split("@")[0] ?? "User"}
                                </p>
                                <p className="text-[10px] text-nc-text-dim truncate capitalize">
                                    {user?.role ?? "viewer"}
                                </p>
                            </div>
                            <button
                                type="button"
                                onClick={() => logout.mutate()}
                                disabled={logout.isPending}
                                title="Sign out"
                                aria-label="Sign out"
                                className="w-7 h-7 rounded flex items-center justify-center text-nc-text-dim hover:text-nc-critical hover:bg-nc-critical/10 transition-colors flex-shrink-0"
                            >
                                <LogOut className="w-3.5 h-3.5" />
                            </button>
                        </>
                    )}
                </div>
            </div>
        </aside>
    );
}
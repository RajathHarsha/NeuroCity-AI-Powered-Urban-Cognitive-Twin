"use client";

import { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import { Badge } from "@/components/ui/Badge";
import { useAuthStore } from "@/store/authStore";
import { getUserDisplayName, getUserInitials } from "@/lib/auth";
import { api } from "@/lib/api";
import { HealthStatus } from "@/types";
import { User, Database, Server, Activity, Shield, Mail } from "lucide-react";
import { APP_VERSION, CITY_NAME } from "@/lib/constants";

export default function SettingsPage() {
    const { user, isAuthenticated } = useAuthStore();
    const [health, setHealth] = useState<HealthStatus | null>(null);
    const [healthLoading, setHealthLoading] = useState(true);

    useEffect(() => {
        api
            .health()
            .then((res) => setHealth(res.data))
            .catch(() => setHealth(null))
            .finally(() => setHealthLoading(false));
    }, []);

    const services = [
        { name: "PostgreSQL", status: health?.services?.postgresql?.status, icon: Database },
        { name: "MongoDB", status: health?.services?.mongodb?.status, icon: Database },
        { name: "Redis", status: health?.services?.redis?.status, icon: Server },
    ];

    return (
        <div className="space-y-6">
            <div>
                <h2 className="text-xl font-display font-bold text-nc-text-primary">
                    Settings
                </h2>
                <p className="text-sm text-nc-text-dim mt-0.5">
                    Account and system configuration
                </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Profile */}
                <Card>
                    <div className="flex items-center gap-2 mb-4">
                        <User className="w-4 h-4 text-nc-text-secondary" />
                        <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest">
                            Profile
                        </h3>
                    </div>
                    {isAuthenticated && user ? (
                        <div className="flex items-center gap-4">
                            <div className="w-14 h-14 rounded-full bg-nc-blue/15 border border-nc-blue/30 flex items-center justify-center text-lg font-bold text-nc-blue">
                                {getUserInitials(user)}
                            </div>
                            <div>
                                <p className="text-base font-semibold text-nc-text-primary">
                                    {getUserDisplayName(user)}
                                </p>
                                <p className="text-xs text-nc-text-dim flex items-center gap-1 mt-0.5">
                                    <Mail className="w-3 h-3" /> {user.email}
                                </p>
                                <Badge variant="purple" size="sm" className="mt-2">
                                    <Shield className="w-3 h-3" /> {user.role}
                                </Badge>
                            </div>
                        </div>
                    ) : (
                        <div className="text-center py-6">
                            <p className="text-sm text-nc-text-secondary">
                                Browsing in read-only mode
                            </p>
                            <p className="text-xs text-nc-text-dim mt-1">
                                Sign in to access account settings
                            </p>
                        </div>
                    )}
                </Card>

                {/* App info */}
                <Card>
                    <div className="flex items-center gap-2 mb-4">
                        <Activity className="w-4 h-4 text-nc-text-secondary" />
                        <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest">
                            Application
                        </h3>
                    </div>
                    <div className="space-y-3">
                        <div className="flex items-center justify-between text-sm">
                            <span className="text-nc-text-dim">Version</span>
                            <span className="text-nc-text-primary font-mono">{APP_VERSION}</span>
                        </div>
                        <div className="flex items-center justify-between text-sm">
                            <span className="text-nc-text-dim">Monitored City</span>
                            <span className="text-nc-text-primary">{CITY_NAME}</span>
                        </div>
                        <div className="flex items-center justify-between text-sm">
                            <span className="text-nc-text-dim">Theme</span>
                            <Badge variant="info" size="sm">Dark (Permanent)</Badge>
                        </div>
                    </div>
                </Card>
            </div>

            <Card>
                <div className="flex items-center justify-between mb-4">
                    <h3 className="text-xs font-semibold text-nc-text-secondary uppercase tracking-widest">
                        System Health
                    </h3>
                    <Badge variant={health ? "success" : "critical"} size="sm" dot>
                        {health ? "Connected" : "Checking..."}
                    </Badge>
                </div>
                {healthLoading ? (
                    <div className="grid grid-cols-3 gap-4">
                        {[...Array(3)].map((_, i) => (
                            <div key={i} className="nc-skeleton h-20 rounded-nc" />
                        ))}
                    </div>
                ) : (
                    <div className="grid grid-cols-3 gap-4">
                        {services.map((svc) => {
                            const Icon = svc.icon;
                            const isHealthy = svc.status === "healthy";
                            return (
                                <div key={svc.name} className="nc-glass rounded-nc p-4 text-center">
                                    <div
                                        className={`w-9 h-9 rounded-nc mx-auto mb-2 flex items-center justify-center ${isHealthy
                                                ? "bg-nc-success/15 border border-nc-success/30"
                                                : "bg-nc-critical/15 border border-nc-critical/30"
                                            }`}
                                    >
                                        <Icon className={`w-4 h-4 ${isHealthy ? "text-nc-success" : "text-nc-critical"}`} />
                                    </div>
                                    <p className="text-xs font-medium text-nc-text-primary">{svc.name}</p>
                                    <p className={`text-[10px] mt-0.5 capitalize ${isHealthy ? "text-nc-success" : "text-nc-critical"}`}>
                                        {svc.status ?? "unreachable"}
                                    </p>
                                </div>
                            );
                        })}
                    </div>
                )}
            </Card>
        </div>
    );
}
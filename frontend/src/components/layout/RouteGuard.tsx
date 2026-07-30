"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/store/authStore";
import { isAuthenticated } from "@/lib/auth";

interface RouteGuardProps {
    children: React.ReactNode;
}

export function RouteGuard({ children }: RouteGuardProps) {
    const router = useRouter();
    const { isAuthenticated: storeAuth } = useAuthStore();

    useEffect(() => {
        // Check both store state and actual token validity
        const hasValidToken = isAuthenticated();
        if (!storeAuth || !hasValidToken) {
            router.replace("/login");
        }
    }, [storeAuth, router]);

    const hasValidToken = isAuthenticated();
    if (!storeAuth || !hasValidToken) {
        return (
            <div className="min-h-screen bg-nc-bg-primary flex items-center justify-center">
                <div className="flex flex-col items-center gap-4">
                    <div className="w-8 h-8 border-2 border-nc-blue border-t-transparent rounded-full animate-spin" />
                    <p className="text-nc-text-dim text-sm">Authenticating...</p>
                </div>
            </div>
        );
    }

    return <>{children}</>;
}
"use client";

import { useState, useEffect } from "react";
import { useWebSocket } from "./useWebSocket";

export interface CityPulse {
    total_flow: number;
    active_alerts: number;
    active_incidents: number;
    avg_aqi: number;
    zones_congested: number;
    timestamp: string;
}

export function useCityPulse() {
    const [pulse, setPulse] = useState<CityPulse | null>(null);

    // FIXED: Pass string "city_pulse", not object
    const { lastMessage, isConnected } = useWebSocket("city_pulse");

    useEffect(() => {
        if (lastMessage && typeof lastMessage === "object") {
            const msg = lastMessage as { type: string; data?: CityPulse };
            if (msg.type === "city_pulse" && msg.data) {
                setPulse(msg.data);
            }
        }
    }, [lastMessage]);

    const wsStatus = isConnected ? "connected" : "offline";

    return { pulse, wsStatus };
}
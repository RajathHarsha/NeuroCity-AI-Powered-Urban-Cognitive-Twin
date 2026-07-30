"use client";

import { useEffect, useRef, useState, useCallback } from "react";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";

export function useWebSocket(channel: string) {
    const [lastMessage, setLastMessage] = useState<unknown | null>(null);
    const [isConnected, setIsConnected] = useState(false);
    const ws = useRef<WebSocket | null>(null);
    const timer = useRef<ReturnType<typeof setTimeout>>();
    const pingTimer = useRef<ReturnType<typeof setInterval>>();

    const connect = useCallback(() => {
        // Prevent multiple connections
        if (ws.current?.readyState === WebSocket.OPEN) return;
        if (ws.current?.readyState === WebSocket.CONNECTING) return;

        try {
            // FIXED: channel is a string, safe to use in URL
            ws.current = new WebSocket(`${WS_URL}/ws`);
        } catch {
            return;
        }

        ws.current.onopen = () => {
            console.log("✅ WebSocket connected");
            setIsConnected(true);
            // Subscribe to channel
            ws.current?.send(JSON.stringify({ subscribe: channel }));

            pingTimer.current = setInterval(() => {
                if (ws.current?.readyState === WebSocket.OPEN) {
                    ws.current.send("ping");
                }
            }, 30000);
        };

        ws.current.onmessage = (e) => {
            try {
                setLastMessage(JSON.parse(e.data));
            }
            catch {
                setLastMessage(e.data);
            }
        };

        ws.current.onclose = () => {
            console.log("🔌 WebSocket closed, reconnecting in 3s...");
            setIsConnected(false);
            clearInterval(pingTimer.current);
            ws.current = null;
            timer.current = setTimeout(connect, 3000);
        };

        ws.current.onerror = (err) => {
            console.error("❌ WebSocket error:", err);
        };
    }, [channel]);

    useEffect(() => {
        connect();
        return () => {
            clearTimeout(timer.current);
            clearInterval(pingTimer.current);
            ws.current?.close();
            ws.current = null;
        };
    }, [connect]);

    return { lastMessage, isConnected };
}
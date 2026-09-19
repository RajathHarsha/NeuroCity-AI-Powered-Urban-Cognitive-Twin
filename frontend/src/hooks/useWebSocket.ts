"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { tokenStorage } from "@/lib/api";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";

/** Reconnect backoff bounds. */
const BASE_RECONNECT_MS = 1_000;
const MAX_RECONNECT_MS = 30_000;

export type WsStatus = "connecting" | "open" | "closed" | "unauthorized";

/**
 * Subscribe to a NeuroCity WebSocket channel.
 *
 * Three things changed from the previous implementation:
 *
 * 1. The socket now authenticates. The endpoint requires a valid access
 *    token; browsers cannot set an Authorization header on a WebSocket, so
 *    the token travels as a query parameter.
 *
 * 2. Keepalives are JSON. The old code sent the bare string "ping", which is
 *    not valid JSON and is rejected by the server's frame parser.
 *
 * 3. Reconnects use exponential backoff with jitter. A fixed 3s retry means
 *    every open dashboard hammers the API in lockstep the moment it restarts.
 */
export function useWebSocket(channel: string) {
    const [lastMessage, setLastMessage] = useState<unknown | null>(null);
    const [status, setStatus] = useState<WsStatus>("closed");

    const ws = useRef<WebSocket | null>(null);
    const reconnectTimer = useRef<ReturnType<typeof setTimeout>>();
    const pingTimer = useRef<ReturnType<typeof setInterval>>();
    const attempts = useRef(0);
    const disposed = useRef(false);

    const cleanupTimers = useCallback(() => {
        clearTimeout(reconnectTimer.current);
        clearInterval(pingTimer.current);
    }, []);

    const connect = useCallback(() => {
        if (disposed.current) return;
        if (
            ws.current?.readyState === WebSocket.OPEN ||
            ws.current?.readyState === WebSocket.CONNECTING
        ) {
            return;
        }

        const token = tokenStorage.getAccessToken();
        if (!token) {
            // No point opening a socket that will be closed with 1008.
            setStatus("unauthorized");
            return;
        }

        setStatus("connecting");

        let socket: WebSocket;
        try {
            socket = new WebSocket(
                `${WS_URL}/ws?token=${encodeURIComponent(token)}`
            );
        } catch {
            setStatus("closed");
            return;
        }
        ws.current = socket;

        socket.onopen = () => {
            attempts.current = 0;
            setStatus("open");
            socket.send(JSON.stringify({ subscribe: channel }));

            pingTimer.current = setInterval(() => {
                if (socket.readyState === WebSocket.OPEN) {
                    // Valid JSON — the server rejects anything else.
                    socket.send(JSON.stringify({ type: "ping" }));
                }
            }, 30_000);
        };

        socket.onmessage = (e) => {
            try {
                setLastMessage(JSON.parse(e.data));
            } catch {
                setLastMessage(e.data);
            }
        };

        socket.onclose = (event) => {
            clearInterval(pingTimer.current);
            ws.current = null;
            if (disposed.current) return;

            // 1008 = policy violation (bad/expired token). Retrying with the
            // same token just loops, so surface it instead.
            if (event.code === 1008) {
                setStatus("unauthorized");
                return;
            }

            setStatus("closed");
            attempts.current += 1;
            const backoff = Math.min(
                MAX_RECONNECT_MS,
                BASE_RECONNECT_MS * 2 ** (attempts.current - 1)
            );
            // Full jitter, so N dashboards do not reconnect in lockstep.
            const delay = Math.random() * backoff;
            reconnectTimer.current = setTimeout(connect, delay);
        };

        socket.onerror = () => {
            // onclose always follows; backoff is handled there.
        };
    }, [channel]);

    useEffect(() => {
        disposed.current = false;
        connect();
        return () => {
            disposed.current = true;
            cleanupTimers();
            ws.current?.close();
            ws.current = null;
        };
    }, [connect, cleanupTimers]);

    return {
        lastMessage,
        isConnected: status === "open",
        status,
    };
}

"use client";

import { memo, useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Video, VideoOff, Maximize2, MapPin } from "lucide-react";
import CCTVCanvas from "./CCTVCanvas";
import type { Camera } from "@/lib/cameras";

type Variant = "grid" | "thumbnail" | "full";

interface Props {
    camera: Camera;
    variant?: Variant;
    onExpand?: () => void;
    className?: string;
}

function useClock() {
    const [clock, setClock] = useState("--:--:--");
    useEffect(() => {
        const tick = () =>
            setClock(new Date().toLocaleTimeString("en-IN", { hour12: false }) + " IST");
        tick();
        const id = setInterval(tick, 1000);
        return () => clearInterval(id);
    }, []);
    return clock;
}

// Simulated vehicle throughput, random-walked every 5s.
function useVehicleCount(active: boolean) {
    const [count, setCount] = useState(() => 30 + Math.floor(Math.random() * 40));
    useEffect(() => {
        if (!active) return;
        const id = setInterval(() => {
            setCount((c) => Math.max(8, Math.min(95, c + Math.round((Math.random() - 0.5) * 22))));
        }, 5000);
        return () => clearInterval(id);
    }, [active]);
    return count;
}

function CCTVFeed({ camera, variant = "grid", onExpand, className }: Props) {
    const clock = useClock();
    const online = camera.online;
    const vehicles = useVehicleCount(online && variant !== "thumbnail");

    // Random "SIGNAL LOST" flicker for online cameras.
    const [signalLost, setSignalLost] = useState(false);
    // Offline cameras occasionally flicker back "online" briefly.
    const [ghostOnline, setGhostOnline] = useState(false);
    const timers = useRef<number[]>([]);

    useEffect(() => {
        timers.current.forEach((t) => clearTimeout(t));
        timers.current = [];

        if (online) {
            const schedule = () => {
                const wait = 12000 + Math.random() * 20000;
                const t1 = window.setTimeout(() => {
                    setSignalLost(true);
                    const t2 = window.setTimeout(() => {
                        setSignalLost(false);
                        schedule();
                    }, 900 + Math.random() * 1200);
                    timers.current.push(t2);
                }, wait);
                timers.current.push(t1);
            };
            schedule();
        } else {
            const schedule = () => {
                const wait = 6000 + Math.random() * 8000;
                const t1 = window.setTimeout(() => {
                    setGhostOnline(true);
                    const t2 = window.setTimeout(() => {
                        setGhostOnline(false);
                        schedule();
                    }, 450 + Math.random() * 400);
                    timers.current.push(t2);
                }, wait);
                timers.current.push(t1);
            };
            schedule();
        }

        return () => {
            timers.current.forEach((t) => clearTimeout(t));
            timers.current = [];
        };
    }, [online]);

    const isThumb = variant === "thumbnail";
    const showScene = online ? true : ghostOnline;
    const activeScene = online ? camera.scene : ghostOnline ? camera.scene : "offline";

    return (
        <div
            className={`relative overflow-hidden bg-black border border-nc-border ${isThumb ? "rounded-md" : "rounded-nc"
                } ${variant === "full" ? "h-full" : "aspect-video"} ${className ?? ""}`}
        >
            {/* Scene */}
            <CCTVCanvas scene={activeScene} running className="absolute inset-0" />

            {/* SIGNAL LOST flicker (online cams) */}
            <AnimatePresence>
                {signalLost && (
                    <motion.div
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        transition={{ duration: 0.15 }}
                        className="absolute inset-0 z-20 flex items-center justify-center"
                    >
                        <CCTVCanvas scene="offline" running className="absolute inset-0" />
                        <span className="relative text-[11px] font-bold tracking-widest text-white/80 bg-black/50 px-2 py-1 rounded">
                            SIGNAL LOST
                        </span>
                    </motion.div>
                )}
            </AnimatePresence>

            {/* Offline: reconnecting overlay */}
            {!online && !ghostOnline && (
                <div className="absolute inset-0 z-10 flex flex-col items-center justify-center gap-1.5">
                    <VideoOff className={`text-nc-text-dim ${isThumb ? "w-4 h-4" : "w-6 h-6"}`} />
                    <span className={`tracking-widest text-nc-text-dim ${isThumb ? "text-[8px]" : "text-[10px]"}`}>
                        NO SIGNAL
                    </span>
                    {!isThumb && (
                        <span className="text-[10px] text-nc-warning animate-pulse">Reconnecting…</span>
                    )}
                </div>
            )}

            {/* Header */}
            <div className="absolute top-0 inset-x-0 z-30 flex items-center justify-between px-2 py-1.5 bg-gradient-to-b from-black/75 to-transparent">
                <span className={`flex items-center gap-1 font-medium text-white/90 ${isThumb ? "text-[9px]" : "text-[10px]"}`}>
                    {showScene ? <Video className="w-3 h-3" /> : <VideoOff className="w-3 h-3" />}
                    {camera.name}
                </span>
                <div className="flex items-center gap-2">
                    {online ? (
                        <span className="flex items-center gap-1 text-[9px] font-bold text-red-400">
                            <span className="w-1.5 h-1.5 rounded-full bg-red-500 animate-pulse" />
                            REC
                        </span>
                    ) : (
                        <span className="text-[9px] font-bold text-nc-text-dim">OFFLINE</span>
                    )}
                    {onExpand && !isThumb && (
                        <button
                            onClick={onExpand}
                            className="text-white/70 hover:text-white transition-colors"
                            title="Expand to CCTV view"
                        >
                            <Maximize2 className="w-3.5 h-3.5" />
                        </button>
                    )}
                </div>
            </div>

            {/* Footer */}
            <div className="absolute bottom-0 inset-x-0 z-30 flex items-center justify-between px-2 py-1 bg-gradient-to-t from-black/75 to-transparent">
                <span className={`font-mono text-white/80 ${isThumb ? "text-[8px]" : "text-[10px]"}`}>
                    {online ? clock : "--:--:--"}
                </span>
                {online && !isThumb && (
                    <span className="text-[10px] font-medium text-nc-blue">Vehicles: {vehicles}</span>
                )}
                {isThumb && (
                    <span className="flex items-center gap-0.5 text-[8px] text-white/60">
                        <MapPin className="w-2.5 h-2.5" /> LIVE
                    </span>
                )}
            </div>
        </div>
    );
}

export default memo(CCTVFeed);

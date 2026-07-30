"use client";

import { useEffect, useRef } from "react";
import { useMap } from "react-leaflet";
import L from "leaflet";

// Major Bengaluru corridors (rough polylines) used to animate simulated
// traffic particles. Each is a list of [lat, lon] vertices.
const CORRIDORS: Array<Array<[number, number]>> = [
    // Outer Ring Road (east) — Silk Board → Marathahalli → Hebbal-ish
    [[12.9172, 77.6228], [12.9352, 77.6270], [12.9560, 77.6970], [12.9860, 77.7100], [13.0350, 77.5970]],
    // Hosur Road — Silk Board → Electronic City
    [[12.9172, 77.6228], [12.8990, 77.6300], [12.8700, 77.6480], [12.8454, 77.6604]],
    // Old Airport Road — MG Road → Whitefield
    [[12.9757, 77.6097], [12.9600, 77.6600], [12.9660, 77.7100], [12.9698, 77.7499]],
    // Central — Hebbal → MG Road
    [[13.0350, 77.5970], [13.0000, 77.5900], [12.9757, 77.6097]],
];

interface Particle {
    corridor: number;
    seg: number;
    t: number; // 0..1 within the current segment
    speed: number;
    color: string;
}

export default function VehicleFlowLayer({ enabled = true }: { enabled?: boolean }) {
    const map = useMap();
    const rafRef = useRef<number>(0);

    useEffect(() => {
        const container = map.getContainer();
        const canvas = document.createElement("canvas");
        canvas.style.cssText =
            "position:absolute;inset:0;pointer-events:none;z-index:250;";
        container.appendChild(canvas);
        const ctx = canvas.getContext("2d");
        if (!ctx) {
            container.removeChild(canvas);
            return;
        }

        const dpr = Math.min(window.devicePixelRatio || 1, 2);
        const resize = () => {
            const s = map.getSize();
            canvas.width = s.x * dpr;
            canvas.height = s.y * dpr;
            canvas.style.width = `${s.x}px`;
            canvas.style.height = `${s.y}px`;
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        };
        resize();
        map.on("resize", resize);

        // seed particles
        const particles: Particle[] = [];
        CORRIDORS.forEach((c, ci) => {
            const n = 10;
            for (let i = 0; i < n; i++) {
                particles.push({
                    corridor: ci,
                    seg: Math.floor(Math.random() * (c.length - 1)),
                    t: Math.random(),
                    speed: 0.006 + Math.random() * 0.01,
                    color: Math.random() > 0.5 ? "rgba(255,255,255,0.9)" : "rgba(255,210,140,0.85)",
                });
            }
        });

        let running = enabled;
        const frame = () => {
            rafRef.current = requestAnimationFrame(frame);
            const s = map.getSize();
            ctx.clearRect(0, 0, s.x, s.y);
            if (!running) return;

            for (const p of particles) {
                const corridor = CORRIDORS[p.corridor];
                p.t += p.speed;
                if (p.t >= 1) {
                    p.t = 0;
                    p.seg = (p.seg + 1) % (corridor.length - 1);
                }
                const a = corridor[p.seg];
                const b = corridor[p.seg + 1];
                const lat = a[0] + (b[0] - a[0]) * p.t;
                const lon = a[1] + (b[1] - a[1]) * p.t;
                const pt = map.latLngToContainerPoint(L.latLng(lat, lon));
                if (pt.x < -10 || pt.y < -10 || pt.x > s.x + 10 || pt.y > s.y + 10) continue;

                ctx.beginPath();
                ctx.fillStyle = p.color;
                ctx.arc(pt.x, pt.y, 1.6, 0, Math.PI * 2);
                ctx.fill();
                // faint glow
                ctx.beginPath();
                ctx.fillStyle = p.color.replace(/[\d.]+\)$/, "0.18)");
                ctx.arc(pt.x, pt.y, 4, 0, Math.PI * 2);
                ctx.fill();
            }
        };
        rafRef.current = requestAnimationFrame(frame);

        return () => {
            running = false;
            cancelAnimationFrame(rafRef.current);
            map.off("resize", resize);
            if (canvas.parentNode) canvas.parentNode.removeChild(canvas);
        };
    }, [map, enabled]);

    return null;
}

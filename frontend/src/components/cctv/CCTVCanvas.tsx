"use client";

/**
 * CCTVCanvas — a self-contained <canvas> that renders a looping, animated
 * "night traffic camera" scene. Each scene type draws a different junction:
 *
 *   highway       → Whitefield ORR   (horizontal headlight/taillight streams)
 *   intersection  → Silk Board       (signal cycle + vehicles stopping)
 *   flyover       → Hebbal           (two elevated decks of flowing traffic)
 *   street        → Koramangala 80ft (parked cars + moving mid-lane traffic)
 *   wideroad      → Electronic City  (wide road + IT-park skyline silhouette)
 *   offline       → static / no-signal noise
 *
 * Film effects (scanline sweep, vignette, grain, flicker) are drawn on-canvas.
 * The component owns its own requestAnimationFrame loop and resizes to its
 * parent via ResizeObserver. No external assets, no network — pure Canvas 2D.
 */

import { useEffect, useRef } from "react";

export type CCTVScene =
    | "highway"
    | "intersection"
    | "flyover"
    | "street"
    | "wideroad"
    | "offline";

interface Vehicle {
    x: number;
    y: number;
    speed: number;
    dir: 1 | -1;
    color: string; // headlight (warm white) or taillight (red)
    size: number;
    lane: number;
    stopped: boolean;
}

interface SceneState {
    vehicles: Vehicle[];
    lightPhase: "red" | "yellow" | "green";
    lightTimer: number;
    scan: number;
    grainSeed: number;
}

interface Props {
    scene: CCTVScene;
    running?: boolean;
    className?: string;
}

const WARM = "rgba(255, 240, 210, 1)";
const RED = "rgba(255, 70, 60, 1)";

function rand(min: number, max: number) {
    return min + Math.random() * (max - min);
}

// ── Scene construction ────────────────────────────────────────
function createScene(scene: CCTVScene, W: number, H: number): SceneState {
    const vehicles: Vehicle[] = [];

    const addLane = (
        count: number,
        y: number,
        dir: 1 | -1,
        color: string,
        speedRange: [number, number],
        sizeRange: [number, number],
        lane: number
    ) => {
        for (let i = 0; i < count; i++) {
            vehicles.push({
                x: rand(0, W),
                y: y + rand(-3, 3),
                speed: rand(speedRange[0], speedRange[1]),
                dir,
                color,
                size: rand(sizeRange[0], sizeRange[1]),
                lane,
                stopped: false,
            });
        }
    };

    if (scene === "highway") {
        addLane(6, H * 0.34, 1, WARM, [60, 110], [2.4, 4], 0);
        addLane(6, H * 0.44, 1, WARM, [50, 95], [2, 3.4], 1);
        addLane(6, H * 0.6, -1, RED, [55, 100], [2.2, 3.6], 2);
        addLane(6, H * 0.7, -1, RED, [45, 85], [2, 3.2], 3);
    } else if (scene === "intersection") {
        addLane(5, H * 0.4, 1, WARM, [40, 80], [2.2, 3.6], 0);
        addLane(5, H * 0.72, -1, RED, [40, 80], [2.2, 3.6], 1);
    } else if (scene === "flyover") {
        addLane(7, H * 0.3, 1, WARM, [70, 120], [2, 3.2], 0);
        addLane(7, H * 0.66, -1, RED, [70, 120], [2, 3.2], 1);
    } else if (scene === "street") {
        addLane(5, H * 0.52, 1, WARM, [30, 60], [2.2, 3.4], 0);
        addLane(5, H * 0.62, -1, RED, [28, 55], [2, 3], 1);
    } else if (scene === "wideroad") {
        addLane(6, H * 0.62, 1, WARM, [45, 90], [2.4, 4], 0);
        addLane(6, H * 0.74, -1, RED, [45, 90], [2.2, 3.6], 1);
    }

    return {
        vehicles,
        lightPhase: "green",
        lightTimer: 0,
        scan: 0,
        grainSeed: Math.random() * 1000,
    };
}

// ── Reusable primitives ───────────────────────────────────────
function glow(ctx: CanvasRenderingContext2D, x: number, y: number, r: number, color: string, a: number) {
    const g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, color.replace("1)", `${a})`));
    g.addColorStop(1, color.replace("1)", "0)"));
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
}

function roadBand(ctx: CanvasRenderingContext2D, W: number, y0: number, y1: number, shade = "#0d1017") {
    ctx.fillStyle = shade;
    ctx.fillRect(0, y0, W, y1 - y0);
}

function dashedLane(ctx: CanvasRenderingContext2D, W: number, y: number, offset: number) {
    ctx.strokeStyle = "rgba(220,220,180,0.18)";
    ctx.lineWidth = 1.4;
    ctx.setLineDash([14, 16]);
    ctx.lineDashOffset = -offset;
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(W, y);
    ctx.stroke();
    ctx.setLineDash([]);
}

// ── Backgrounds ───────────────────────────────────────────────
function drawBackground(ctx: CanvasRenderingContext2D, scene: CCTVScene, W: number, H: number, t: number) {
    // night sky / ambient
    const sky = ctx.createLinearGradient(0, 0, 0, H);
    sky.addColorStop(0, "#0a0e18");
    sky.addColorStop(0.5, "#0b1220");
    sky.addColorStop(1, "#070a12");
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, W, H);

    if (scene === "wideroad") {
        // IT-park skyline silhouette with lit windows
        const base = H * 0.55;
        ctx.fillStyle = "#0e1526";
        let bx = 0;
        let seed = 1;
        while (bx < W) {
            const bw = 26 + ((seed * 37) % 40);
            const bh = 30 + ((seed * 53) % 90);
            ctx.fillRect(bx, base - bh, bw, bh);
            // windows
            for (let wy = base - bh + 6; wy < base - 4; wy += 10) {
                for (let wx = bx + 4; wx < bx + bw - 4; wx += 8) {
                    if ((wx + wy + seed) % 3 === 0) {
                        ctx.fillStyle = "rgba(255,214,120,0.5)";
                        ctx.fillRect(wx, wy, 3, 4);
                    }
                }
            }
            ctx.fillStyle = "#0e1526";
            bx += bw + 6;
            seed++;
        }
        roadBand(ctx, W, base, H, "#0d1119");
    } else if (scene === "flyover") {
        // two elevated decks
        roadBand(ctx, W, H * 0.24, H * 0.44, "#0e131d");
        roadBand(ctx, W, H * 0.6, H * 0.8, "#0c1017");
        ctx.fillStyle = "rgba(0,0,0,0.4)";
        ctx.fillRect(0, H * 0.44, W, H * 0.16); // gap shadow between decks
    } else if (scene === "intersection") {
        roadBand(ctx, W, H * 0.3, H * 0.82, "#0d1017");
        // cross road
        ctx.fillStyle = "#0d1017";
        ctx.fillRect(W * 0.42, 0, W * 0.16, H);
    } else if (scene === "street") {
        roadBand(ctx, W, H * 0.44, H * 0.72, "#0e1119");
        // parked cars along both curbs
        for (let i = 0; i < 7; i++) {
            const px = 20 + i * (W / 7);
            ctx.fillStyle = "rgba(70,80,100,0.5)";
            ctx.fillRect(px, H * 0.4, 26, 9);
            ctx.fillRect(px + 10, H * 0.74, 26, 9);
        }
    } else if (scene === "highway") {
        roadBand(ctx, W, H * 0.28, H * 0.78, "#0c0f16");
    }
}

// ── Main per-frame render ─────────────────────────────────────
export default function CCTVCanvas({ scene, running = true, className }: Props) {
    const canvasRef = useRef<HTMLCanvasElement>(null);
    const rafRef = useRef<number>(0);
    const stateRef = useRef<SceneState | null>(null);

    useEffect(() => {
        const canvas = canvasRef.current;
        if (!canvas) return;
        const ctx = canvas.getContext("2d");
        if (!ctx) return;

        let W = 0;
        let H = 0;
        const dpr = Math.min(window.devicePixelRatio || 1, 2);

        const resize = () => {
            const r = canvas.getBoundingClientRect();
            W = Math.max(1, Math.floor(r.width));
            H = Math.max(1, Math.floor(r.height));
            canvas.width = W * dpr;
            canvas.height = H * dpr;
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            stateRef.current = createScene(scene, W, H);
        };

        const ro = new ResizeObserver(resize);
        ro.observe(canvas);
        resize();

        let last = performance.now();

        const frame = (t: number) => {
            rafRef.current = requestAnimationFrame(frame);
            const st = stateRef.current;
            if (!st || !running) {
                last = t;
                return;
            }
            const dt = Math.min(48, t - last) / 16.67; // in ~frames
            last = t;

            if (scene === "offline") {
                drawOffline(ctx, W, H, t);
                return;
            }

            drawBackground(ctx, scene, W, H, t);

            // lane dashes (animated)
            const off = (t / 30) % 30;
            if (scene === "highway") {
                [0.31, 0.53, 0.65, 0.77].forEach((f) => dashedLane(ctx, W, H * f, off));
            } else if (scene === "flyover") {
                [0.27, 0.63].forEach((f) => dashedLane(ctx, W, H * f, off));
            } else if (scene === "wideroad") {
                [0.68].forEach((f) => dashedLane(ctx, W, H * f, off));
            } else if (scene === "street") {
                dashedLane(ctx, W, H * 0.58, off);
            }

            // traffic-signal cycle for the intersection
            if (scene === "intersection") {
                st.lightTimer += dt;
                const cycle = { green: 180, yellow: 40, red: 160 };
                const dur = cycle[st.lightPhase];
                if (st.lightTimer > dur) {
                    st.lightTimer = 0;
                    st.lightPhase =
                        st.lightPhase === "green" ? "yellow" : st.lightPhase === "yellow" ? "red" : "green";
                }
                drawSignal(ctx, W, H, st.lightPhase);
            }

            // vehicles
            const stopLine = W * 0.4;
            for (const v of st.vehicles) {
                // intersection stopping logic
                if (scene === "intersection" && (st.lightPhase === "red" || st.lightPhase === "yellow")) {
                    const approaching = v.dir === 1 ? v.x < stopLine && v.x > stopLine - 90 : false;
                    v.stopped = approaching;
                } else {
                    v.stopped = false;
                }
                if (!v.stopped) v.x += v.dir * v.speed * dt * 0.35;

                // wrap
                if (v.dir === 1 && v.x > W + 20) v.x = -20;
                if (v.dir === -1 && v.x < -20) v.x = W + 20;

                // trail + light
                const trailLen = v.size * 6;
                const tg = ctx.createLinearGradient(v.x - v.dir * trailLen, v.y, v.x, v.y);
                tg.addColorStop(0, v.color.replace("1)", "0)"));
                tg.addColorStop(1, v.color.replace("1)", "0.5)"));
                ctx.strokeStyle = tg;
                ctx.lineWidth = v.size * 1.3;
                ctx.beginPath();
                ctx.moveTo(v.x - v.dir * trailLen, v.y);
                ctx.lineTo(v.x, v.y);
                ctx.stroke();

                glow(ctx, v.x, v.y, v.size * 3.2, v.color, 0.9);
                ctx.fillStyle = v.color;
                ctx.beginPath();
                ctx.arc(v.x, v.y, v.size * 0.7, 0, Math.PI * 2);
                ctx.fill();
            }

            drawFilmEffects(ctx, W, H, t, st);
        };

        rafRef.current = requestAnimationFrame(frame);
        return () => {
            cancelAnimationFrame(rafRef.current);
            ro.disconnect();
        };
    }, [scene, running]);

    return (
        <canvas
            ref={canvasRef}
            className={className}
            style={{ width: "100%", height: "100%", display: "block" }}
        />
    );
}

// ── Signal head ───────────────────────────────────────────────
function drawSignal(ctx: CanvasRenderingContext2D, W: number, H: number, phase: "red" | "yellow" | "green") {
    const x = W * 0.4 - 16;
    const y = H * 0.2;
    ctx.fillStyle = "#05070c";
    ctx.fillRect(x - 6, y - 4, 14, 40);
    const map = {
        red: { rgba: "rgba(255, 59, 48, 1)", hex: "#ff3b30", oy: 6 },
        yellow: { rgba: "rgba(255, 204, 0, 1)", hex: "#ffcc00", oy: 18 },
        green: { rgba: "rgba(34, 197, 94, 1)", hex: "#22c55e", oy: 30 },
    } as const;
    const { rgba, hex, oy } = map[phase];
    glow(ctx, x + 1, y + oy, 12, rgba, 0.9);
    ctx.fillStyle = hex;
    ctx.beginPath();
    ctx.arc(x + 1, y + oy, 4, 0, Math.PI * 2);
    ctx.fill();
}

// ── Film effects: vignette, scanline sweep, grain, flicker ────
function drawFilmEffects(ctx: CanvasRenderingContext2D, W: number, H: number, t: number, st: SceneState) {
    // vignette
    const vg = ctx.createRadialGradient(W / 2, H / 2, H * 0.2, W / 2, H / 2, H * 0.85);
    vg.addColorStop(0, "rgba(0,0,0,0)");
    vg.addColorStop(1, "rgba(0,0,0,0.55)");
    ctx.fillStyle = vg;
    ctx.fillRect(0, 0, W, H);

    // moving scanline
    st.scan = (st.scan + 1.4) % (H + 60);
    const sy = st.scan - 30;
    const sg = ctx.createLinearGradient(0, sy, 0, sy + 60);
    sg.addColorStop(0, "rgba(120,200,255,0)");
    sg.addColorStop(0.5, "rgba(120,200,255,0.06)");
    sg.addColorStop(1, "rgba(120,200,255,0)");
    ctx.fillStyle = sg;
    ctx.fillRect(0, sy, W, 60);

    // horizontal CRT lines
    ctx.fillStyle = "rgba(0,0,0,0.10)";
    for (let y = 0; y < H; y += 3) ctx.fillRect(0, y, W, 1);

    // sparse grain
    ctx.fillStyle = "rgba(255,255,255,0.05)";
    for (let i = 0; i < 40; i++) {
        ctx.fillRect(Math.random() * W, Math.random() * H, 1, 1);
    }

    // occasional brightness flicker
    const flick = Math.sin(t / 90) * 0.5 + Math.random() * 0.04;
    if (flick > 0.48) {
        ctx.fillStyle = "rgba(255,255,255,0.03)";
        ctx.fillRect(0, 0, W, H);
    }
}

// ── Offline / no-signal static ────────────────────────────────
function drawOffline(ctx: CanvasRenderingContext2D, W: number, H: number, t: number) {
    ctx.fillStyle = "#05070c";
    ctx.fillRect(0, 0, W, H);
    // TV static
    const cell = 3;
    for (let y = 0; y < H; y += cell) {
        for (let x = 0; x < W; x += cell) {
            const v = Math.random();
            if (v > 0.86) {
                ctx.fillStyle = `rgba(255,255,255,${(v - 0.86) * 1.2})`;
                ctx.fillRect(x, y, cell, cell);
            }
        }
    }
    // rolling distortion band
    const by = (t / 12) % H;
    ctx.fillStyle = "rgba(255,255,255,0.05)";
    ctx.fillRect(0, by, W, 14);
    // scanlines
    ctx.fillStyle = "rgba(0,0,0,0.25)";
    for (let y = 0; y < H; y += 3) ctx.fillRect(0, y, W, 1);
}

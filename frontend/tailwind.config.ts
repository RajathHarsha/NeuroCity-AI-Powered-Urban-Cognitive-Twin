import type { Config } from "tailwindcss";

const config: Config = {
    darkMode: ["class"],
    content: [
        "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
        "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
        "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
    ],
    theme: {
        extend: {
            colors: {
                // NeuroCity Design System — every color has semantic meaning
                // Dark backgrounds
                "nc-bg-primary": "#060612",
                "nc-bg-secondary": "#0a0a1a",
                "nc-bg-card": "#0d0d20",
                "nc-bg-glass": "rgba(13, 13, 32, 0.7)",

                // Accent — electric blue (AI, predictions, primary actions)
                "nc-blue": "#00d4ff",
                "nc-blue-dim": "#00a8cc",
                "nc-blue-glow": "rgba(0, 212, 255, 0.15)",

                // Traffic — amber/orange (vehicles, congestion, flow)
                "nc-traffic": "#f59e0b",
                "nc-traffic-dim": "#d97706",
                "nc-traffic-glow": "rgba(245, 158, 11, 0.15)",

                // Pollution — green (air quality, PM2.5, environment)
                "nc-pollution": "#10b981",
                "nc-pollution-dim": "#059669",
                "nc-pollution-glow": "rgba(16, 185, 129, 0.15)",

                // Crowd — purple (people density, events, pedestrians)
                "nc-crowd": "#8b5cf6",
                "nc-crowd-dim": "#7c3aed",
                "nc-crowd-glow": "rgba(139, 92, 246, 0.15)",

                // Prediction — cyan (forecasts, ML output, future)
                "nc-prediction": "#06b6d4",
                "nc-prediction-dim": "#0891b2",
                "nc-prediction-glow": "rgba(6, 182, 212, 0.15)",

                // Simulation — pink/magenta (scenarios, what-if)
                "nc-simulation": "#ec4899",
                "nc-simulation-dim": "#db2777",
                "nc-simulation-glow": "rgba(236, 72, 153, 0.15)",

                // Status colors
                "nc-success": "#22c55e",
                "nc-warning": "#f59e0b",
                "nc-critical": "#ef4444",
                "nc-emergency": "#dc2626",

                // Text
                "nc-text-primary": "#f0f4ff",
                "nc-text-secondary": "#94a3b8",
                "nc-text-dim": "#475569",

                // Borders
                "nc-border": "rgba(255, 255, 255, 0.08)",
                "nc-border-bright": "rgba(255, 255, 255, 0.15)",
            },
            fontFamily: {
                sans: ["var(--font-inter)", "system-ui", "sans-serif"],
                mono: ["var(--font-jetbrains)", "Menlo", "monospace"],
                display: ["var(--font-outfit)", "system-ui", "sans-serif"],
            },
            backgroundImage: {
                "grid-pattern":
                    "linear-gradient(rgba(0,212,255,0.03) 1px, transparent 1px), linear-gradient(90deg, rgba(0,212,255,0.03) 1px, transparent 1px)",
                "glow-radial":
                    "radial-gradient(ellipse at center, rgba(0,212,255,0.15) 0%, transparent 70%)",
                "hero-gradient":
                    "radial-gradient(ellipse 80% 50% at 50% -20%, rgba(0,212,255,0.15) 0%, transparent 60%)",
            },
            backgroundSize: {
                "grid-size": "40px 40px",
            },
            animation: {
                "pulse-slow": "pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite",
                "pulse-glow": "pulseGlow 2s ease-in-out infinite",
                "float": "float 6s ease-in-out infinite",
                "scan": "scan 2s linear infinite",
                "spin-slow": "spin 8s linear infinite",
                "count-up": "countUp 1s ease-out forwards",
            },
            keyframes: {
                pulseGlow: {
                    "0%, 100%": { opacity: "0.6", transform: "scale(1)" },
                    "50%": { opacity: "1", transform: "scale(1.05)" },
                },
                float: {
                    "0%, 100%": { transform: "translateY(0px)" },
                    "50%": { transform: "translateY(-10px)" },
                },
                scan: {
                    "0%": { transform: "translateY(-100%)" },
                    "100%": { transform: "translateY(100vh)" },
                },
                countUp: {
                    from: { opacity: "0", transform: "translateY(10px)" },
                    to: { opacity: "1", transform: "translateY(0)" },
                },
            },
            boxShadow: {
                "nc-blue": "0 0 20px rgba(0,212,255,0.3)",
                "nc-blue-lg": "0 0 40px rgba(0,212,255,0.4)",
                "nc-traffic": "0 0 20px rgba(245,158,11,0.3)",
                "nc-pollution": "0 0 20px rgba(16,185,129,0.3)",
                "nc-crowd": "0 0 20px rgba(139,92,246,0.3)",
                "nc-card": "0 4px 24px rgba(0,0,0,0.4), inset 0 1px 0 rgba(255,255,255,0.05)",
                "nc-glass": "0 8px 32px rgba(0,0,0,0.5), inset 0 1px 0 rgba(255,255,255,0.1)",
            },
            backdropBlur: {
                xs: "2px",
            },
            borderRadius: {
                "nc": "12px",
                "nc-lg": "16px",
                "nc-xl": "20px",
            },
        },
    },
    plugins: [],
};

export default config;
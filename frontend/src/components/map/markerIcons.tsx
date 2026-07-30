import L from "leaflet";

// Build a Leaflet DivIcon per incident type. Shapes + glyphs match the legend:
//   accident      → red pulsing circle (🚑)
//   congestion    → orange triangle    (🚗)
//   road_closure  → amber diamond      (🚧)
//   construction  → purple square      (🚧 cone)
//   default       → slate dot
// Severity scales the marker size a touch.

interface IconSpec {
    color: string;
    glyph: string;
    shape: "circle" | "triangle" | "diamond" | "square";
    pulse?: boolean;
}

const SPECS: Record<string, IconSpec> = {
    accident: { color: "#ef4444", glyph: "🚑", shape: "circle", pulse: true },
    congestion: { color: "#f97316", glyph: "🚗", shape: "triangle" },
    road_closure: { color: "#eab308", glyph: "🚧", shape: "diamond" },
    construction: { color: "#8b5cf6", glyph: "🚧", shape: "square" },
    flood: { color: "#06b6d4", glyph: "🌊", shape: "circle" },
    default: { color: "#94a3b8", glyph: "⚠️", shape: "circle" },
};

function shapeStyle(shape: IconSpec["shape"], color: string, size: number): string {
    const base = `width:${size}px;height:${size}px;display:flex;align-items:center;justify-content:center;box-shadow:0 0 10px ${color}aa,0 2px 6px rgba(0,0,0,0.6);border:1.5px solid rgba(255,255,255,0.85);`;
    switch (shape) {
        case "triangle":
            // rounded-corner square rotated is hard; use a circle-ish badge with colored bg
            return `${base}background:${color};border-radius:6px;`;
        case "diamond":
            return `${base}background:${color};border-radius:6px;transform:rotate(45deg);`;
        case "square":
            return `${base}background:${color};border-radius:3px;`;
        case "circle":
        default:
            return `${base}background:${color};border-radius:50%;`;
    }
}

export function incidentDivIcon(type: string | undefined, severity: number): L.DivIcon {
    const spec = SPECS[type ?? "default"] ?? SPECS.default;
    const size = 26 + Math.min(severity ?? 1, 5) * 2;
    const glyphRotate = spec.shape === "diamond" ? "transform:rotate(-45deg);" : "";
    const pulseRing = spec.pulse
        ? `<span class="nc-pin-pulse" style="--pin:${spec.color}"></span>`
        : "";
    const html = `
        <div class="nc-pin-wrap" style="width:${size}px;height:${size}px;">
            ${pulseRing}
            <div style="${shapeStyle(spec.shape, spec.color, size)}">
                <span style="font-size:${Math.round(size * 0.5)}px;line-height:1;${glyphRotate}">${spec.glyph}</span>
            </div>
        </div>`;
    return L.divIcon({
        html,
        className: "nc-pin",
        iconSize: [size, size],
        iconAnchor: [size / 2, size / 2],
        popupAnchor: [0, -size / 2],
    });
}

"use client";

import { useId } from "react";
import { Radio, Brain, FlaskConical, Clock } from "lucide-react";
import {
    PROVENANCE_META,
    type Provenance,
    type ProvenanceSource,
} from "@/lib/provenance";
import { cn } from "@/lib/utils";

const ICONS: Record<ProvenanceSource, React.ComponentType<{ className?: string }>> = {
    measured: Radio,
    inferred: Brain,
    simulated: FlaskConical,
    stale: Clock,
};

interface Props {
    source: ProvenanceSource;
    origin?: string;
    confidence?: number | null;
    size?: "sm" | "md";
    showLabel?: boolean;
    className?: string;
}

/**
 * Badge stating where a value came from.
 *
 * Deliberately encodes provenance in THREE independent channels -- icon,
 * text and colour -- so it survives colour-blindness and greyscale printing.
 * Colour alone would fail WCAG 1.4.1 (Use of Color), and this is exactly the
 * distinction an operator must not miss.
 */
export function ProvenanceBadge({
    source,
    origin,
    confidence,
    size = "sm",
    showLabel = true,
    className,
}: Props) {
    const meta = PROVENANCE_META[source];
    const Icon = ICONS[source];
    const tooltipId = useId();

    const description = [
        meta.description,
        origin ? `Source: ${origin}.` : null,
        typeof confidence === "number"
            ? `Model confidence ${Math.round(confidence * 100)}%.`
            : null,
    ]
        .filter(Boolean)
        .join(" ");

    return (
        <span
            className={cn(
                "inline-flex items-center gap-1 rounded font-medium border",
                size === "sm"
                    ? "text-[10px] px-1.5 py-0.5"
                    : "text-xs px-2 py-1",
                className
            )}
            style={{
                color: meta.color,
                borderColor: `${meta.color}55`,
                background: `${meta.color}12`,
            }}
            aria-describedby={tooltipId}
        >
            <Icon className={size === "sm" ? "w-2.5 h-2.5" : "w-3 h-3"} />
            {showLabel && <span>{meta.short}</span>}
            {/* Visually hidden, but read by assistive tech and available to
                anyone who cannot interpret the icon or colour. */}
            <span id={tooltipId} className="sr-only">
                {meta.label}. {description}
            </span>
        </span>
    );
}

/**
 * Legend explaining every provenance state.
 *
 * Worth showing once per screen that mixes measured and simulated values --
 * which, in this product, is every screen.
 */
export function ProvenanceLegend({ className }: { className?: string }) {
    const order: ProvenanceSource[] = [
        "measured",
        "inferred",
        "simulated",
        "stale",
    ];
    return (
        <div
            className={cn("flex flex-wrap items-center gap-3", className)}
            role="group"
            aria-label="Data provenance legend"
        >
            {order.map((s) => (
                <span key={s} className="inline-flex items-center gap-1.5">
                    <ProvenanceBadge source={s} />
                    <span className="text-[10px] text-nc-text-dim">
                        {PROVENANCE_META[s].description}
                    </span>
                </span>
            ))}
        </div>
    );
}

/** Convenience wrapper when a full Provenance object is available. */
export function ProvenanceTag({
    provenance,
    ...rest
}: { provenance: Provenance } & Omit<
    Props,
    "source" | "origin" | "confidence"
>) {
    return (
        <ProvenanceBadge
            source={provenance.source}
            origin={provenance.origin}
            confidence={provenance.confidence}
            {...rest}
        />
    );
}

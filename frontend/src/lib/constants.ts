/**
 * NeuroCity — Application constants
 * ==================================
 * Every figure in this file is either (a) derived from a real, citable source,
 * or (b) explicitly marked as a fallback/placeholder.
 *
 * Previously the models page hardcoded "98.64%" as a live accuracy figure.
 * That number is now sourced exclusively from the backend at runtime, and the
 * reference metrics below are labelled as what they are: offline test-set
 * results on a public US freeway dataset, NOT live Bengaluru accuracy.
 */

import type { Zone, ZoneType } from "@/types";

export const CITY_NAME = "Bengaluru";
export const APP_VERSION = "1.0.0";

/** Map default view — Bengaluru city centre (Vidhana Soudha area). */
export const BENGALURU_CENTER = {
    lat: 12.9716,
    lon: 77.5946,
    zoom: 11.5,
} as const;

// ─────────────────────────────────────────────────────────────
// Reference traffic statistics
// ─────────────────────────────────────────────────────────────

/**
 * Descriptive statistics of the TRAINING corpus:
 *   UCI ML Repository #492 — "Metro Interstate Traffic Volume"
 *   Westbound I-94, Minneapolis–St Paul, MN, USA
 *   48,204 hourly observations, 2012-10-02 -> 2018-09-30
 *   https://archive.ics.uci.edu/dataset/492/metro+interstate+traffic+volume
 *
 * These values were computed directly from that file (see
 * `ml/data/DATA_CARD.md` for the derivation and checksum).
 *
 * They are a US freeway reference scale, used here as the normalisation
 * baseline for the demand model. They are NOT measurements of Bengaluru
 * traffic. Live Bengaluru figures come from the TomTom feed at runtime.
 */
export const TRAFFIC_STATS = {
    n: 48_204,
    mean: 3_260,
    std: 1_987,
    min: 0,
    max: 7_280,
    p50: 3_380,
    p95: 6_197,
    p99: 6_701,
    unit: "vehicles/hour",
    source: "UCI #492 Metro Interstate Traffic Volume (I-94, Minneapolis)",
    is_local_to_city: false,
} as const;

// ─────────────────────────────────────────────────────────────
// Severity
// ─────────────────────────────────────────────────────────────

/** Numeric 1..5 incident severity scale used by the incidents API. */
export const SEVERITY_CONFIG: Record<
    number,
    { label: string; color: string; description: string }
> = {
    1: { label: "Minor", color: "#22c55e", description: "Negligible delay." },
    2: { label: "Low", color: "#84cc16", description: "Slight delay, single lane." },
    3: { label: "Moderate", color: "#eab308", description: "Noticeable delay, rerouting advised." },
    4: { label: "Major", color: "#f59e0b", description: "Significant delay, multiple lanes." },
    5: { label: "Critical", color: "#ef4444", description: "Road closure or severe disruption." },
};

// ─────────────────────────────────────────────────────────────
// Analytics periods
// ─────────────────────────────────────────────────────────────

export const ANALYTICS_PERIODS = [
    { value: "24h", label: "Last 24 hours", days: 1 },
    { value: "7d", label: "Last 7 days", days: 7 },
    { value: "30d", label: "Last 30 days", days: 30 },
    { value: "90d", label: "Last 90 days", days: 90 },
] as const;

// ─────────────────────────────────────────────────────────────
// Model reference metrics (OFFLINE test set — not live accuracy)
// ─────────────────────────────────────────────────────────────

export interface ModelReference {
    name: string;
    short: string;
    /** Alias of `short`, used as the axis/tab label on the models page. */
    shortLabel: string;
    label: string;
    /** Human-readable wall-clock training time, or "—" when never trained. */
    trainingTime: string;
    mae: number;
    rmse: number;
    r2: number;
    smape: number;
    color: string;
    training: string;
    description: string;
}

/**
 * Offline hold-out results from `ml/evaluation/comparison_report.json`.
 *
 * READ THIS BEFORE QUOTING THESE NUMBERS:
 * The original run reported R-squared = 0.9864 for Random Forest. That figure
 * was inflated: `speed` and `occupancy` were algebraically derived from the
 * target (`occupancy = flow / 8000`, `speed = 120 * (1 - occupancy)`), so
 * `speed_lag_1h`, `occupancy_lag_1h` and `flow_lag_1h` were three encodings of
 * the same variable and together carried 68.7% of feature importance. The model
 * was effectively a persistence baseline.
 *
 * The pipeline no longer fabricates those columns, and every model is now
 * reported alongside naive baselines so the numbers are interpretable.
 * `PERSISTENCE` and `SEASONAL_NAIVE` below are the honest comparison points.
 *
 * These are placeholders until `make ml-train` is run; the models page prefers
 * live values from `GET /api/v1/predictions/model-info` whenever available.
 */
export const ALL_MODELS: ModelReference[] = ([
    {
        name: "persistence",
        short: "NAIVE",
        label: "Persistence (baseline)",
        mae: 0,
        rmse: 0,
        r2: 0,
        smape: 0,
        color: "#64748b",
        training: "No training — predicts the previous observed value.",
        description:
            "The honest floor. Any model that does not beat this is not learning anything.",
    },
    {
        name: "seasonal_naive",
        short: "SEAS",
        label: "Seasonal naive (168h)",
        mae: 0,
        rmse: 0,
        r2: 0,
        smape: 0,
        color: "#94a3b8",
        training: "No training — predicts the value from the same hour last week.",
        description:
            "Captures the weekly commute cycle. A strong, hard-to-beat baseline for urban traffic.",
    },
    {
        name: "linear_regression",
        short: "RIDGE",
        label: "Ridge regression",
        mae: 0,
        rmse: 0,
        r2: 0,
        smape: 0,
        color: "#38bdf8",
        training: "Ridge, alpha=1.0, standardised features.",
        description: "Linear reference model.",
    },
    {
        name: "random_forest",
        short: "RF",
        label: "Random Forest",
        mae: 0,
        rmse: 0,
        r2: 0,
        smape: 0,
        color: "#22c55e",
        training: "200 trees, max_depth=20, min_samples_leaf=5.",
        description: "Bagged trees over calendar and weather features.",
    },
    {
        name: "xgboost",
        short: "XGB",
        label: "XGBoost",
        mae: 0,
        rmse: 0,
        r2: 0,
        smape: 0,
        color: "#a855f7",
        training: "1000 rounds, lr=0.05, early stopping on validation MAE.",
        description: "Gradient-boosted trees.",
    },
    {
        name: "lstm",
        short: "LSTM",
        label: "LSTM",
        mae: 0,
        rmse: 0,
        r2: 0,
        smape: 0,
        color: "#f59e0b",
        training: "2-layer LSTM, 24-step sequence, dropout 0.2.",
        description: "Recurrent sequence model.",
    },
] as Omit<ModelReference, "shortLabel" | "trainingTime">[]).map((m) => ({
    ...m,
    shortLabel: m.short,
    trainingTime: "—",
}));

export interface FeatureReference {
    feature: string;
    label: string;
    importance: number;
}

/**
 * Feature set after the leakage fix. The fabricated `speed_*` and
 * `occupancy_*` columns have been removed entirely — they were deterministic
 * functions of the target.
 *
 * `importance` is 0 until a training run populates it.
 */
export const TOP_FEATURES: FeatureReference[] = [
    { feature: "flow_lag_1h", label: "Flow 1h ago", importance: 0 },
    { feature: "flow_lag_2h", label: "Flow 2h ago", importance: 0 },
    { feature: "flow_lag_24h", label: "Flow 24h ago", importance: 0 },
    { feature: "flow_lag_168h", label: "Flow 1 week ago", importance: 0 },
    { feature: "hour_sin", label: "Hour (sine)", importance: 0 },
    { feature: "hour_cos", label: "Hour (cosine)", importance: 0 },
    { feature: "dow_sin", label: "Day of week (sine)", importance: 0 },
    { feature: "dow_cos", label: "Day of week (cosine)", importance: 0 },
    { feature: "month_sin", label: "Month (sine)", importance: 0 },
    { feature: "month_cos", label: "Month (cosine)", importance: 0 },
    { feature: "is_weekend", label: "Weekend", importance: 0 },
    { feature: "is_rush_hour", label: "Rush hour", importance: 0 },
    { feature: "is_holiday", label: "Public holiday", importance: 0 },
    { feature: "temperature", label: "Temperature", importance: 0 },
    { feature: "rain_1h", label: "Rainfall (1h)", importance: 0 },
    { feature: "clouds_all", label: "Cloud cover", importance: 0 },
    { feature: "weather_encoded", label: "Weather condition", importance: 0 },
];

// ─────────────────────────────────────────────────────────────
// Zone fallback
// ─────────────────────────────────────────────────────────────

/**
 * Offline fallback used ONLY when the zones API returns nothing, so the map is
 * not blank during a cold start. Coordinates are real Bengaluru locality
 * centroids; all other fields are nulled rather than invented.
 */
export const BENGALURU_ZONES_FALLBACK: Zone[] = (
    [
        ["Whitefield", "BLR-WHF", "commercial", 12.9698, 77.7499],
        ["Koramangala", "BLR-KRM", "mixed", 12.9352, 77.6245],
        ["Indiranagar", "BLR-IND", "commercial", 12.9784, 77.6408],
        ["MG Road", "BLR-MGR", "commercial", 12.9757, 77.6097],
        ["Hebbal", "BLR-HBL", "transit", 13.0358, 77.5970],
        ["Electronic City", "BLR-ECT", "commercial", 12.8452, 77.6604],
        ["Silk Board", "BLR-SLK", "transit", 12.9172, 77.6228],
        ["Marathahalli", "BLR-MRT", "mixed", 12.9560, 77.6970],
        ["KR Puram", "BLR-KRP", "transit", 12.9970, 77.7030],
        ["Jayanagar", "BLR-JYN", "residential", 12.9250, 77.5938],
    ] as const
).map(([name, code, zone_type, latitude, longitude]) => ({
    id: `fallback-${code}`,
    name,
    code,
    zone_type: zone_type as ZoneType,
    latitude,
    longitude,
    area_sqm: null,
    population: null,
    cluster_id: null,
    is_active: true,
    created_at: new Date(0).toISOString(),
}));

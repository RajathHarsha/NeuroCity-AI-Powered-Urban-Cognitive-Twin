// NeuroCity API Type Definitions
// Matches exactly what the FastAPI backend returns
// Verified against live API responses from your backend

// ─────────────────────────────────────────────────────────────
// Auth Types
// ─────────────────────────────────────────────────────────────

export interface LoginRequest {
    email: string;
    password: string;
}

export interface TokenResponse {
    access_token: string;
    refresh_token: string;
    token_type: string;
    expires_in: number;
    user_id: string;
    email: string;
    role: UserRole;
}

export interface RefreshRequest {
    refresh_token: string;
}

export type UserRole = "admin" | "planner" | "viewer" | "emergency";

// ─────────────────────────────────────────────────────────────
// User Types
// ─────────────────────────────────────────────────────────────

export interface User {
    id: string;
    email: string;
    full_name: string | null;
    role: UserRole;
    city_code: string | null;
    is_active: boolean;
    is_verified: boolean;
    last_login_at: string | null;
    created_at: string;
}

// ─────────────────────────────────────────────────────────────
// Zone Types — matches backend ZoneResponse exactly
// ─────────────────────────────────────────────────────────────

export type ZoneType =
    | "residential"
    | "commercial"
    | "transit"
    | "market"
    | "park"
    | "hospital"
    | "mixed";

export interface Zone {
    id: string;
    name: string;
    code: string;
    zone_type: ZoneType;
    latitude: number;
    longitude: number;
    area_sqm: number | null;
    population: number | null;
    cluster_id: number | null;
    is_active: boolean;
    created_at: string;
}

export interface ZoneListResponse {
    total: number;
    zones: Zone[];
}

export interface ZoneMetrics {
    zone_id: string;
    zone_name: string;
    current_flow: number | null;
    current_pm25: number | null;
    current_crowd_density: number | null;
    active_incidents: number;
    sensor_count: number;
    last_updated: string | null;
}

// ─────────────────────────────────────────────────────────────
// Sensor Types
// ─────────────────────────────────────────────────────────────

export type SensorType =
    | "traffic"
    | "air_quality"
    | "crowd"
    | "noise"
    | "weather";

export interface Sensor {
    id: string;
    zone_id: string;
    station_code: string;
    sensor_type: SensorType;
    latitude: number;
    longitude: number;
    manufacturer: string | null;
    model_number: string | null;
    is_active: boolean;
    last_reading_at: string | null;
    created_at: string;
}

export interface SensorListResponse {
    total: number;
    sensors: Sensor[];
}

// ─────────────────────────────────────────────────────────────
// Incident Types
// ─────────────────────────────────────────────────────────────

export type IncidentType =
    | "accident"
    | "flood"
    | "protest"
    | "construction"
    | "festival"
    | "sports_event"
    | "infrastructure_failure"
    | "congestion"
    | "road_closure";

export type IncidentStatus =
    | "predicted"
    | "confirmed"
    | "resolved"
    | "false_alarm";

export interface Incident {
    id: string;
    zone_id: string | null;
    incident_type: IncidentType;
    severity: number; // 1-5
    status: IncidentStatus;
    predicted_at: string;
    confirmed_at: string | null;
    resolved_at: string | null;
    latitude: number | null;
    longitude: number | null;
    ml_confidence: number | null;
    shap_values: Record<string, number> | null;
    description: string | null;
    operator_notes: string | null;
    created_at: string;
}

export interface IncidentListResponse {
    total: number;
    incidents: Incident[];
}

// A live TomTom incident has a looser shape than a DB Incident.
export interface LiveIncident {
    id: string;
    incident_type?: string;
    type?: string | number;
    title?: string;
    severity: number;
    status: IncidentStatus | string;
    latitude: number | null;
    longitude: number | null;
    description?: string | null;
    predicted_at?: string | null;
    start_time?: string | null;
    source?: string;
    [key: string]: unknown;
}

export interface IncidentCounts {
    predicted: number;
    confirmed: number;
    resolved: number;
}

// Response shape of GET /incidents/merged
export interface MergedIncidentsResponse {
    timestamp: string;
    db_incidents: Incident[];
    live_incidents: LiveIncident[];
    total_db: number;
    total_live: number;
    counts: IncidentCounts;
}

// ─────────────────────────────────────────────────────────────
// Prediction Types — matches model-info endpoint
// ─────────────────────────────────────────────────────────────

export interface PredictionRequest {
    zone_id: string;
    features: Record<string, number>;
    horizon_minutes: number;
}

export interface PredictionResponse {
    zone_id: string;
    predicted_flow: number;
    unit: string;
    horizon_minutes: number;
    model_used: string;
    confidence: "low" | "medium" | "high";
    feature_count: number;
}

export interface ModelInfo {
    model_name: string;
    is_ready: boolean;
    using_ml_model?: boolean;
    feature_count: number;
    feature_columns: string[];
    test_mae: number | null;
    test_r2: number | null;
}

// ─────────────────────────────────────────────────────────────
// Simulation Types
// ─────────────────────────────────────────────────────────────

export type SimulationStatus =
    | "pending"
    | "running"
    | "completed"
    | "failed";

export interface SimulationScenario {
    event_type?: string;
    affected_zones?: string[];
    duration_hours?: number;
    [key: string]: unknown;
}

export interface SimulationResult {
    event_type: string;
    affected_zones: string[];
    duration_hours: number;
    estimated_congestion_increase_pct: number;
    estimated_additional_vehicles: number;
    recommendation: string;
    model: string;
    note: string;
}

export interface Simulation {
    id: string;
    created_by: string | null;
    name: string;
    description: string | null;
    scenario_json: SimulationScenario | null;
    result_json: SimulationResult | null;
    llm_narrative: string | null;
    status: SimulationStatus;
    error_message: string | null;
    duration_sec: number | null;
    created_at: string;
    completed_at: string | null;
}

export interface SimulationListResponse {
    total: number;
    simulations: Simulation[];
}

// ─────────────────────────────────────────────────────────────
// Alert Types
// ─────────────────────────────────────────────────────────────

export type AlertType =
    | "traffic_congestion"
    | "pollution_spike"
    | "crowd_surge"
    | "incident_predicted"
    | "sensor_failure"
    | "model_drift"
    | "emergency";

export type AlertSeverity = "low" | "medium" | "high" | "critical";

export interface Alert {
    alert_id: string;
    zone_id: string | null;
    alert_type: AlertType;
    severity: AlertSeverity;
    title: string;
    message: string;
    recommended_actions: string[];
    triggered_by: string;
    is_acknowledged: boolean;
    acknowledged_by: string | null;
    acknowledged_at: string | null;
    is_resolved: boolean;
    created_at: string;
}

export interface AlertListResponse {
    total: number;
    alerts: Alert[];
}

// ─────────────────────────────────────────────────────────────
// API Error Type
// ─────────────────────────────────────────────────────────────

export interface ApiError {
    detail: string;
    status?: number;
}

// ─────────────────────────────────────────────────────────────
// Health Check
// ─────────────────────────────────────────────────────────────

export interface HealthStatus {
    status: "healthy" | "degraded";
    app: string;
    version: string;
    environment: string;
    services: {
        postgresql: { status: string };
        mongodb: { status: string };
        redis: { status: string };
    };
}
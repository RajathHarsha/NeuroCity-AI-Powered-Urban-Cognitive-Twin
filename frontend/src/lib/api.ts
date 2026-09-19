/**
 * NeuroCity — HTTP API client
 * ============================
 * A single axios instance with:
 *   - bearer-token injection
 *   - a single-flight refresh queue (concurrent 401s trigger ONE refresh)
 *   - typed endpoint wrappers under `api.*`
 *
 * Security note on token storage
 * ------------------------------
 * The access token is held in module memory only. The refresh token is the
 * long-lived credential (7 days) and is the one worth stealing, so it is NOT
 * placed in localStorage by default — the backend sets it as an httpOnly
 * cookie and `refreshWithCookie()` uses that.
 *
 * `NEXT_PUBLIC_LEGACY_TOKEN_STORAGE=true` restores the old localStorage
 * behaviour for local development against a backend that has not been updated
 * yet. Do not enable it in production: any XSS becomes full account takeover.
 */

import axios, {
    type AxiosInstance,
    type AxiosRequestConfig,
    type AxiosResponse,
} from "axios";
import type {
    TokenResponse,
    User,
    Zone,
    ZoneListResponse,
    ZoneMetrics,
    SensorListResponse,
    Incident,
    IncidentListResponse,
    MergedIncidentsResponse,
    AlertListResponse,
    ModelInfo,
    PredictionResponse,
    Simulation,
    SimulationListResponse,
    HealthStatus,
} from "@/types";

const API_BASE_URL =
    process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const API_PREFIX = "/api/v1";

const LEGACY_STORAGE =
    process.env.NEXT_PUBLIC_LEGACY_TOKEN_STORAGE === "true";

const ACCESS_KEY = "nc-access-token";
const REFRESH_KEY = "nc-refresh-token";

// ─────────────────────────────────────────────────────────────
// Token storage
// ─────────────────────────────────────────────────────────────

let inMemoryAccessToken: string | null = null;

function safeLocalStorage(): Storage | null {
    if (typeof window === "undefined") return null;
    try {
        return window.localStorage;
    } catch {
        // Private mode / blocked site data.
        return null;
    }
}

export const tokenStorage = {
    getAccessToken(): string | null {
        if (inMemoryAccessToken) return inMemoryAccessToken;
        if (!LEGACY_STORAGE) return null;
        return safeLocalStorage()?.getItem(ACCESS_KEY) ?? null;
    },

    getRefreshToken(): string | null {
        if (!LEGACY_STORAGE) return null;
        return safeLocalStorage()?.getItem(REFRESH_KEY) ?? null;
    },

    setTokens(accessToken: string, refreshToken?: string): void {
        inMemoryAccessToken = accessToken;
        if (!LEGACY_STORAGE) return;
        const ls = safeLocalStorage();
        if (!ls) return;
        try {
            ls.setItem(ACCESS_KEY, accessToken);
            if (refreshToken) ls.setItem(REFRESH_KEY, refreshToken);
        } catch {
            /* quota or blocked — in-memory token still works for this tab */
        }
    },

    clearTokens(): void {
        inMemoryAccessToken = null;
        const ls = safeLocalStorage();
        if (!ls) return;
        try {
            ls.removeItem(ACCESS_KEY);
            ls.removeItem(REFRESH_KEY);
        } catch {
            /* ignore */
        }
    },

    hasAccessToken(): boolean {
        return this.getAccessToken() !== null;
    },
};

// ─────────────────────────────────────────────────────────────
// Axios instance
// ─────────────────────────────────────────────────────────────

const apiClient: AxiosInstance = axios.create({
    baseURL: `${API_BASE_URL}${API_PREFIX}`,
    timeout: 20_000,
    headers: { "Content-Type": "application/json" },
    // Required so the httpOnly refresh cookie is sent.
    withCredentials: true,
});

apiClient.interceptors.request.use((config) => {
    const token = tokenStorage.getAccessToken();
    if (token) {
        config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
});

// ── Single-flight refresh ────────────────────────────────────
// Without this, N concurrent 401s fire N refresh calls, and with refresh-token
// rotation all but one of them are rejected, logging the user out.

let refreshPromise: Promise<string | null> | null = null;

async function performRefresh(): Promise<string | null> {
    const body: Record<string, string> = {};
    const stored = tokenStorage.getRefreshToken();
    if (stored) body.refresh_token = stored;

    try {
        const res = await axios.post<TokenResponse>(
            `${API_BASE_URL}${API_PREFIX}/auth/refresh`,
            body,
            { withCredentials: true, timeout: 15_000 }
        );
        tokenStorage.setTokens(res.data.access_token, res.data.refresh_token);
        return res.data.access_token;
    } catch {
        tokenStorage.clearTokens();
        return null;
    }
}

function refreshOnce(): Promise<string | null> {
    if (!refreshPromise) {
        refreshPromise = performRefresh().finally(() => {
            refreshPromise = null;
        });
    }
    return refreshPromise;
}

apiClient.interceptors.response.use(
    (response) => response,
    async (error) => {
        const original = error.config as AxiosRequestConfig & {
            _retried?: boolean;
        };

        const status = error.response?.status;
        const isAuthCall =
            typeof original?.url === "string" &&
            original.url.includes("/auth/");

        if (status === 401 && original && !original._retried && !isAuthCall) {
            original._retried = true;
            const newToken = await refreshOnce();
            if (newToken) {
                original.headers = {
                    ...(original.headers ?? {}),
                    Authorization: `Bearer ${newToken}`,
                };
                return apiClient(original);
            }
            if (typeof window !== "undefined") {
                window.location.assign("/login");
            }
        }

        return Promise.reject(error);
    }
);

export default apiClient;

// ─────────────────────────────────────────────────────────────
// Typed endpoint wrappers
// ─────────────────────────────────────────────────────────────

type R<T> = Promise<AxiosResponse<T>>;

/** Response envelope of `POST /api/v1/predictions/forecast`. */
export interface ForecastEnvelope {
    success: boolean;
    data: {
        zone_id: string;
        zone_name: string;
        predicted_flow: number;
        unit: string;
        confidence: string;
        congestion_level: string;
        model_used: string;
        baseline_mean: number;
        factors: { name: string; weight: number }[];
        forecast: {
            step: number;
            hour: number;
            label: string;
            flow: number;
            congestion_level: string;
        }[];
    };
    error: string | null;
    timestamp: string;
}

export const api = {
    /**
     * System health. NOTE: `/health` sits at the server root, not under
     * `/api/v1`, so this call overrides the instance baseURL.
     */
    health: (): R<HealthStatus> =>
        apiClient.get("/health", { baseURL: API_BASE_URL }),

    auth: {
        login: (email: string, password: string): R<TokenResponse> =>
            apiClient.post("/auth/login", { email, password }),

        register: (payload: {
            email: string;
            password: string;
            full_name?: string;
        }): R<User> => apiClient.post("/auth/register", payload),

        me: (): R<User> => apiClient.get("/auth/me"),

        logout: (): R<{ message: string; success: boolean }> =>
            apiClient.post("/auth/logout", {
                refresh_token: tokenStorage.getRefreshToken() ?? undefined,
            }),

        changePassword: (
            current_password: string,
            new_password: string
        ): R<{ message: string }> =>
            apiClient.post("/auth/change-password", {
                current_password,
                new_password,
            }),
    },

    zones: {
        list: (params?: {
            zone_type?: string;
            page?: number;
            page_size?: number;
        }): R<ZoneListResponse> => apiClient.get("/zones", { params }),

        get: (id: string): R<Zone> => apiClient.get(`/zones/${id}`),

        getMetrics: (id: string): R<ZoneMetrics> =>
            apiClient.get(`/zones/${id}/metrics`),

        getSensors: (id: string): R<SensorListResponse> =>
            apiClient.get(`/zones/${id}/sensors`),
    },

    incidents: {
        list: (params?: {
            status?: string;
            severity?: number;
            zone_id?: string;
            page?: number;
            page_size?: number;
        }): R<IncidentListResponse> => apiClient.get("/incidents", { params }),

        merged: (): R<MergedIncidentsResponse> =>
            apiClient.get("/incidents/merged"),

        live: (): R<MergedIncidentsResponse> =>
            apiClient.get("/incidents/live"),

        create: (payload: {
            zone_id?: string;
            incident_type: string;
            severity: number;
            description?: string;
        }): R<Incident> => apiClient.post("/incidents", payload),

        update: (
            id: string,
            payload: { status?: string; operator_notes?: string }
        ): R<Incident> => apiClient.patch(`/incidents/${id}`, payload),
    },

    alerts: {
        list: (params?: {
            severity?: string;
            zone_id?: string;
            is_resolved?: boolean;
            limit?: number;
        }): R<AlertListResponse> => apiClient.get("/alerts", { params }),

        acknowledge: (
            alertId: string,
            acknowledgedBy: string
        ): R<{ success: boolean }> =>
            apiClient.post(`/alerts/${alertId}/acknowledge`, {
                acknowledged_by: acknowledgedBy,
            }),
    },

    predictions: {
        modelInfo: (): R<ModelInfo> => apiClient.get("/predictions/model-info"),

        predict: (payload: {
            zone_id: string;
            features: Record<string, number>;
            horizon_minutes: number;
        }): R<PredictionResponse> =>
            apiClient.post("/predictions/traffic", payload),

        predictBatch: (payload: {
            zone_ids: string[];
            features: Record<string, number>;
            horizon_minutes: number;
        }): R<{ predictions: unknown[]; model_used: string }> =>
            apiClient.post("/predictions/traffic/batch", payload),

        forecast: (payload: {
            zone_id?: string;
            zone_name?: string;
            current_flow?: number;
            weather?: string;
            horizon_hours?: number;
        }): R<ForecastEnvelope> => apiClient.post("/predictions/forecast", payload),
    },

    simulations: {
        list: (params?: { page?: number; page_size?: number }): R<SimulationListResponse> =>
            apiClient.get("/simulations", { params }),

        get: (id: string): R<Simulation> => apiClient.get(`/simulations/${id}`),

        create: (payload: {
            name: string;
            description?: string;
            scenario_json?: Record<string, unknown>;
        }): R<Simulation> => apiClient.post("/simulations", payload),
    },

    brain: {
        cityState: (): R<unknown> => apiClient.get("/brain/citystate"),
        events: (): R<unknown> => apiClient.get("/brain/events"),
        economics: (): R<unknown> => apiClient.get("/brain/economics"),
        /** POST — this mutates server state and calls paid upstream APIs. */
        refresh: (): R<unknown> => apiClient.post("/brain/refresh"),
    },

    ledger: {
        liveAccuracy: (params?: { hours?: number; horizon?: number }): R<unknown> =>
            apiClient.get("/ledger/live-accuracy", { params }),
        recent: (limit = 50): R<unknown> =>
            apiClient.get("/ledger/recent", { params: { limit } }),
    },
};

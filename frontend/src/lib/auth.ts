/**
 * NeuroCity — Client-side auth helpers
 * =====================================
 * These are UI conveniences only. They decide what to *render*, never what a
 * user is *allowed to do* — every authorisation decision is enforced server
 * side by the FastAPI dependencies in `app/core/dependencies.py`.
 */

import type { User, UserRole } from "@/types";
import { tokenStorage } from "./api";

interface JwtClaims {
    sub?: string;
    role?: UserRole;
    type?: string;
    exp?: number;
    iat?: number;
}

/**
 * Decode a JWT payload without verifying its signature.
 *
 * This is safe for deciding whether to show a spinner or a redirect. It is
 * NOT a security check: the signature is not validated here and the claims are
 * attacker-controllable if the token is. Never gate a privileged action on it.
 */
export function decodeJwt(token: string): JwtClaims | null {
    try {
        const payload = token.split(".")[1];
        if (!payload) return null;
        const base64 = payload.replace(/-/g, "+").replace(/_/g, "/");
        const padded = base64.padEnd(
            base64.length + ((4 - (base64.length % 4)) % 4),
            "="
        );
        const json = decodeURIComponent(
            atob(padded)
                .split("")
                .map((c) => `%${`00${c.charCodeAt(0).toString(16)}`.slice(-2)}`)
                .join("")
        );
        return JSON.parse(json) as JwtClaims;
    } catch {
        return null;
    }
}

/** True when a non-expired access token is present in this tab. */
export function isAuthenticated(): boolean {
    const token = tokenStorage.getAccessToken();
    if (!token) return false;

    const claims = decodeJwt(token);
    if (!claims?.exp) return false;

    // 10s skew tolerance so a token about to expire is not treated as valid.
    return claims.exp * 1000 > Date.now() + 10_000;
}

/** Seconds until the current access token expires; 0 when absent/expired. */
export function secondsUntilExpiry(): number {
    const token = tokenStorage.getAccessToken();
    if (!token) return 0;
    const claims = decodeJwt(token);
    if (!claims?.exp) return 0;
    return Math.max(0, Math.floor((claims.exp * 1000 - Date.now()) / 1000));
}

export function getCurrentRole(): UserRole | null {
    const token = tokenStorage.getAccessToken();
    if (!token) return null;
    return decodeJwt(token)?.role ?? null;
}

// ─────────────────────────────────────────────────────────────
// Display helpers
// ─────────────────────────────────────────────────────────────

/** Best available display name, falling back to the email local-part. */
export function getUserDisplayName(user: User | null | undefined): string {
    if (!user) return "Guest";
    if (user.full_name && user.full_name.trim()) return user.full_name.trim();
    if (user.email) return user.email.split("@")[0];
    return "User";
}

/** Up to two uppercase initials for the avatar chip. */
export function getUserInitials(user: User | null | undefined): string {
    const name = getUserDisplayName(user);
    const parts = name.split(/[\s._-]+/).filter(Boolean);
    if (parts.length === 0) return "?";
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

// ─────────────────────────────────────────────────────────────
// Role helpers (UI affordances only)
// ─────────────────────────────────────────────────────────────

const ROLE_RANK: Record<UserRole, number> = {
    viewer: 0,
    emergency: 1,
    planner: 2,
    admin: 3,
};

export const ROLE_LABELS: Record<UserRole, string> = {
    viewer: "Viewer",
    emergency: "Emergency operator",
    planner: "City planner",
    admin: "Administrator",
};

/** UI-only: should this control be rendered for this user? */
export function hasAtLeastRole(
    user: User | null | undefined,
    required: UserRole
): boolean {
    if (!user?.role) return false;
    return (ROLE_RANK[user.role] ?? -1) >= ROLE_RANK[required];
}

export function canDispatchAdvisory(user: User | null | undefined): boolean {
    return hasAtLeastRole(user, "planner");
}

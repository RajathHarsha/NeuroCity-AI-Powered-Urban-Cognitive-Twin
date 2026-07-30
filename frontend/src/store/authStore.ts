import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";
import { User, TokenResponse } from "@/types";
import { tokenStorage } from "@/lib/api";

// ─────────────────────────────────────────────────────────────
// Auth Store State
// ─────────────────────────────────────────────────────────────

interface AuthState {
    // State
    user: User | null;
    isAuthenticated: boolean;
    isLoading: boolean;

    // Actions
    setUser: (user: User) => void;
    setTokens: (tokens: TokenResponse) => void;
    logout: () => void;
    setLoading: (loading: boolean) => void;
}

// ─────────────────────────────────────────────────────────────
// Create Store
// ─────────────────────────────────────────────────────────────

export const useAuthStore = create<AuthState>()(
    persist(
        (set) => ({
            user: null,
            isAuthenticated: false,
            isLoading: false,

            setUser: (user: User) =>
                set({
                    user,
                    isAuthenticated: true,
                }),

            setTokens: (tokens: TokenResponse) => {
                tokenStorage.setTokens(tokens.access_token, tokens.refresh_token);
                set({
                    isAuthenticated: true,
                });
            },

            logout: () => {
                tokenStorage.clearTokens();
                set({
                    user: null,
                    isAuthenticated: false,
                });
            },

            setLoading: (loading: boolean) =>
                set({ isLoading: loading }),
        }),
        {
            name: "nc-auth-storage",
            storage: createJSONStorage(() => {
                // SSR-safe storage
                if (typeof window === "undefined") {
                    return {
                        getItem: () => null,
                        setItem: () => { },
                        removeItem: () => { },
                    };
                }
                return localStorage;
            }),
            // Only persist user object — tokens are in separate localStorage keys
            partialize: (state) => ({
                user: state.user,
                isAuthenticated: state.isAuthenticated,
            }),
        }
    )
);
"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useAuthStore } from "@/store/authStore";
import { User, TokenResponse } from "@/types";

// ─────────────────────────────────────────────────────────────
// Login mutation
// ─────────────────────────────────────────────────────────────

export function useLogin() {
    const router = useRouter();
    const { setUser, setTokens } = useAuthStore();

    return useMutation({
        mutationFn: async ({
            email,
            password,
        }: {
            email: string;
            password: string;
        }): Promise<TokenResponse> => {
            const response = await api.auth.login(email, password);
            return response.data;
        },
        onSuccess: async (data: TokenResponse) => {
            setTokens(data);

            // Fetch full user profile
            try {
                const userResponse = await api.auth.me();
                setUser(userResponse.data as User);
            } catch {
                // If me() fails, set minimal user from token data
                setUser({
                    id: data.user_id,
                    email: data.email,
                    role: data.role,
                    full_name: null,
                    city_code: null,
                    is_active: true,
                    is_verified: true,
                    last_login_at: new Date().toISOString(),
                    created_at: new Date().toISOString(),
                });
            }

            router.push("/dashboard");
        },
    });
}

// ─────────────────────────────────────────────────────────────
// Logout mutation
// ─────────────────────────────────────────────────────────────

export function useLogout() {
    const router = useRouter();
    const { logout } = useAuthStore();

    return useMutation({
        mutationFn: async () => {
            try {
                await api.auth.logout();
            } catch {
                // Ignore logout API errors — clear tokens regardless
            }
        },
        onSettled: () => {
            logout();
            router.push("/login");
        },
    });
}

// ─────────────────────────────────────────────────────────────
// Current user query
// ─────────────────────────────────────────────────────────────

export function useCurrentUser() {
    const { user, isAuthenticated } = useAuthStore();

    const query = useQuery({
        queryKey: ["current-user"],
        queryFn: async (): Promise<User> => {
            const response = await api.auth.me();
            return response.data;
        },
        enabled: isAuthenticated,
        staleTime: 5 * 60 * 1000, // 5 minutes
        initialData: user ?? undefined,
    });

    return { user: query.data ?? user, ...query };
}
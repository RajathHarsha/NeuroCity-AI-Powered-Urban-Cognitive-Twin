"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";

export function Providers({ children }: { children: React.ReactNode }) {
    const [queryClient] = useState(
        () =>
            new QueryClient({
                defaultOptions: {
                    queries: {
                        staleTime: 5 * 60 * 1000,       // 5 min — data stays fresh
                        gcTime: 10 * 60 * 1000,          // 10 min — keep after unmount
                        refetchOnWindowFocus: false,     // CRITICAL: stops refetch on tab switch
                        refetchOnMount: false,           // CRITICAL: use cached data if fresh
                        refetchOnReconnect: true,      // OK to refetch when back online
                        retry: (failureCount, error: any) => {
                            // Don't retry auth errors — interceptor handles those
                            if (error?.response?.status === 401) return false;
                            if (error?.response?.status === 403) return false;
                            return failureCount < 2;
                        },
                        retryDelay: (i) => Math.min(1000 * 2 ** i, 30000),
                    },
                    mutations: {
                        retry: 0, // Never retry mutations
                    },
                },
            })
    );

    return (
        <QueryClientProvider client={queryClient}>
            {children}
        </QueryClientProvider>
    );
}
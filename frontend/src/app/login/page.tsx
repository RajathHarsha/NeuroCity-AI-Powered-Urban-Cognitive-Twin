"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Mail, Lock, ArrowRight, Eye, EyeOff, Brain } from "lucide-react";
import { Input } from "@/components/ui/Input";
import { Button } from "@/components/ui/Button";
import { useLogin } from "@/hooks/useAuth";

export default function LoginPage() {
    const router = useRouter();
    const login = useLogin();

    // Demo autofill is opt-in and OFF by default.
    //
    // A working administrator password was previously hardcoded here and
    // rendered on the page. That ships a real credential to every visitor in
    // the JS bundle and in the DOM, and the same string is committed to the
    // repository. Set NEXT_PUBLIC_DEMO_EMAIL / NEXT_PUBLIC_DEMO_PASSWORD in a
    // local .env to re-enable the helper for a throwaway demo account.
    const DEMO_EMAIL = process.env.NEXT_PUBLIC_DEMO_EMAIL ?? "";
    const DEMO_PASSWORD = process.env.NEXT_PUBLIC_DEMO_PASSWORD ?? "";
    const demoEnabled = Boolean(DEMO_EMAIL && DEMO_PASSWORD);

    const [email, setEmail] = useState(DEMO_EMAIL);
    const [password, setPassword] = useState("");
    const [showPassword, setShowPassword] = useState(false);
    const [error, setError] = useState("");

    const fillDemo = () => {
        setEmail(DEMO_EMAIL);
        setPassword(DEMO_PASSWORD);
        setError("");
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setError("");

        if (!email || !password) {
            setError("Please enter both email and password");
            return;
        }

        try {
            await login.mutateAsync({ email, password });
        } catch (err) {
            const axiosErr = err as { response?: { data?: { detail?: string } } };
            setError(
                axiosErr?.response?.data?.detail ??
                "Invalid credentials. Please try again."
            );
        }
    };

    return (
        <div className="min-h-screen bg-nc-bg-primary nc-grid-bg relative overflow-hidden flex items-center justify-center px-4">
            {/* Ambient glow */}
            <div className="absolute inset-0 bg-hero-gradient pointer-events-none" />
            <div className="absolute top-1/4 -left-32 w-96 h-96 bg-nc-blue/10 rounded-full blur-[120px] pointer-events-none" />
            <div className="absolute bottom-1/4 -right-32 w-96 h-96 bg-nc-crowd/10 rounded-full blur-[120px] pointer-events-none" />

            <div className="relative w-full max-w-md">
                {/* Logo */}
                <div className="text-center mb-8">
                    <div className="inline-flex items-center justify-center w-14 h-14 rounded-nc-lg bg-nc-blue/10 border border-nc-blue/30 mb-4 nc-glow-blue">
                        <Brain className="w-7 h-7 text-nc-blue" />
                    </div>
                    <h1 className="text-3xl font-display font-bold text-gradient-blue mb-1">
                        NeuroCity
                    </h1>
                    <p className="text-sm text-nc-text-dim">
                        Urban Cognitive Twin — Bengaluru
                    </p>
                </div>

                {/* Login Card */}
                <div className="nc-glass nc-border-gradient rounded-nc-xl p-8 relative">
                    <h2 className="text-lg font-semibold text-nc-text-primary mb-1">
                        Sign in to your account
                    </h2>
                    <p className="text-xs text-nc-text-dim mb-6">
                        Access the city intelligence platform
                    </p>

                    <form onSubmit={handleSubmit} className="space-y-4">
                        <Input
                            type="email"
                            label="Email address"
                            placeholder="you@neurocity.ai"
                            icon={<Mail className="w-4 h-4" />}
                            value={email}
                            onChange={(e) => setEmail(e.target.value)}
                            autoComplete="email"
                        />

                        <div className="relative">
                            <Input
                                type={showPassword ? "text" : "password"}
                                label="Password"
                                placeholder="••••••••"
                                icon={<Lock className="w-4 h-4" />}
                                value={password}
                                onChange={(e) => setPassword(e.target.value)}
                                autoComplete="current-password"
                            />
                            <button
                                type="button"
                                onClick={() => setShowPassword(!showPassword)}
                                className="absolute right-3 top-[34px] text-nc-text-dim hover:text-nc-text-secondary transition-colors"
                                tabIndex={-1}
                            >
                                {showPassword ? (
                                    <EyeOff className="w-4 h-4" />
                                ) : (
                                    <Eye className="w-4 h-4" />
                                )}
                            </button>
                        </div>

                        {error && (
                            <div className="bg-nc-critical/10 border border-nc-critical/30 rounded-nc px-3 py-2.5 text-xs text-nc-critical">
                                {error}
                            </div>
                        )}

                        <Button
                            type="submit"
                            variant="primary"
                            size="md"
                            isLoading={login.isPending}
                            className="w-full"
                        >
                            {login.isPending ? "Signing in..." : "Sign In"}
                            {!login.isPending && <ArrowRight className="w-4 h-4" />}
                        </Button>
                    </form>

                    {/* Demo helper — only rendered when explicitly configured */}
                    {demoEnabled && (
                    <div className="mt-5 rounded-nc border border-nc-blue/20 bg-nc-blue/5 px-3 py-2.5">
                        <div className="flex items-center justify-between gap-2">
                            <div className="min-w-0">
                                <p className="text-[11px] font-medium text-nc-text-secondary">Demo credentials</p>
                                <p className="text-[10px] text-nc-text-dim font-mono truncate">
                                    {DEMO_EMAIL}
                                </p>
                            </div>
                            <button
                                type="button"
                                onClick={fillDemo}
                                className="flex-shrink-0 text-[11px] font-medium px-2.5 py-1 rounded bg-nc-blue/20 text-nc-blue hover:bg-nc-blue/30 transition-colors"
                            >
                                Use demo
                            </button>
                        </div>
                    </div>
                    )}

                    <div className="mt-4 pt-4 border-t border-nc-border text-center">
                        <button
                            onClick={() => router.push("/dashboard")}
                            className="text-xs text-nc-text-dim hover:text-nc-blue transition-colors"
                        >
                            Continue without signing in (read-only mode) →
                        </button>
                    </div>
                </div>

                <p className="text-center text-xs text-nc-text-dim mt-6">
                    NeuroCity v1.0.0 · Phase 5 · Real-time AI city intelligence
                </p>
            </div>
        </div>
    );
}
"use client";

import React from "react";
import { AlertTriangle } from "lucide-react";

interface Props {
    children: React.ReactNode;
    /** Optional custom fallback. Defaults to a "…unavailable" card. */
    fallback?: React.ReactNode;
    label?: string;
}

interface State {
    hasError: boolean;
    message?: string;
}

/**
 * Client error boundary. Catches render/runtime errors (including failed lazy
 * chunk loads) in its subtree so one broken widget can't white-screen the page.
 */
export class ErrorBoundary extends React.Component<Props, State> {
    constructor(props: Props) {
        super(props);
        this.state = { hasError: false };
    }

    static getDerivedStateFromError(error: Error): State {
        return { hasError: true, message: error.message };
    }

    componentDidCatch(error: Error) {
        // Surface for debugging; swap for a logger/toast later.
        console.error("[ErrorBoundary]", this.props.label ?? "", error);
    }

    reset = () => this.setState({ hasError: false, message: undefined });

    render() {
        if (this.state.hasError) {
            if (this.props.fallback) return this.props.fallback;
            return (
                <div className="flex flex-col items-center justify-center gap-2 py-12 text-center">
                    <div className="w-11 h-11 rounded-full bg-nc-warning/10 border border-nc-warning/20 flex items-center justify-center">
                        <AlertTriangle className="w-5 h-5 text-nc-warning" />
                    </div>
                    <p className="text-sm text-nc-text-secondary">
                        {this.props.label ?? "This section"} is unavailable
                    </p>
                    <button
                        onClick={this.reset}
                        className="text-xs text-nc-blue hover:underline"
                    >
                        Try again
                    </button>
                </div>
            );
        }
        return this.props.children;
    }
}

export default ErrorBoundary;

"use client";

import { ButtonHTMLAttributes, forwardRef } from "react";
import { cn } from "@/lib/utils";
import { Loader2 } from "lucide-react";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
    variant?: "primary" | "secondary" | "ghost" | "danger";
    size?: "sm" | "md" | "lg";
    isLoading?: boolean;
}

const variantClasses = {
    primary:
        "bg-nc-blue text-nc-bg-primary hover:bg-nc-blue/90 shadow-nc-blue font-semibold",
    secondary:
        "bg-white/5 text-nc-text-primary border border-nc-border hover:bg-white/10 hover:border-white/20",
    ghost:
        "bg-transparent text-nc-text-secondary hover:bg-white/5 hover:text-nc-text-primary",
    danger:
        "bg-nc-critical/10 text-nc-critical border border-nc-critical/30 hover:bg-nc-critical/20",
};

const sizeClasses = {
    sm: "px-3 py-1.5 text-xs",
    md: "px-4 py-2.5 text-sm",
    lg: "px-6 py-3 text-base",
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
    (
        {
            className,
            variant = "primary",
            size = "md",
            isLoading,
            disabled,
            children,
            ...props
        },
        ref
    ) => {
        return (
            <button
                ref={ref}
                type={props.type ?? "button"}
                disabled={disabled || isLoading}
                aria-busy={isLoading || undefined}
                className={cn(
                    "rounded-nc font-medium transition-all duration-200 inline-flex items-center justify-center gap-2",
                    "disabled:opacity-50 disabled:cursor-not-allowed",
                    "nc-focus",
                    variantClasses[variant],
                    sizeClasses[size],
                    className
                )}
                {...props}
            >
                {isLoading && (
                    <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                )}
                {children}
                {/* The spinner is purely visual; announce the busy state. */}
                {isLoading && <span className="sr-only">Loading</span>}
            </button>
        );
    }
);

Button.displayName = "Button";
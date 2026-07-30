"use client";

import { forwardRef, InputHTMLAttributes } from "react";
import { cn } from "@/lib/utils";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
    label?: string;
    error?: string;
    icon?: React.ReactNode;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
    ({ className, label, error, icon, ...props }, ref) => {
        return (
            <div className="w-full">
                {label && (
                    <label className="block text-xs font-medium text-nc-text-secondary mb-1.5">
                        {label}
                    </label>
                )}
                <div className="relative">
                    {icon && (
                        <div className="absolute left-3 top-1/2 -translate-y-1/2 text-nc-text-dim">
                            {icon}
                        </div>
                    )}
                    <input
                        ref={ref}
                        className={cn(
                            "w-full bg-nc-bg-card border border-nc-border rounded-nc px-3.5 py-2.5 text-sm text-nc-text-primary placeholder:text-nc-text-dim",
                            "focus:outline-none focus:border-nc-blue/50 focus:ring-1 focus:ring-nc-blue/30 transition-all",
                            icon && "pl-10",
                            error && "border-nc-critical/50 focus:border-nc-critical focus:ring-nc-critical/30",
                            className
                        )}
                        {...props}
                    />
                </div>
                {error && (
                    <p className="mt-1.5 text-xs text-nc-critical">{error}</p>
                )}
            </div>
        );
    }
);

Input.displayName = "Input";
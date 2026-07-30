"use client";

import { SelectHTMLAttributes, forwardRef } from "react";
import { cn } from "@/lib/utils";
import { ChevronDown } from "lucide-react";

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
    label?: string;
    options: { value: string; label: string }[];
}

export const Select = forwardRef<HTMLSelectElement, SelectProps>(
    ({ className, label, options, ...props }, ref) => {
        return (
            <div className="w-full">
                {label && (
                    <label className="block text-xs font-medium text-nc-text-secondary mb-1.5">
                        {label}
                    </label>
                )}
                <div className="relative">
                    <select
                        ref={ref}
                        className={cn(
                            "w-full bg-nc-bg-card border border-nc-border rounded-nc px-3.5 py-2.5 text-sm text-nc-text-primary appearance-none cursor-pointer",
                            "focus:outline-none focus:border-nc-blue/50 focus:ring-1 focus:ring-nc-blue/30 transition-all",
                            "pr-10",
                            className
                        )}
                        {...props}
                    >
                        {options.map((opt) => (
                            <option key={opt.value} value={opt.value} className="bg-nc-bg-card">
                                {opt.label}
                            </option>
                        ))}
                    </select>
                    <ChevronDown className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-nc-text-dim pointer-events-none" />
                </div>
            </div>
        );
    }
);

Select.displayName = "Select";
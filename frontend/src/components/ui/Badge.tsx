import { cn } from "@/lib/utils";

type BadgeVariant =
    | "default"
    | "success"
    | "warning"
    | "critical"
    | "info"
    | "purple";

interface BadgeProps {
    children: React.ReactNode;
    variant?: BadgeVariant;
    size?: "sm" | "md";
    dot?: boolean;
    className?: string;
}

export function Badge({
    children,
    variant = "default",
    size = "md",
    dot = false,
    className,
}: BadgeProps) {
    const variants: Record<BadgeVariant, string> = {
        default: "bg-white/5 text-nc-text-secondary border-white/10",
        success: "bg-nc-success/10 text-nc-success border-nc-success/20",
        warning: "bg-nc-warning/10 text-nc-warning border-nc-warning/20",
        critical: "bg-nc-critical/10 text-nc-critical border-nc-critical/20",
        info: "bg-nc-blue/10 text-nc-blue border-nc-blue/20",
        purple: "bg-nc-crowd/10 text-nc-crowd border-nc-crowd/20",
    };

    const dotColors: Record<BadgeVariant, string> = {
        default: "bg-nc-text-secondary",
        success: "bg-nc-success",
        warning: "bg-nc-warning",
        critical: "bg-nc-critical",
        info: "bg-nc-blue",
        purple: "bg-nc-crowd",
    };

    const sizes = {
        sm: "text-[10px] px-1.5 py-0.5",
        md: "text-xs px-2 py-0.5",
    };

    return (
        <span
            className={cn(
                "inline-flex items-center gap-1.5 rounded-full border font-medium",
                variants[variant],
                sizes[size],
                className
            )}
        >
            {dot && (
                <span
                    aria-hidden="true"
                    className={cn(
                        "w-1.5 h-1.5 rounded-full",
                        dotColors[variant]
                    )}
                />
            )}
            {children}
        </span>
    );
}

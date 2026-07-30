export function PageSkeleton({
    cards = 4,
    chart = true,
    title = "Loading..."
}: {
    cards?: number;
    chart?: boolean;
    title?: string;
}) {
    return (
        <div className="space-y-6 animate-pulse">
            {/* Page title */}
            <div>
                <div className="h-6 bg-white/5 rounded-nc w-48 mb-2" />
                <div className="h-4 bg-white/3 rounded-nc w-72" />
            </div>
            {/* Stat cards */}
            <div className={`grid grid-cols-2 lg:grid-cols-${cards} gap-4`}>
                {[...Array(cards)].map((_, i) => (
                    <div key={i} className="h-24 nc-skeleton rounded-nc" />
                ))}
            </div>
            {/* Chart */}
            {chart && <div className="h-72 nc-skeleton rounded-nc" />}
            {/* Secondary row */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="h-48 nc-skeleton rounded-nc" />
                <div className="h-48 nc-skeleton rounded-nc" />
            </div>
        </div>
    );
}
import { RouteGuard } from "@/components/layout/RouteGuard";
import { Sidebar } from "@/components/layout/Sidebar";
import { TopBar } from "@/components/layout/TopBar";

export default function DashboardLayout({
    children,
}: {
    children: React.ReactNode;
}) {
    return (
        <RouteGuard>
            <div className="flex h-screen overflow-hidden bg-nc-bg-primary">
                {/* Sidebar */}
                <Sidebar />

                {/* Main content area */}
                <div className="flex flex-col flex-1 min-w-0 overflow-hidden">
                    {/* Top bar */}
                    <TopBar />

                    {/* Page content */}
                    <main
                        id="main-content"
                        tabIndex={-1}
                        className="flex-1 overflow-y-auto nc-grid-bg focus:outline-none"
                    >
                        <div className="p-6 min-h-full">{children}</div>
                    </main>
                </div>
            </div>
        </RouteGuard>
    );
}
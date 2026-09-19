import type { Metadata, Viewport } from "next";
import { Inter, Outfit, JetBrains_Mono } from "next/font/google";
import { Providers } from "@/providers";
import "./globals.css";
// Leaflet + plugin CSS must be GLOBAL (imported here in the root layout), not
// inside a dynamically-imported component. Importing global CSS inside a
// `dynamic(ssr:false)` chunk produces a separate .css chunk that Next's dev
// server can fail to load → "Loading CSS chunk … failed". Loading it once here
// avoids that entirely.
import "leaflet/dist/leaflet.css";
import "leaflet.markercluster/dist/MarkerCluster.css";
import "leaflet.markercluster/dist/MarkerCluster.Default.css";

const inter = Inter({
    subsets: ["latin"],
    variable: "--font-inter",
    display: "swap",
});

const outfit = Outfit({
    subsets: ["latin"],
    variable: "--font-outfit",
    display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
    subsets: ["latin"],
    variable: "--font-jetbrains",
    display: "swap",
});

export const metadata: Metadata = {
    title: {
        default: "NeuroCity — Urban Cognitive Twin",
        template: "%s | NeuroCity",
    },
    description:
        "AI-powered urban intelligence platform for real-time city management, traffic prediction, and smart city operations.",
    keywords: [
        "smart city",
        "urban AI",
        "traffic prediction",
        "digital twin",
        "city intelligence",
    ],
    authors: [{ name: "NeuroCity Team" }],
};

// themeColor belongs in the viewport export, not metadata. Next 14 warns
// about this on every route that sets it.
export const viewport: Viewport = {
    themeColor: "#060612",
    width: "device-width",
    initialScale: 1,
};

export default function RootLayout({
    children,
}: {
    children: React.ReactNode;
}) {
    return (
        <html
            lang="en"
            className={`${inter.variable} ${outfit.variable} ${jetbrainsMono.variable}`}
        >
            <body className="bg-nc-bg-primary text-nc-text-primary antialiased">
                {/* Keyboard users must be able to bypass the sidebar nav on
                    every page. Visually hidden until focused. */}
                <a
                    href="#main-content"
                    className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[100] focus:rounded focus:bg-nc-blue focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-black"
                >
                    Skip to main content
                </a>
                <Providers>{children}</Providers>
            </body>
        </html>
    );
}
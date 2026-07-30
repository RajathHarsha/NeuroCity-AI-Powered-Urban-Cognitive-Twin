import type { Metadata } from "next";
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
    themeColor: "#060612",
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
                <Providers>{children}</Providers>
            </body>
        </html>
    );
}
/** @type {import('next').NextConfig} */
const nextConfig = {
    reactStrictMode: true,
    swcMinify: true,
    // Emit a self-contained server bundle so the Docker runtime stage does
    // not need node_modules. Required by frontend/Dockerfile.
    output: "standalone",
    images: {
        // `domains` is deprecated; remotePatterns is the supported form.
        remotePatterns: [
            { protocol: "http", hostname: "localhost" },
        ],
    },
    // Tree-shake barrel imports from these heavy packages so each route only
    // ships the icons/components it actually uses (big First-Load-JS win).
    experimental: {
        optimizePackageImports: [
            'lucide-react',
            'recharts',
            'date-fns',
            'framer-motion',
            '@tanstack/react-query',
        ],
    },
    // Allow deck.gl and other WebGL libraries; react-leaflet-cluster ships ESM
    // that Next must transpile to avoid "import statement outside a module".
    transpilePackages: [
        'deck.gl', '@deck.gl/core', '@deck.gl/layers', '@deck.gl/react',
        'react-leaflet-cluster',
    ],
    webpack: (config) => {
        // Required for deck.gl
        config.resolve.alias = {
            ...config.resolve.alias,
        };
        return config;
    },
};

export default nextConfig;
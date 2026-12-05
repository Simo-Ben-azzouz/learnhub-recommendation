import type { NextConfig } from "next";

const backend = process.env.API_INTERNAL_URL;

const nextConfig: NextConfig = {
  // Vercel gère lui-même le serveur Next ; le mode standalone sert à l'image Docker.
  output: process.env.VERCEL ? undefined : "standalone",
  async rewrites() {
    if (!backend) return [];
    return [
      {
        source: "/api/v1/:path*",
        destination: `${backend}/api/v1/:path*`,
      },
    ];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
          {
            key: "Strict-Transport-Security",
            value: "max-age=31536000; includeSubDomains",
          },
        ],
      },
    ];
  },
  images: {
    remotePatterns: [
      {
        protocol: "http",
        hostname: "localhost",
        port: "8000",
        pathname: "/api/v1/covers/**",
      },
      {
        protocol: "http",
        hostname: "api",
        port: "8000",
        pathname: "/api/v1/covers/**",
      },
      {
        protocol: "https",
        hostname: "*.vercel.app",
        pathname: "/api/v1/covers/**",
      },
    ],
  },
};

export default nextConfig;

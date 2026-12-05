import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Vercel gère lui-même le serveur Next ; le mode standalone sert à l'image Docker.
  output: process.env.VERCEL ? undefined : "standalone",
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
    ],
  },
};

export default nextConfig;

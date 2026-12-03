import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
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

import type { NextConfig } from "next";

const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  skipTrailingSlashRedirect: true,   // Django URLs end with a slash

  // Next.js 16 blocks dev resources (script chunks, HMR websocket) whose origin
  // is not the host it bound to. Opening the app at 127.0.0.1:3000 while the
  // server is on localhost:3000 returned 403 for every chunk, so React never
  // hydrated and the login page stayed on its SSR skeleton. Allow both
  // loopback spellings so either URL works in development.
  allowedDevOrigins: ["127.0.0.1", "localhost"],

  async rewrites() {
    return [
      { source: "/api/:path*/", destination: `${BACKEND_URL}/api/:path*/` },
      { source: "/api/:path*", destination: `${BACKEND_URL}/api/:path*` },
    ];
  },
};

export default nextConfig;
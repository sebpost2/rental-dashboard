import type { NextConfig } from "next";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // The login page's wake-up check goes through this site, not straight to the API: ad blockers
  // (Brave Shields among them) block cross-site requests to a path named /health, which left the
  // login stuck on "waiting for the server" forever.
  async rewrites() {
    return [{ source: "/api/wake", destination: `${API_URL}/health` }];
  },
};

export default nextConfig;

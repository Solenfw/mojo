import type { NextConfig } from "next";

// Where the deployed site forwards /api/* (e.g. https://mojo-api.onrender.com). Serving the API from the
// site's own address keeps the refresh cookie first-party; browsers block it across different domains.
const API_PROXY_TARGET = process.env.API_PROXY_TARGET?.replace(/\/$/, "");

const nextConfig: NextConfig = {
  async rewrites() {
    return API_PROXY_TARGET ? [{ source: "/api/:path*", destination: `${API_PROXY_TARGET}/api/:path*` }] : [];
  },
};

export default nextConfig;

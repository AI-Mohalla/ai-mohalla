import type { NextConfig } from "next";

const configuredApiUrl = process.env.API_URL?.trim();
if (process.env.VERCEL === "1") {
  const upstream = configuredApiUrl && URL.canParse(configuredApiUrl)
    ? new URL(configuredApiUrl)
    : null;
  if (
    !upstream ||
    upstream.protocol !== "https:" ||
    upstream.pathname !== "/" ||
    upstream.username ||
    upstream.password ||
    upstream.search ||
    upstream.hash
  ) {
    throw new Error("Set API_URL in Vercel to the public HTTPS origin of the FastAPI service, without a route suffix.");
  }
}

const apiUrl = (configuredApiUrl || "http://127.0.0.1:8000").replace(/\/+$/, "");

const nextConfig: NextConfig = {
  // Keep preview builds separate when a development server is already running.
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  async rewrites() {
    return [
      {
        source: "/backend/:path*",
        destination: `${apiUrl}/:path*`,
      },
    ];
  },
};

export default nextConfig;
